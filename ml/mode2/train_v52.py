"""Isolated binary skin gate experiment. Explicit fetch only. No serving changes."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms as T
from torchvision.models import mobilenet_v3_large, MobileNet_V3_Large_Weights

from ml.mode2.prepare_v52 import OUT, SPLITS
from ml.mode2.screen_v52 import photo
from ml.mode2.train_v4 import INJURY

WEIGHTS = MobileNet_V3_Large_Weights.IMAGENET1K_V2


def model():
    path = Path(torch.hub.get_dir()) / "checkpoints" / WEIGHTS.url.split("/")[-1]
    if not path.exists():
        raise FileNotFoundError("Run python -m ml.mode2.train_v52 --fetch")
    if not hashlib.sha256(path.read_bytes()).hexdigest().startswith(path.stem.split("-")[-1]):
        raise ValueError("Unexpected MobileNet weights")
    net = mobilenet_v3_large(weights=None)
    net.load_state_dict(torch.load(path, weights_only=True, map_location="cpu"))
    net.classifier[-1] = nn.Linear(net.classifier[-1].in_features, 1)
    return net


class Photos(Dataset):
    def __init__(self, frame, train):
        self.paths = frame.image_path.tolist()
        self.labels = torch.tensor((frame.label_id >= 0).to_numpy(), dtype=torch.float32)
        ops = [T.Resize((224, 224))]
        if train:
            ops += [T.RandomHorizontalFlip(), T.ColorJitter(.15, .15, .1)]
        self.transform = T.Compose(ops + [T.ToTensor(), T.Normalize(
            [.485, .456, .406], [.229, .224, .225])])

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        return self.transform(photo(self.paths[i])), self.labels[i]


def threshold(frame, scores):
    # Largest validation cutoff retaining >=98% of skin and >=99% of injuries.
    if not np.isfinite(scores).all():
        raise ValueError("Nonfinite validation scores")
    limits = []
    for mask, percent in [(frame.label_id >= 0, 2), (frame.label_id.isin(INJURY), 1)]:
        group = np.sort(scores[mask.to_numpy()])
        if not len(group):
            raise ValueError("Missing validation skin or injuries")
        limits.append(float(group[len(group) * percent // 100]))
    return min(limits)


def report(frame, scores, cutoff):
    passed = scores >= cutoff
    def counts(mask):
        return dict(accepted=int(passed[mask].sum()), total=int(mask.sum()))
    return {"skin": counts(frame.label_id >= 0), "injury": counts(frame.label_id.isin(INJURY)),
            "objects": counts(frame.label_id < 0),
            "sources": {s: counts(frame.source == s) for s in frame.source.unique()},
            "classes": {s: counts(frame.label == s) for s in frame.label.dropna().unique()}}


@torch.inference_mode()
def predict(net, loader, device):
    net.eval()
    return torch.cat([net(x.to(device)).flatten().sigmoid().cpu() for x, _ in loader]).numpy()


def run(args):
    torch.manual_seed(52)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    path = OUT / "screened.csv"
    if path.stat().st_mtime_ns < (OUT / "candidates.csv").stat().st_mtime_ns:
        raise ValueError("Candidates changed. Rerun python -m ml.mode2.screen_v52")
    frame = pd.read_csv(path)
    if frame.exclude.dtype != bool or (frame.exclude & (~frame.split.eq("train") | frame.label_id.ge(0))).any():
        raise ValueError("Invalid screening flags")
    frame = frame[~frame.exclude]
    if frame.groupby("cluster").split.nunique().max() != 1:
        raise ValueError("Duplicate clusters across splits")
    train, val, test = [frame[frame.split == s] for s in SPLITS]
    if any(set(part.label_id >= 0) != {True, False} for part in (train, val, test)):
        raise ValueError("Both classes are required in each split")
    if len(train) < args.batch:
        raise ValueError("Batch larger than training set")
    def loader(data, training=False):
        return DataLoader(Photos(data, training), batch_size=args.batch, shuffle=training,
                          num_workers=args.workers, persistent_workers=args.workers > 0,
                          drop_last=training)
    net = model().to(device)
    optimizer = torch.optim.AdamW(net.parameters(), lr=1e-4)
    weight = (train.label_id < 0).sum() / (train.label_id >= 0).sum()
    loss = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(weight, device=device))
    training, validation = loader(train, True), loader(val)
    best = float("inf")
    checkpoint = OUT / "best.pt"
    for epoch in range(args.epochs):
        net.train()
        for x, y in training:
            optimizer.zero_grad(set_to_none=True)
            loss(net(x.to(device)).flatten(), y.to(device)).backward()
            optimizer.step()
        scores = predict(net, validation, device)
        cutoff = threshold(val, scores)
        metrics = report(val, scores, cutoff)
        errors = metrics["objects"]["accepted"]
        print(epoch + 1, "validation objects accepted", metrics["objects"], flush=True)
        if errors < best:
            best = errors
            torch.save(dict(state=net.state_dict(), threshold=cutoff, epoch=epoch+1,
                            validation=metrics, manifest_sha256=hashlib.sha256(path.read_bytes()).hexdigest()),
                       checkpoint)
    saved = torch.load(checkpoint, weights_only=True, map_location="cpu")
    net.load_state_dict(saved.pop("state"))
    scores = predict(net, loader(test), device)
    saved["test"] = report(test, scores, saved["threshold"])
    test.assign(score=scores).to_csv(OUT / "test_scores.csv", index=False)
    (OUT / "report.json").write_text(json.dumps(saved, indent=2))
    print(saved["test"]["sources"], OUT / "report.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--workers", type=int, default=0)
    args = parser.parse_args()
    if args.fetch:
        WEIGHTS.get_state_dict(progress=True, check_hash=True)
    elif args.epochs < 1 or args.batch < 2:
        parser.error("Use positive epochs and batch >= 2")
    else:
        run(args)
