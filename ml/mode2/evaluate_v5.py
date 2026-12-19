"""Compare fixed V4 and candidate V5 gates offline. No training or downloads."""
import argparse
import json

import pandas as pd
import torch
from PIL import Image, ImageOps
from torch.utils.data import DataLoader, Dataset

from ml.mode2.train_v4 import object_rows
from services.computer_photo_check import INDICES
from services.image_quality import assess_image_quality
from services.integrity import ROOT
from services.mode2_predictor import Mode2Predictor
from services.photo_validation import supported_photo

OUT = ROOT / "artifacts/mode2_validation_v5"
MANIFEST = ROOT / "data/processed/mode2_v3_manifest.csv"


def audit(frame):
    for key in ("md5", "split_group_id", "dedup_cluster_id", "subject_id"):
        if frame.groupby(key).split.nunique().gt(1).any():
            raise ValueError(f"Cross-split leakage in {key}")
    if set(frame.split) != {"train", "val", "test"}:
        raise ValueError("Unexpected split")
    if frame[["split_group_id", "md5", "dedup_cluster_id"]].isna().any().any():
        raise ValueError("Missing grouping or image identifiers")
    return {
        "samples": len(frame),
        "missing_subject": int(frame.subject_id.isna().sum()),
        "missing_fitzpatrick": int(frame.fitzpatrick.isna().sum()),
        "counts": pd.crosstab(frame.label, frame.split).to_dict("index"),
        "sources_per_label": frame.groupby("label").source.nunique().to_dict(),
    }


class Photos(Dataset):
    def __init__(self, frame, model):
        self.paths = frame.image_path.tolist()
        self.skin = model.eval_tf
        self.general = model.computer_check.transform

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        with Image.open(self.paths[i]) as raw:
            image = ImageOps.exif_transpose(raw).convert("RGB")
            return self.skin(image), self.general(image), assess_image_quality(image).passed


@torch.inference_mode()
def evaluate(frame, model, batch):
    results = []
    loader = DataLoader(Photos(frame, model), batch_size=batch)
    for step, (skin, general, quality) in enumerate(loader):
        general = model.computer_check.model(general.to(model.device)).softmax(1).cpu()
        computer = torch.isin(general.argmax(1), torch.tensor(INDICES)) & (general[:, INDICES].sum(1) >= .35)
        x = skin.to(model.device)
        features = (model._encode(x) + model._encode(x.flip(3))) / 2
        logits, relevance = model._adapt(features)
        prob, pred = (logits / model.temperature_tta).softmax(1).cpu().max(1)
        v4 = quality & ~computer & (relevance.cpu() >= model.adapter["threshold"]) & (prob >= model.uncertain_threshold)
        v5 = v4 & supported_photo(relevance.cpu(), general)
        results.append(pd.DataFrame(dict(v4=v4.numpy(), v5=v5.numpy(), pred=pred.numpy())))
        if step % 40 == 0:
            print(f"Evaluating batch {step+1}/{len(loader)}", flush=True)
    return pd.concat([frame.reset_index(drop=True), pd.concat(results, ignore_index=True)], axis=1)


@torch.inference_mode()
def add_semantic_check(rows, gate, batch_size):
    """Evaluate segmentation on V4 survivors, independent of the broad object veto."""
    rows["semantic"] = False
    indices = rows.index[rows.v4]
    for offset in range(0, len(indices), batch_size):
        batch = indices[offset:offset + batch_size]
        photos = []
        for path in rows.loc[batch, "image_path"]:
            with Image.open(path) as raw:
                photos.append(ImageOps.exif_transpose(raw).convert("RGB"))
        rows.loc[batch, "semantic"] = gate(photos).numpy()
        if offset % (batch_size * 50) == 0:
            print(f"Coverage check: {offset + len(batch)}/{len(indices)}", flush=True)


def summarize(rows):
    report = {"total": len(rows)}
    for version in ("v4", "v5", "semantic", "hybrid"):
        if version not in rows:
            continue
        accepted = rows[rows[version]]
        report[version] = {
            "accepted": len(accepted),
            "rejected": len(rows) - len(accepted),
            "correct_skin_predictions": int((accepted.pred == accepted.label_id).sum()),
            "false_healthy": int(((accepted.pred == 16) & (accepted.label_id != 16)).sum()),
        }
    return report


def breakdown(frame):
    skin = frame[frame.label_id >= 0]
    objects = frame[frame.label_id < 0]
    return {
        "skin": summarize(skin),
        "injuries": summarize(skin[skin.label_id.isin([2, 14, 15])]),
        "objects": summarize(objects),
        "by_label": {k: summarize(v) for k, v in skin.groupby("label")},
        "by_skin_tone": {k: summarize(v) for k, v in skin.groupby(skin.fitzpatrick.fillna("unknown"))},
        "by_object_group": {k: summarize(v) for k, v in objects.groupby("source")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--audit-only", action="store_true")
    parser.add_argument("--semantic", action="store_true", help="Also evaluate local CLIPSeg")
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error("--batch-size must be positive")
    skin = pd.read_csv(MANIFEST)
    report = {"audit": audit(skin)}
    if args.audit_only:
        print(json.dumps(report, indent=2))
        return
    model = Mode2Predictor(use_v4=True, enable_gradcam=False)
    if model.computer_check.model is None:
        parser.error("Verified ImageNet weights required for this comparison")
    if not (skin.label_id.map(dict(enumerate(model.class_names))) == skin.label).all():
        parser.error("Manifest label mismatch")
    if args.semantic:
        from ml.mode2.semantic_gate import SemanticGate
        gate = SemanticGate(model.device)
    objects = object_rows(skin)
    extra = ROOT / "datasets/mode2_ood/local_test"
    if extra.is_dir():
        # One subdirectory per user-supplied object category, never exported as paths.
        for folder in sorted(extra.iterdir()):
            if not folder.is_dir():
                continue
            paths = [str(p) for p in sorted(folder.iterdir()) if p.suffix.lower() in {".png", ".jpg", ".jpeg"}]
            if paths:
                objects = pd.concat([objects, pd.DataFrame(dict(image_path=paths, split="test",
                                     label_id=-1, source="local_" + folder.name))])
    frame = pd.concat([skin, objects], ignore_index=True)
    for split in ("val", "test"):
        rows = evaluate(frame[frame.split == split], model, args.batch_size)
        if args.semantic:
            add_semantic_check(rows, gate, min(args.batch_size, 4))
        report[split] = breakdown(rows)
        print(split, {k: report[split][k] for k in ("skin", "injuries", "objects")}, flush=True)
    OUT.mkdir(exist_ok=True)
    name = "semantic_comparison.json" if args.semantic else "comparison.json"
    (OUT / name).write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
