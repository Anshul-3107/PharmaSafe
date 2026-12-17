"""
Training, validation model selection, test evaluation, and artifact export for
PharmaSafe Mode 1 (Symptom Triage — 22 classes).

Example terminal commands (PowerShell):
  python D:/PharmaSafe/scripts/data/05_build_mode1_dataset.py
  python D:/PharmaSafe/ml/mode1/train_mode1.py
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    top_k_accuracy_score,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.mode1.dataset import build_feature_frame, load_mode1_splits  # noqa: E402
from ml.mode1.model import build_candidate_pipelines  # noqa: E402

DEFAULT_MANIFEST = PROJECT_ROOT / "data" / "processed" / "mode1_symptom_dataset.csv"
DEFAULT_LABEL_MAP = PROJECT_ROOT / "data" / "processed" / "mode1_label_map.json"
DEFAULT_OUT_DIR = PROJECT_ROOT / "artifacts" / "mode1_symptom_triage"
REGISTRY_PATH = PROJECT_ROOT / "artifacts" / "production_models.json"


def evaluate_probs(
    probs: np.ndarray,
    targets: np.ndarray,
    class_names: list[str],
    out_dir: Path | None = None,
) -> dict:
    preds = probs.argmax(axis=1)
    max_probs = probs.max(axis=1)
    labels = list(range(len(class_names)))

    acc = float(accuracy_score(targets, preds))
    top3_acc = float(top_k_accuracy_score(targets, probs, k=min(3, len(class_names)), labels=labels))
    macro_f1 = float(f1_score(targets, preds, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(targets, preds, average="weighted", zero_division=0))

    cls_report = classification_report(
        targets,
        preds,
        labels=labels,
        target_names=class_names,
        output_dict=True,
        zero_division=0,
    )

    if out_dir is not None:
        cm = confusion_matrix(targets, preds, labels=labels)
        pd.DataFrame(cm, index=class_names, columns=class_names).to_csv(
            out_dir / "test_confusion_matrix.csv"
        )

    threshold_curve = {}
    for thr in [0.35, 0.45, 0.55, 0.65, 0.75]:
        mask = max_probs >= thr
        cov = float(mask.mean())
        sel_acc = float(accuracy_score(targets[mask], preds[mask])) if mask.any() else None
        threshold_curve[f"{thr:.2f}"] = {
            "coverage": round(cov, 4),
            "selective_accuracy": round(sel_acc, 4) if sel_acc is not None else None,
        }

    return {
        "samples": int(len(targets)),
        "accuracy": round(acc, 4),
        "top3_accuracy": round(top3_acc, 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "confidence_threshold_curve": threshold_curve,
        "per_class_report": cls_report,
    }


def update_production_registry(model_name: str, out_dir: Path, num_classes: int) -> None:
    if not REGISTRY_PATH.exists():
        return
    with open(REGISTRY_PATH, encoding="utf-8") as f:
        registry = json.load(f)

    registry["mode1"] = {
        "version": "v1",
        "architecture": model_name,
        "num_classes": num_classes,
        "uncertain_threshold": 0.45,
        "high_confidence_threshold": 0.65,
        "model_path": "artifacts/mode1_symptom_triage/best_mode1_triage.joblib",
        "label_map_path": "data/processed/mode1_label_map.json",
        "metrics_path": "artifacts/mode1_symptom_triage/test_metrics.json",
    }
    with open(REGISTRY_PATH, "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train PharmaSafe Mode 1 Symptom Triage classifier.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--label-map", type=Path, default=DEFAULT_LABEL_MAP)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    train_df, val_df, test_df, label_map = load_mode1_splits(args.manifest, args.label_map)
    num_classes = int(label_map["num_classes"])
    class_names = [label_map["id_to_label"][str(i)] for i in range(num_classes)]
    print(f"Loaded Mode 1 splits -> train={len(train_df)}, val={len(val_df)}, test={len(test_df)}, classes={num_classes}")

    X_train = build_feature_frame(train_df)
    y_train = train_df["label_id"].astype(int).to_numpy()
    X_val = build_feature_frame(val_df)
    y_val = val_df["label_id"].astype(int).to_numpy()
    X_test = build_feature_frame(test_df)
    y_test = test_df["label_id"].astype(int).to_numpy()

    candidates = build_candidate_pipelines(seed=args.seed)
    val_summary: list[dict] = []
    best_name = ""
    best_pipe = None
    best_val_f1 = -1.0

    t0 = time.time()
    for name, pipe in candidates.items():
        pipe.fit(X_train, y_train)
        val_probs = pipe.predict_proba(X_val)
        val_metrics = evaluate_probs(val_probs, y_val, class_names, out_dir=None)
        val_f1 = val_metrics["macro_f1"]
        val_summary.append(
            {
                "model": name,
                "val_accuracy": val_metrics["accuracy"],
                "val_top3_accuracy": val_metrics["top3_accuracy"],
                "val_macro_f1": val_f1,
            }
        )
        print(
            f"Candidate {name:20s} | val_acc={val_metrics['accuracy']:.4f} "
            f"val_top3={val_metrics['top3_accuracy']:.4f} val_macro_f1={val_f1:.4f}"
        )
        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            best_name = name
            best_pipe = pipe

    assert best_pipe is not None
    elapsed_s = time.time() - t0
    print(f"\nSelected best model: {best_name} (val_macro_f1={best_val_f1:.4f}) in {elapsed_s:.1f}s")

    test_probs = best_pipe.predict_proba(X_test)
    test_metrics = evaluate_probs(test_probs, y_test, class_names, out_dir=args.output_dir)
    test_metrics["selected_model"] = best_name
    test_metrics["validation_comparison"] = val_summary

    with open(args.output_dir / "test_metrics.json", "w", encoding="utf-8") as f:
        json.dump(test_metrics, f, indent=2)

    model_path = args.output_dir / "best_mode1_triage.joblib"
    joblib.dump(
        {
            "pipeline": best_pipe,
            "model_name": best_name,
            "class_names": class_names,
            "num_classes": num_classes,
            "uncertain_threshold": 0.45,
            "high_confidence_threshold": 0.65,
        },
        model_path,
    )
    update_production_registry(best_name, args.output_dir, num_classes)

    print("\n=== Mode 1 Test Set Summary ===")
    print(f"Accuracy:    {test_metrics['accuracy']:.4f}")
    print(f"Top-3 Acc:   {test_metrics['top3_accuracy']:.4f}")
    print(f"Macro-F1:    {test_metrics['macro_f1']:.4f}")
    print(f"Weighted-F1: {test_metrics['weighted_f1']:.4f}")
    print("Confidence curve:", test_metrics["confidence_threshold_curve"])
    print(f"Saved Mode 1 model to {model_path}")


if __name__ == "__main__":
    main()
