"""Build a research-only Mode 2 manifest. Never modify source images or v2."""
import csv
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from dedup_utils import batch_inspect_images, build_split_groups, cluster_near_duplicates

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "datasets"
OUT = ROOT / "data/processed"
LABELS = json.loads((OUT / "mode2_label_map.json").read_text())["label_to_id"]
VIRAL = {
    "normal": "healthy_skin", "healthy": "healthy_skin", "hfmd": "hfmd",
    "chickenpox": "chickenpox", "measles": "measles",
    "monkeypox": "monkeypox_cowpox", "cowpox": "monkeypox_cowpox",
}
ORIGINAL = re.compile(r"([a-z]+_\d+)_\d+", re.I)


def collect(excluded):
    with (OUT / "mode2_manifest.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        path = Path(row["image_path"])
        if not path.is_file():
            raise FileNotFoundError(path)
        row["family"] = ""
        row["group"] = "base:" + row["split_group_id"]
        if row["source"] == "mpox_v2_orig" and ORIGINAL.fullmatch(path.stem):
            row["group"] = "viral:" + path.stem.rsplit("_", 1)[0].lower()

    folders = {
        "arsenic_bd": "ArsenicSkinImageBD",
        "poxnet": "PoxNetX",
        "lesion": "Skin Lesion Dataset",
        "vitiligo_export": "Dermatological Images for Vitiligo Disease Dataset",
    }
    for source, folder in folders.items():
        files = sorted(p for p in (DATA / folder).rglob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg"})
        if not files:
            raise FileNotFoundError(folder)
        for path in files:
            category = path.parent.name.lower()
            group = family = ""
            if source == "arsenic_bd":
                if path.parent.parent.name != "Original" or category != "not_infacted":
                    excluded["arsenic_augmented_or_affected"] += 1
                    continue
                label = "healthy_skin"
            elif source == "vitiligo_export":
                label = {"healthy skin": "healthy_skin", "vitiligo disease": "vitiligo"}[category]
                family = path.name.split(".rf.")[0].lower()
            else:
                if source == "poxnet" and not path.stem.endswith("_real"):
                    excluded["poxnet_non_real_suffix"] += 1
                    continue
                if source == "lesion":
                    match = ORIGINAL.fullmatch(path.stem)
                    if not match:
                        excluded["lesion_numbered_variant"] += 1
                        continue
                    group = "viral:" + match[1].lower()
                label = VIRAL[category]
            rows.append(dict(image_path=str(path), source=source, label=label,
                             label_id=LABELS[label], group=group, family=family, split=""))
    return rows


def main():
    excluded = Counter()
    rows = collect(excluded)
    print("Checking", len(rows), "candidate images", flush=True)
    infos = batch_inspect_images([Path(r["image_path"]) for r in rows], min_side=96, max_workers=6)
    valid = []
    for row, info in zip(rows, infos):
        if info is None:
            excluded["invalid_or_under_96px"] += 1
            continue
        if row["split"] and row["md5"] != info["md5"]:
            raise ValueError("Modified base file: " + row["image_path"])
        valid.append({**row, **info})

    visual = cluster_near_duplicates(valid, max_hamming=4)
    clusters = build_split_groups(visual, [r["family"] for r in valid])
    groups = build_split_groups(clusters, [r["group"] for r in valid])
    buckets = defaultdict(list)
    previous = defaultdict(set)
    for row, cid, gid in zip(valid, clusters, groups):
        row.update(dedup_cluster_id=cid, split_group_id=gid)
        buckets[cid].append(row)
        if row["split"]:
            previous[gid].add(row["split"])

    kept = defaultdict(list)
    for items in buckets.values():
        if len({r["label"] for r in items}) > 1:
            excluded["label_conflict"] += len(items)
            continue
        # Prefer existing records and unaugmented validation/test exports.
        best = min(items, key=lambda r: (not r["split"], bool(r["family"]) and
                   Path(r["image_path"]).parents[1].name == "train", -r["width"] * r["height"]))
        excluded["duplicates_or_export_variants"] += len(items) - 1
        kept[best["split_group_id"]].append(best)

    strata = defaultdict(list)
    assigned = {}
    for gid, items in kept.items():
        if previous[gid]:
            # Never introduce a v2 training example into a held-out split.
            assigned[gid] = next(s for s in ("train", "val", "test") if s in previous[gid])
        elif any(r["family"] and Path(r["image_path"]).parents[1].name == "train" for r in items):
            assigned[gid] = "train"
        else:
            strata[items[0]["source"], items[0]["label"]].append(gid)
    rng = random.Random(42)
    for ids in strata.values():
        rng.shuffle(ids)
        n = round(len(ids) / 8)
        for i, gid in enumerate(ids):
            assigned[gid] = "test" if i < n else "val" if i < 2*n else "train"

    result = []
    for gid, items in kept.items():
        for row in items:
            row["split"] = assigned[gid]
            result.append(row)
    counts = {label: Counter(r["split"] for r in result if r["label"] == label) for label in LABELS}
    if any(set(c) != {"train", "val", "test"} for c in counts.values()):
        raise ValueError(counts)
    stats = dict(total=len(result), excluded=excluded, by_label=counts,
                 sources=Counter(r["source"] for r in result),
                 merged_base_split_groups=sum(len(v)>1 for v in previous.values()))
    fields = "image_path split label label_id source subject_id fitzpatrick monk_skin_tone width height md5 dedup_cluster_id split_group_id".split()
    with (OUT / "mode2_v3_manifest.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(result)
    (OUT / "mode2_v3_stats.json").write_text(json.dumps(stats, indent=2))
    print(stats)


if __name__ == "__main__":
    main()
