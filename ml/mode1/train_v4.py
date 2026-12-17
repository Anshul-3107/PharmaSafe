"""Compare frozen sentence encoders with the three local symptom baselines."""
import argparse
import hashlib
import io
import json

import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline
from threadpoolctl import threadpool_limits

from ml.mode1 import train_v2 as v2, train_v3 as v3
from ml.mode1.semantic import ASSETS, ENCODERS, SentenceFeatures, load_encoder
from ml.mode1.v3_data import prepare

OUTPUT = v2.ROOT / "artifacts/mode1_symptom_triage_v4"
V3_HASH = "5eb7e628581efc2fc47df54c815a263a9daefea7ab96fcbe3015afaf10b597db"


def external_cases(rows, existing, names):
    # notlath/eng_dataset, CC BY 4.0. Synthetic test split only.
    mapping = {2: "respiratory_viral_flu", 3: "measles"}
    subset = rows.loc[rows.label.isin(mapping), ["text", "label"]].dropna().copy()
    subset["label"] = subset.label.map(mapping)
    phrases = v2.keys(subset)
    excluded = (phrases.eq("") | phrases.duplicated(keep=False)
                | phrases.isin(v2.keys(existing))
                | phrases.str.contains(r"\b(?:flu|influenza|measles|rubeola)\b"))
    subset = subset.loc[~excluded].copy()
    if set(subset.label) != set(mapping.values()):
        raise ValueError("Missing external categories after filtering")
    return subset.assign(label_id=subset.label.map(names.index), chips="", body_part="unspecified")


def candidates(manifest):
    for name in ENCODERS:
        encoder = SentenceFeatures(name, manifest[name]["hash"])
        encoder._cache = {}
        for weight in (1., 2.):
            features = FeatureUnion([("lexical", v2.build_feature_extractor()),
                                     ("semantic", encoder)],
                                    transformer_weights={"semantic": weight})
            yield f"{name}_x{weight:g}", Pipeline([
                ("features", features),
                ("clf", LogisticRegression(C=3, class_weight="balanced", max_iter=1500)),
            ])
        load_encoder.cache_clear()


def baselines(names):
    models = v3.baselines(names)
    data = (v3.OUTPUT / "best_mode1_triage.joblib").read_bytes()
    if hashlib.sha256(data).hexdigest() != V3_HASH:
        raise ValueError("Unexpected V3 model checksum")
    bundle = joblib.load(io.BytesIO(data))
    if bundle["class_names"] != names:
        raise ValueError("V3 label mismatch")
    models["v3"] = bundle["pipeline"]
    return models


def run(manifest, check_only):
    train, val, test, labels = v2.load_mode1_splits(v2.DATA, v2.LABELS)
    names = [labels["id_to_label"][str(i)] for i in range(labels["num_classes"])]
    data = pd.concat([train, val, test], ignore_index=True)
    if (data.groupby("group_id").split.nunique().gt(1).any()
            or not data.label_id.map(dict(enumerate(names))).eq(data.label).all()):
        raise ValueError("Invalid symptom split or class IDs")
    models = baselines(names)
    extra, gretel, counts = prepare(train, val, test, names)
    expanded = pd.concat([v2.augment(train), extra], ignore_index=True)
    seen = set(v2.keys(train))
    external = None
    if "external" in manifest:
        rows = pd.concat([pd.read_parquet(ASSETS / "external" / path)
                          for path in manifest["external"]["paths"]], ignore_index=True)
        external = external_cases(rows, pd.concat([data, extra, gretel]), names)
        print("Independent synthetic test cases:", external.label.value_counts().to_dict())
    print("Train, validation, test:", len(expanded), len(val), len(test), flush=True)
    if check_only:
        for name in ENCODERS:
            features = SentenceFeatures(name, manifest[name]["hash"])
            print(name, features.transform(pd.DataFrame({"text": ["example"]})).shape)
            load_encoder.cache_clear()
        return
    if OUTPUT.exists():
        raise FileExistsError(f"Archive the previous experiment first: {OUTPUT}")
    x = v2.build_feature_frame(expanded)
    validation = {}
    best = -1
    for name, model in candidates(manifest):
        print("Training", name, flush=True)
        model.fit(x, expanded.label_id)
        metrics = v2.assess(model, val, seen, names)
        rank = v2.selection(metrics)
        validation[name] = {"rank": rank, "metrics": metrics}
        print("Validation", rank, metrics["original"], flush=True)
        if rank > best:
            winner, chosen, best = name, model, rank
    models["v4"] = v3.calibration(chosen, val, names)
    results = {"winner": winner, "temperature": models["v4"].temperature,
               "assets": manifest, "screening": counts, "validation": validation, "test": {}}
    for name, model in models.items():
        metrics = v2.assess(model, test, seen, names)
        probs = v2.predict(model, test, names)
        metrics["high_confidence"] = v3.confidence(test.label_id, probs)
        metrics["original"]["top3_accuracy"] = v2.evaluate_probs(
            probs, test.label_id.to_numpy(), names)["top3_accuracy"]
        metrics["gretel_five_classes"] = v2.score(gretel.label_id, v2.predict(model, gretel, names))
        if external is not None:
            metrics["independent_synthetic"] = {
                label: v2.score(group.label_id, v2.predict(model, group, names))
                for label, group in external.groupby("label")
            }
        results["test"][name] = metrics
        print(name, metrics["original"], metrics["high_confidence"], flush=True)
    OUTPUT.mkdir(parents=True)
    report = v2.evaluate_probs(v2.predict(models["v4"], test, names),
                               test.label_id.to_numpy(), names, OUTPUT)
    for file, output in [("comparison.json", results), ("test_metrics.json", report)]:
        (OUTPUT / file).write_text(json.dumps(output, indent=2), encoding="utf8")
    joblib.dump(dict(pipeline=models["v4"], class_names=names, num_classes=len(names),
                     model_name=winner, uncertain_threshold=.45, high_confidence_threshold=.65),
                OUTPUT / "best_mode1_triage.joblib")
    print("Saved", winner, "to", OUTPUT, "Keep the local encoder files for inference.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    path = ASSETS / "manifest.json"
    if not path.is_file():
        parser.error("Run python -m ml.mode1.fetch_v4 first")
    with threadpool_limits(limits=2):
        run(json.loads(path.read_text(encoding="utf8")), args.check_only)
