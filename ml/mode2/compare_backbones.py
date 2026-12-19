"""Report paired results without changing the registered model."""
import json

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from services.integrity import ROOT

DIRECTORY = ROOT / "artifacts/mode2_benchmark"


def compare(metrics, rows):
    left, right = (m["benchmark"] for m in metrics)
    for key in ("manifest_sha256", "training_settings", "class_names"):
        if left[key] != right[key]:
            raise ValueError(f"Incompatible runs: {key}")
    if [left["architecture"], right["architecture"]] != ["tiny", "small"]:
        raise ValueError("Expected Tiny and Small runs in that order")
    if not rows[0].truth.equals(rows[1].truth) or not len(rows[0]):
        raise ValueError("Test labels are missing or misaligned")
    if any(len(r) != m["test_samples"] for m, r in zip(metrics, rows)):
        raise ValueError("Incomplete test predictions")
    names = left["class_names"]
    truth = rows[0].truth.to_numpy()
    injury = np.isin(truth, [names.index(k) for k in ("burns", "abrasion_bruise", "cut_laceration_wound")])
    result = {}
    for m, r in zip(metrics, rows):
        meta = m["benchmark"]
        accepted = r.confidence.ge(.6)
        result[meta["architecture"]] = {
            "macro_f1": m["macro_f1"],
            "accuracy": m["accuracy"],
            "coverage": float(accepted.mean()),
            "peak_training_run_mib": meta["peak_gpu_mib"],
            "injury_as_healthy": int((accepted & injury & r.prediction.eq(names.index("healthy_skin"))).sum()),
            "per_class_recall": {k: m["per_class_report"][k]["recall"] for k in names},
        }
    tiny, small = (r.prediction.eq(r.truth) for r in rows)
    lost, gained = int((tiny & ~small).sum()), int((~tiny & small).sum())
    result["paired_top1"] = {
        "tiny_only_correct": lost, "small_only_correct": gained,
        "mcnemar_exact_p": binomtest(gained, gained + lost).pvalue if lost + gained else 1.,
    }
    return result


if __name__ == "__main__":
    dirs = [DIRECTORY / key for key in ("tiny", "small")]
    metrics = [json.loads((d / "test_metrics.json").read_text()) for d in dirs]
    rows = [pd.read_csv(d / "paired.csv") for d in dirs]
    print(json.dumps(compare(metrics, rows), indent=2))
