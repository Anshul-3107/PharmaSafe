"""Offline Mode 1 experiments. Run from the project root with python -m ml.mode1.train_v2."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, log_loss
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from ml.mode1.dataset import build_feature_frame, load_mode1_splits
from ml.mode1.model import build_feature_extractor
from ml.mode1.train_mode1 import evaluate_probs
from services.integrity import ROOT, verified_file

DATA = ROOT / "data/processed/mode1_symptom_dataset.csv"
LABELS = ROOT / "data/processed/mode1_label_map.json"
BASELINE = ROOT / "artifacts/mode1_symptom_triage/best_mode1_triage.joblib"
OUTPUT = ROOT / "artifacts/mode1_symptom_triage_v2"


def keys(frame):
    return frame.text.str.casefold().str.replace(r"\W+", " ", regex=True).str.strip()


def add_reviewed(train, val, test, path, names):
    """Only accept de-identified, reviewed text in the existing label vocabulary."""
    extra = pd.read_csv(path, dtype=str, keep_default_na=False)
    if set(extra.columns) != {"text", "label", "group_id"} or extra.empty:
        raise ValueError("Expected a nonempty CSV with text,label,group_id")
    extra = extra.apply(lambda col: col.str.strip())
    if (extra == "").any().any() or not extra.label.isin(names).all():
        raise ValueError("Missing field or unsupported label in reviewed CSV")
    existing = pd.concat([train, val, test])
    if (keys(extra).eq("").any() or keys(extra).duplicated().any()
            or keys(extra).isin(keys(existing)).any()
            or extra.group_id.isin(pd.concat([val, test]).group_id).any()):
        raise ValueError("Duplicate description or held-out group in reviewed CSV")
    extra = extra.assign(label_id=extra.label.map(names.index), chips="", body_part="unspecified",
                         split="train", source="reviewed")
    return pd.concat([train, extra], ignore_index=True)


def augment(train):
    # Simulate app inputs without inventing symptoms or changing any labels.
    with_chips = train[train.chips.ne("")]
    variants = [
        train,
        with_chips.assign(chips=""),
        train.assign(chips="", body_part="unspecified"),
        with_chips.assign(text=""),
    ]
    return pd.concat(variants, ignore_index=True).drop_duplicates(
        ["text", "chips", "body_part", "label_id", "group_id"]
    ).reset_index(drop=True)


def candidates():
    for name, weight, classifier in [
        ("balanced_lr", 1.0, LogisticRegression(C=5, class_weight="balanced", max_iter=1500)),
        ("text_lr", .55, LogisticRegression(C=3, max_iter=1500)),
        ("trees", 1.0, ExtraTreesClassifier(n_estimators=180, class_weight="balanced",
                                           random_state=42, n_jobs=2)),
    ]:
        features = build_feature_extractor().set_params(transformer_weights={
            "word_tfidf": 1., "char_tfidf": 1., "chip_body_tfidf": weight,
        })
        yield name, Pipeline([("features", features), ("clf", classifier)])


def predict(model, frame, names):
    if not np.array_equal(model.classes_, np.arange(len(names))):
        raise ValueError("Model class order does not match the label map")
    return model.predict_proba(build_feature_frame(frame))


def score(y, probs):
    labels = np.arange(probs.shape[1])
    return {
        "samples": len(y),
        "accuracy": round(accuracy_score(y, probs.argmax(axis=1)), 5),
        "macro_f1": round(f1_score(y, probs.argmax(axis=1), average="macro",
                                   zero_division=0), 5),
        "log_loss": round(log_loss(y, probs, labels=labels), 5),
    }


def assess(model, frame, training_keys, names):
    unseen = frame[~keys(frame).isin(training_keys)]
    if unseen.empty:
        raise ValueError("No unseen descriptions for independent evaluation")
    # Collapse the paired chip/no-chip copies when measuring free text alone.
    typed = frame.drop_duplicates(["text", "label_id"]).assign(chips="", body_part="unspecified")
    subsets = {
        "original": frame,
        "unseen_text": unseen,
        "typed_only": typed,
        "chips_only": frame[frame.chips.ne("")].assign(text="", body_part="unspecified"),
        "curated_without_chips": frame[frame.source == "curated_triage_textonly"],
        "curated_with_chips": frame[frame.source == "curated_triage"],
    }
    return {name: score(rows.label_id, predict(model, rows, names))
            for name, rows in subsets.items() if len(rows)}


def selection(metrics):
    # Only validation data enters this decision. Reward coverage across classes.
    return (metrics["original"]["macro_f1"] * .4
            + metrics["unseen_text"]["accuracy"] * .3
            + metrics["typed_only"]["macro_f1"] * .2
            + metrics["chips_only"]["macro_f1"] * .1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewed", type=Path, help="Optional reviewed training CSV")
    parser.add_argument("--check-only", action="store_true", help="Audit inputs and V1 without fitting")
    args = parser.parse_args()
    train, val, test, mapping = load_mode1_splits(DATA, LABELS)
    names = [mapping["id_to_label"][str(i)] for i in range(mapping["num_classes"])]
    data = pd.concat([train, val, test])
    if data.groupby("group_id").split.nunique().gt(1).any():
        raise ValueError("A source group crosses dataset splits")
    if not data.label_id.map(dict(enumerate(names))).eq(data.label).all():
        raise ValueError("Inconsistent label IDs")
    baseline = joblib.load(verified_file(BASELINE))
    if baseline["class_names"] != names:
        raise ValueError("Baseline label mismatch")
    if args.reviewed:
        train = add_reviewed(train, val, test, args.reviewed, names)
    expanded = augment(train)
    seen = set(keys(train))
    print(f"Train {len(train)} -> {len(expanded)} input variants | val {len(val)} | test {len(test)}")
    print("Unseen normalized descriptions (rows):",
          {k: int((~keys(v).isin(seen)).sum()) for k, v in [("val", val), ("test", test)]})
    v1 = baseline["pipeline"]
    validation = {"v1": assess(v1, val, seen, names)}
    print("V1 validation", validation["v1"], flush=True)
    if args.check_only:
        return
    if OUTPUT.exists():
        parser.error(f"Move the previous experiment out of {OUTPUT} before another run.")
    best_score = -1
    x = build_feature_frame(expanded)
    for name, model in candidates():
        print("Training", name, flush=True)
        with threadpool_limits(limits=2):
            model.fit(x, expanded.label_id)
        validation[name] = assess(model, val, seen, names)
        rank = selection(validation[name])
        print(name, round(rank, 5), validation[name]["original"], flush=True)
        if rank > best_score:
            best_score, winner, chosen = rank, name, model

    OUTPUT.mkdir(parents=True)
    results = {"candidate": winner, "validation": validation,
               "validation_scores": {k: selection(v) for k, v in validation.items()}, "test": {}}
    for name, model in [("v1", v1), ("v2", chosen)]:
        results["test"][name] = assess(model, test, seen, names)
        print(name, json.dumps(results["test"][name], indent=2))
    report = evaluate_probs(predict(chosen, test, names), test.label_id.to_numpy(), names, OUTPUT)
    for filename, content in [("comparison.json", results), ("test_metrics.json", report)]:
        (OUTPUT / filename).write_text(json.dumps(content, indent=2), encoding="utf8")
    joblib.dump(dict(pipeline=chosen, class_names=names, num_classes=len(names),
                     model_name=winner, uncertain_threshold=.45, high_confidence_threshold=.65),
                OUTPUT / "best_mode1_triage.joblib")
    print(f"Saved experimental candidate to {OUTPUT}. Production remains unchanged.")


if __name__ == "__main__":
    main()
