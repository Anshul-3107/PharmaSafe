"""Build a local research manifest. No downloads or training."""
from pathlib import Path
import random

import pandas as pd

from ml.mode2.train_v4 import ROOT, object_rows
from scripts.data.dedup_utils import batch_inspect_images, cluster_near_duplicates

BASE = ROOT / "datasets/mode2_ood"
OUT = ROOT / "artifacts/mode2_gate_v52"
SPLITS = ("train", "val", "test")


def negatives():
    for split in SPLITS:
        paths = (BASE / "dtd/labels" / f"{split}1.txt").read_text().splitlines()
        for name in paths:
            yield BASE / "dtd/images" / name, split, "dtd"
    rng = random.Random(52)
    for source, folder in [("indoor67", "indoor67/Images"), ("fmd", "fmd/image")]:
        groups = sorted(p for p in (BASE / folder).iterdir() if p.is_dir())
        if len(groups) != (67 if source == "indoor67" else 10):
            raise ValueError(f"Check {folder}")
        rng.shuffle(groups)
        for i, group in enumerate(groups):
            paths = sorted(p for p in group.iterdir() if p.suffix.lower() in {".jpg", ".png"})
            rng.shuffle(paths)
            for j, path in enumerate(paths):
                # Hold out entire indoor scene categories. Keep fabric in each FMD split.
                index = i if source == "indoor67" else j
                yield path, ("test" if index % 7 == 0 else "val" if index % 7 == 1 else "train"), source
    for path in sorted((BASE / "local_test").rglob("*")):
        if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
            yield path, "test", "local"


def dedup(frame, hashes):
    valid = [i for i, h in enumerate(hashes) if h]
    data = frame.iloc[valid].copy()
    data["md5"] = [hashes[i]["md5"] for i in valid]
    data["cluster"] = cluster_near_duplicates([hashes[i] for i in valid], max_hamming=4)
    # Preserve V3 assignments, drop ambiguous negatives and prioritize held-out copies.
    skin = data[data.label_id >= 0]
    objects = data[~data.cluster.isin(skin.cluster)]
    objects = objects.assign(priority=objects.split.map(dict(train=1, val=2, test=3))
                             + objects.source.eq("local").astype(int))
    objects = objects.sort_values("priority", ascending=False, kind="stable").drop_duplicates("cluster")
    return pd.concat([skin, objects.drop(columns="priority")], ignore_index=True)


def prepare():
    skin = pd.read_csv(ROOT / "data/processed/mode2_v3_manifest.csv")
    for key in ("md5", "split_group_id", "dedup_cluster_id"):
        if skin[key].isna().any() or skin.groupby(key).split.nunique().max() != 1:
            raise ValueError(f"Invalid V3 {key}")
    extra = pd.DataFrame(negatives(), columns=["image_path", "split", "source"])
    extra["label_id"] = -1
    frame = pd.concat([skin.assign(source="skin"), object_rows(skin), extra], ignore_index=True)
    print("Inspecting", len(frame), "images", flush=True)
    hashes = batch_inspect_images([Path(p) for p in frame.image_path], min_side=64)
    if any(not h or h["md5"] != expected for h, expected in zip(hashes, skin.md5)):
        raise ValueError("Missing or changed V3 images")
    data = dedup(frame, hashes)
    print(pd.crosstab(data.source, data.split))
    OUT.mkdir(parents=True, exist_ok=True)
    data.to_csv(OUT / "candidates.csv", index=False)


if __name__ == "__main__":
    prepare()
