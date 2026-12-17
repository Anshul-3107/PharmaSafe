"""Run python -m ml.mode1.train_v3 from the project root. No production writes."""
import argparse
import hashlib
import io
import json

import joblib
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from sklearn.decomposition import TruncatedSVD
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.pipeline import FeatureUnion, make_pipeline
from sklearn.preprocessing import Normalizer
from threadpoolctl import threadpool_limits

from ml.mode1.temperature import ScaledClassifier, scale
from ml.mode1 import train_v2 as v2
from ml.mode1.v3_data import prepare

OUTPUT = v2.ROOT / "artifacts/mode1_symptom_triage_v3"
# Pin this experiment's local comparison model separately from production.
V2_DIGEST = "f4eeb363b1d8d5c7075c28cc80d5235a92b0e471d50db4e9a362a5e258ae233e"


def baselines(names):
    data = (v2.OUTPUT / "best_mode1_triage.joblib").read_bytes()
    if hashlib.sha256(data).hexdigest() != V2_DIGEST:
        raise ValueError("V2 artifact differs from the reviewed comparison model")
    bundles = {"v1": joblib.load(v2.verified_file(v2.BASELINE)), "v2": joblib.load(io.BytesIO(data))}
    if any(b["class_names"] != names for b in bundles.values()):
        raise ValueError("Baseline label mismatch")
    return {key: bundle["pipeline"] for key, bundle in bundles.items()}


def candidates():
    yield "extended_lr", next(v2.candidates())[1]
    # Latent semantic analysis adds compact co-occurrence features to sparse TF-IDF.
    latent = make_pipeline(TruncatedSVD(n_components=128, random_state=42), Normalizer())
    mix = FeatureUnion([("sparse", "passthrough"), ("latent", latent)],
                       transformer_weights={"sparse": 1., "latent": .65})
    yield "hybrid_lsa", make_pipeline(v2.build_feature_extractor(), mix,
                                      LogisticRegression(C=3, class_weight="balanced", max_iter=1500))


def calibration(model, frame, names):
    probs = v2.predict(model, frame, names)
    def loss(t):
        return log_loss(frame.label_id, scale(probs, t), labels=model.classes_)
    result = minimize_scalar(loss, method="bounded", bounds=(.5, 3.))
    temperature = float(result.x) if result.success and result.fun < loss(1.) else 1.
    return ScaledClassifier(model, temperature)


def confidence(y, probs):
    mask = probs.max(axis=1) >= .65
    errors = (probs.argmax(axis=1) != np.asarray(y)) & mask
    return {"count": int(mask.sum()), "wrong": int(errors.sum()),
            "accuracy": float(1 - errors.sum() / mask.sum()) if mask.any() else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    train, val, test, mapping = v2.load_mode1_splits(v2.DATA, v2.LABELS)
    names = [mapping["id_to_label"][str(i)] for i in range(mapping["num_classes"])]
    data = pd.concat([train, val, test])
    if data.groupby("group_id").split.nunique().gt(1).any():
        raise ValueError("Overlapping groups")
    if not data.label_id.map(dict(enumerate(names))).eq(data.label).all():
        raise ValueError("Inconsistent label IDs")
    models = baselines(names)
    extra, external, counts = prepare(train, val, test, names)
    print("Gretel screening:", counts)
    expanded = pd.concat([v2.augment(train), extra], ignore_index=True)
    seen = set(v2.keys(train))
    print(f"Training inputs {len(expanded)}, validation {len(val)}, test {len(test)}")
    if args.check_only:
        return
    if OUTPUT.exists():
        parser.error(f"Previous experiment exists at {OUTPUT}. Archive it first.")
    # Rank on uncalibrated validation performance. Temperature cannot change top-1.
    validation = {}
    x = v2.build_feature_frame(expanded)
    best = -1
    for name, candidate in candidates():
        print("Training", name, flush=True)
        with threadpool_limits(limits=2):
            candidate.fit(x, expanded.label_id)
        validation[name] = v2.assess(candidate, val, seen, names)
        rank = v2.selection(validation[name])
        print("Validation score", rank)
        if rank > best:
            winner, chosen, best = name, candidate, rank
    # Freeze the candidate before any test predictions.
    models["v3"] = calibration(chosen, val, names)
    result = {"screening": counts, "validation": validation, "winner": winner,
              "temperature": models["v3"].temperature, "test": {}}
    for name, model in models.items():
        metrics = v2.assess(model, test, seen, names)
        probs = v2.predict(model, test, names)
        metrics["high_confidence"] = confidence(test.label_id, probs)
        metrics["gretel_five_classes"] = v2.score(external.label_id,
                                                v2.predict(model, external, names))
        metrics["original"]["top3_accuracy"] = v2.evaluate_probs(
            probs, test.label_id.to_numpy(), names)["top3_accuracy"]
        result["test"][name] = metrics
        print(name, json.dumps(metrics, indent=2))
    OUTPUT.mkdir(parents=True)
    report = v2.evaluate_probs(v2.predict(models["v3"], test, names),
                               test.label_id.to_numpy(), names, OUTPUT)
    for file, output in [("comparison.json", result), ("test_metrics.json", report)]:
        (OUTPUT / file).write_text(json.dumps(output, indent=2), encoding="utf8")
    joblib.dump(dict(pipeline=models["v3"], class_names=names, num_classes=len(names),
                     model_name=winner, uncertain_threshold=.45, high_confidence_threshold=.65),
                OUTPUT / "best_mode1_triage.joblib")
    print(f"Saved experimental V3 to {OUTPUT}. No changes to the active model.")


if __name__ == "__main__":
    main()
