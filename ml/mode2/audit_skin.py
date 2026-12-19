"""Evaluate V5.2 on held-out photos. Save counts only. No training or downloads."""
import argparse
from collections import Counter
import json

import pandas as pd
import torch

from ml.mode2.prepare_v52 import OUT
from ml.mode2.train_v4 import HEALTHY, INJURY
from services.mode2_predictor import Mode2Predictor


def audit(split):
    data = pd.read_csv(OUT / "screened.csv")
    if data.groupby("cluster").split.nunique().max() != 1:
        raise ValueError("Duplicate clusters cross splits")
    data = data[(data.split == split) & (data.label_id >= 0)]
    model = Mode2Predictor(use_v4=True, use_hybrid=True, use_skin_gate=True, enable_gradcam=False)
    groups = {}
    for i, row in enumerate(data.itertuples()):
        if model.class_names[row.label_id] != row.label:
            raise ValueError("Label map mismatch")
        result = model.predict(row.image_path, return_gradcam=False)
        prediction = (result.get("top1") or {}).get("class_id")
        for key in ["all", row.label] + (["injuries"] if row.label_id in INJURY else []):
            counts = groups.setdefault(key, Counter())
            counts["total"] += 1
            if prediction is None:
                counts["retakes"] += 1
                counts[result["reason"]] += 1
            elif prediction == row.label_id:
                counts["correct"] += 1
            elif prediction == HEALTHY:
                counts["false_healthy"] += 1
            else:
                counts["wrong_condition"] += 1
        if i % 250 == 0:
            print(i, len(data), flush=True)
    return groups


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["val", "test"], default="test")
    args = parser.parse_args()
    torch.set_num_threads(2)
    results = audit(args.split)
    (OUT / f"skin_audit_{args.split}.json").write_text(json.dumps(results, indent=2))
    for name in ("all", "injuries", "healthy_skin"):
        print(name, results[name])
