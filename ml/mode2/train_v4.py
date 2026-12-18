"""Offline Mode 2 candidate. Never updates the serving registry."""
import argparse
import json
import random
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from PIL import Image, ImageOps
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp, softmax
from sklearn.linear_model import LogisticRegression
from torch.utils.data import DataLoader, Dataset

from ml.mode2.dataset import build_transforms
from ml.mode2.model import build_mode2_model
from scripts.data.dedup_utils import batch_inspect_images, cluster_near_duplicates
from services.image_quality import assess_image_quality
from services.integrity import ROOT, verified_file

OBJECTS = ROOT / "datasets/mode2_ood/imagenette2-320"
OUT = ROOT / "artifacts/mode2_convnext_tiny_v4"
HEALTHY = 16
INJURY = (2, 14, 15)


def load_v3(device):
    cfg = json.load(verified_file(ROOT / "artifacts/production_models.json"))["mode2"]
    labels = json.load(verified_file(ROOT / cfg["label_map_path"]))["label_to_id"]
    expected = ["burns", "abrasion_bruise", "cut_laceration_wound", "healthy_skin"]
    if [labels[k] for k in expected] != [*INJURY, HEALTHY] or not cfg["tta_hflip"]:
        raise ValueError("Unexpected V3 configuration")
    skin = pd.read_csv(ROOT / "data/processed/mode2_v3_manifest.csv")
    if set(skin.split) != {"train", "val", "test"} or not skin.label.map(labels).equals(skin.label_id):
        raise ValueError("Invalid V3 manifest")
    for key in ("md5", "split_group_id", "dedup_cluster_id"):
        if skin[key].isna().any() or skin.groupby(key).split.nunique().max() != 1:
            raise ValueError(f"Missing or leaking {key}")
    checkpoint = torch.load(verified_file(ROOT / cfg["checkpoint_path"]),
                            map_location="cpu", weights_only=False)
    model = build_mode2_model(pretrained=False)
    model.load_state_dict(checkpoint["model_state_dict"])
    return cfg, skin, model.eval().to(device)


def object_rows(skin):
    classes = sorted(p.name for p in (OBJECTS / "train").iterdir() if p.is_dir())
    if len(classes) != 10:
        raise ValueError("Expected ten Imagenette categories")
    rng = random.Random(42)
    rows = []
    for i, name in enumerate(classes):
        for folder, split, limit in [("train", "train", 500), ("val", "test", 150)]:
            if i >= 7 and folder == "train":
                continue
            paths = sorted((OBJECTS / folder / name).glob("*.JPEG"))
            for j, path in enumerate(rng.sample(paths, limit)):
                part = "val" if split == "train" and j < 100 else split
                rows.append((str(path), part, -1, "held_out" if i >= 7 else "seen"))
    hashes = batch_inspect_images([Path(row[0]) for row in rows], min_side=96)
    blocked = set(skin.md5)
    pairs = [(r, h) for r, h in zip(rows, hashes) if h and h["md5"] not in blocked]
    clusters = cluster_near_duplicates([h for _, h in pairs], max_hamming=4)
    unique = {}
    for cluster, (row, _) in zip(clusters, pairs):
        unique.setdefault(cluster, row)
    return pd.DataFrame(unique.values(), columns=["image_path", "split", "label_id", "source"])


class Photos(Dataset):
    def __init__(self, frame, size):
        self.paths = frame.image_path.tolist()
        self.transform = build_transforms(size)[1]

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, index):
        with Image.open(self.paths[index]) as raw:
            image = ImageOps.exif_transpose(raw).convert("RGB")
            return self.transform(image), assess_image_quality(image).passed


@torch.inference_mode()
def extract(model, frame, size, batch, device):
    loader = DataLoader(Photos(frame, size), batch_size=batch)
    features, logits, passed = [], [], []
    for i, (images, quality) in enumerate(loader):
        images = images.to(device)
        def encode(x):
            return model.classifier[:2](model.avgpool(model.features(x)))
        x = (encode(images) + encode(images.flip(3))) / 2
        features.append(x.cpu())
        logits.append(model.classifier[2](x).cpu())
        passed.append(quality)
        if i % 50 == 0:
            print(f"Extracting batch {i+1}/{len(loader)}", flush=True)
    return tuple(torch.cat(items).numpy() for items in (features, logits, passed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    cfg, skin, model = load_v3(device)
    print(device, skin.split.value_counts().to_dict(), flush=True)
    if args.check_only:
        x, z, q = extract(model, skin.head(2), cfg["img_size"], 2, device)
        print("V3 forward pass", x.shape, z.shape, "quality", q.tolist())
        print("Imagenette folder present:", OBJECTS.is_dir())
        return
    if not OBJECTS.is_dir():
        parser.error("Download Imagenette 320px first (see README)")
    frame = pd.concat([skin, object_rows(skin)], ignore_index=True)
    arrays = extract(model, frame, cfg["img_size"], args.batch_size, device)
    compare(frame, *arrays, cfg)


def adjust(z, score, weight, bias):
    result = z.copy()
    if weight:
        rest = logsumexp(z[:, :HEALTHY], axis=1)
        result[:, HEALTHY] += weight * (score + rest - z[:, HEALTHY]) + bias
    return result


def select_blend(z, score, y, quality):
    base = z.argmax(1)
    healthy = y == HEALTHY
    injury = np.isin(y, INJURY)
    best, choice = None, (0., 0.)
    for weight in (0., .1, .25, .5, .75, 1.):
        for bias in (np.arange(-3., 3.1, .25) if weight else [0.]):
            pred = adjust(z, score, weight, bias).argmax(1)
            if np.any(injury & (pred == HEALTHY) & (base != HEALTHY)):
                continue
            for mask in (np.ones(len(y), bool), quality):
                sick = mask & ~healthy
                if ((pred[sick] == HEALTHY).sum() > (base[sick] == HEALTHY).sum()
                        or (pred[mask] == y[mask]).sum() < (base[mask] == y[mask]).sum()
                        or (pred[mask & healthy] == HEALTHY).sum()
                        < (base[mask & healthy] == HEALTHY).sum()):
                    break
            else:
                rank = ((pred[healthy & quality] == HEALTHY).sum(),
                        -np.isin(pred[healthy & quality], INJURY).sum(),
                        (pred == y).sum())
                if best is None or rank > best:
                    best, choice = rank, (weight, float(bias))
    return choice


def gate_threshold(scores, y):
    # Reject strictly below the threshold. Preserve all validation injuries.
    limit = np.sort(scores)[len(scores) // 100]
    return float(min(limit, scores[np.isin(y, INJURY)].min()))


def nll(z, y):
    return float(np.mean(logsumexp(z, axis=1) - z[np.arange(len(y)), y]))


def metrics(z, y, accepted):
    pred = np.where(accepted, z.argmax(1), -1)
    healthy = y == HEALTHY
    injury = np.isin(y, INJURY)
    hits = int(((pred == HEALTHY) & healthy).sum())
    return dict(total=len(y), rejected=int((~accepted).sum()),
                correct_fraction=float((pred == y).mean()),
                healthy_total=int(healthy.sum()), healthy_correct=hits,
                healthy_recall=hits / max(1, int(healthy.sum())),
                healthy_precision=hits / int((pred == HEALTHY).sum()) if hits or (pred == HEALTHY).any() else None,
                healthy_as_burn=int((healthy & (pred == 2)).sum()),
                healthy_as_wound=int((healthy & np.isin(pred, INJURY[1:])).sum()),
                false_healthy=int((~healthy & (pred == HEALTHY)).sum()),
                injury_as_healthy=int((injury & (pred == HEALTHY)).sum()),
                injury_rejected=int((injury & ~accepted).sum()),
                confident_errors=int(((pred != y) & accepted & (softmax(z, axis=1).max(1) >= .7)).sum()),
                accepted_nll=nll(z[accepted], y[accepted]) if accepted.any() else None)


def compare(frame, x, z, quality, cfg):
    y = frame.label_id.to_numpy()
    skin = y >= 0
    train, val, test = [(frame.split == key).to_numpy() for key in ("train", "val", "test")]
    x = x.astype(float)
    x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)
    params = dict(base=cfg, normalize="l2")

    def head(name, mask, target):
        clf = LogisticRegression(class_weight="balanced", C=10, max_iter=1000)
        clf.fit(x[mask], target[mask])
        params[name] = dict(weights=clf.coef_[0].tolist(), intercept=float(clf.intercept_[0]))
        return clf.decision_function(x)

    gate = head("skin", train, skin)
    health = head("healthy", train & skin, y == HEALTHY)
    v = val & skin
    threshold = gate_threshold(gate[v & quality], y[v & quality])
    weight, bias = select_blend(z[v], health[v], y[v], quality[v])
    corrected = adjust(z, health, weight, bias)
    calibration = v & quality & (gate >= threshold)
    fit = minimize_scalar(lambda t: nll(corrected[calibration] / t, y[calibration]),
                          bounds=(.4, 4.), method="bounded")
    if not fit.success:
        raise RuntimeError("Temperature calibration failed")
    params.update(threshold=threshold, weight=weight, bias=bias, temperature=float(fit.x))
    report = {k: params[k] for k in ("threshold", "weight", "bias", "temperature")}
    t = test & skin
    for name, logits, accept in [("v3", z / cfg["temperature"], quality),
                                 ("v4", corrected / fit.x, quality & (gate >= threshold))]:
        report[name] = dict(classifier=metrics(logits[t], y[t], np.ones(t.sum(), bool)),
                            pipeline=metrics(logits[t], y[t], accept[t]))
        for group in ("seen", "held_out"):
            mask = test & ~skin & (frame.source == group).to_numpy()
            report[name][group] = dict(objects=int(mask.sum()), accepted=int(accept[mask].sum()),
                                       called_healthy=int((accept[mask] & (logits[mask].argmax(1) == HEALTHY)).sum()))
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in [("candidate", params), ("comparison", report)]:
        (OUT / f"{name}.json").write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
