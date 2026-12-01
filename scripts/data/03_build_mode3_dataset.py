"""
Step 3: Curate, deduplicate, mask-encode, and split Mode 3 (Skincare & Face Analysis) dataset.
Sources:
  - Skin-Problem-Detection-Multiple-Clean.v1i.coco (multi-label COCO)
  - oily_dry_normal_dataset (oily / dry / normal)
  - skin_issues_dataset.py (acne / blackheades / dark spots / pores / wrinkles)
  - multi_class_skin_condition_dataset.py (normal / acne / wrinkles / Rosacea / dark_spots)
  - broad_skin_disease_dataset (DermaCon-IN facial rows for FST 3-6 fairness)

Outputs to D:/PharmaSafe/data/processed/:
  - mode3_manifest.csv
  - mode3_label_map.json
  - mode3_stats.json
"""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from tqdm import tqdm

from dedup_utils import batch_inspect_images, build_split_groups, cluster_near_duplicates

PROJECT_ROOT = Path(r"D:\PharmaSafe")
DATASETS_ROOT = PROJECT_ROOT / "datasets"
PROCESSED_ROOT = PROJECT_ROOT / "data" / "processed"

SEED = 42
TRAIN_RATIO = 0.75
VAL_RATIO = 0.125

MODE3_TRAITS = [
    "acne_blemishes",
    "dark_spots_pigmentation",
    "redness_irritation",
    "oily_shine",
    "dry_flaky",
    "enlarged_pores",
    "dark_circles",
    "wrinkles_aging",
    "normal_clear",
]

COCO_TO_TRAIT = {
    "acne": "acne_blemishes",
    "blackhead": "acne_blemishes",
    "whitehead": "acne_blemishes",
    "papules": "acne_blemishes",
    "pustules": "acne_blemishes",
    "nodules": "acne_blemishes",
    "darkspot": "dark_spots_pigmentation",
    "acne marks": "dark_spots_pigmentation",
    "melasma": "dark_spots_pigmentation",
    "freckle": "dark_spots_pigmentation",
    "skinredness": "redness_irritation",
    "vascular": "redness_irritation",
    "oily": "oily_shine",
    "dry": "dry_flaky",
    "Englarged Pores": "enlarged_pores",
    "pores": "enlarged_pores",
    "dark circle": "dark_circles",
    "wrinkle": "wrinkles_aging",
    "normal skin": "normal_clear",
}

DERMACON_FACE_PARTS = (
    "Head Cheeks",
    "Head Forehead",
    "Head Chin",
    "Head Nose",
    "Head Temples",
)

DERMACON_SKINCARE_MAP = {
    "Acne": "acne_blemishes",
    "Acne Conglobata": "acne_blemishes",
    "Milia": "acne_blemishes",
    "Melasma": "dark_spots_pigmentation",
    "Post-Inflammatory hyperpigmentation": "dark_spots_pigmentation",
    "Lichen Planus pigmentosus": "dark_spots_pigmentation",
    "Rosacea": "redness_irritation",
    "Topical Steroid Damaged Face": "redness_irritation",
    "Steroid Induced Facies": "redness_irritation",
    "Photodermatitis": "redness_irritation",
    "Xerosis": "dry_flaky",
    "Dryness (xerosis)": "dry_flaky",
}


def empty_vec() -> dict[str, int]:
    return {t: 0 for t in MODE3_TRAITS}


def collect_raw_candidates() -> tuple[list[dict], Counter]:
    candidates: list[dict] = []
    excluded: Counter = Counter()

    # 1. Skin-Problem-Detection-Multiple-Clean.v1i.coco
    coco_root = DATASETS_ROOT / "Skin-Problem-Detection-Multiple-Clean.v1i.coco"
    for split_name in ["train", "valid", "test"]:
        sp = coco_root / split_name
        ann_path = sp / "_annotations.coco.json"
        if not ann_path.exists():
            continue
        with open(ann_path, encoding="utf-8") as f:
            data = json.load(f)
        cats = {c["id"]: c["name"] for c in data["categories"]}
        img_anns: dict[int, set[str]] = defaultdict(set)
        for ann in data["annotations"]:
            cname = cats.get(ann["category_id"], "")
            mapped = COCO_TO_TRAIT.get(cname)
            if mapped:
                img_anns[ann["image_id"]].add(mapped)

        for im in data["images"]:
            traits = img_anns.get(im["id"], set())
            if not traits:
                excluded["coco:unlabeled_or_artifact_only"] += 1
                continue
            img_path = sp / im["file_name"]
            if not img_path.exists():
                excluded["coco:missing_file"] += 1
                continue
            labels = empty_vec()
            masks = {t: 1 for t in MODE3_TRAITS}
            for tr in traits:
                labels[tr] = 1
            if any(labels[t] == 1 for t in MODE3_TRAITS if t != "normal_clear"):
                labels["normal_clear"] = 0
            candidates.append(
                {
                    "image_path": str(img_path),
                    "source": "roboflow_skin_problem_coco",
                    "raw_label": ",".join(sorted(traits)),
                    "subject_id": None,
                    "fitzpatrick": "",
                    "labels": labels,
                    "masks": masks,
                }
            )

    # 2. Oily-Dry-Skin-Types
    odn_root = DATASETS_ROOT / "oily_dry_normal_dataset" / "Oily-Dry-Skin-Types"
    for split_name in ["train", "valid", "test"]:
        sp = odn_root / split_name
        if not sp.is_dir():
            continue
        for cls_name in ["oily", "dry", "normal"]:
            cp = sp / cls_name
            if not cp.is_dir():
                continue
            for img_path in sorted(cp.iterdir()):
                if img_path.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                    continue
                labels = empty_vec()
                if cls_name == "normal":
                    labels["normal_clear"] = 1
                    masks = {t: 1 for t in MODE3_TRAITS}
                elif cls_name == "oily":
                    labels["oily_shine"] = 1
                    masks = empty_vec()
                    masks["oily_shine"] = 1
                    masks["dry_flaky"] = 1
                    masks["normal_clear"] = 1
                else:  # dry
                    labels["dry_flaky"] = 1
                    masks = empty_vec()
                    masks["oily_shine"] = 1
                    masks["dry_flaky"] = 1
                    masks["normal_clear"] = 1
                candidates.append(
                    {
                        "image_path": str(img_path),
                        "source": "oily_dry_normal",
                        "raw_label": cls_name,
                        "subject_id": None,
                        "fitzpatrick": "",
                        "labels": labels,
                        "masks": masks,
                    }
                )

    # 3. Skin Issues Dataset (Skin v2)
    si_root = DATASETS_ROOT / "skin_issues_dataset.py" / "Skin v2"
    si_map = {
        "acne": "acne_blemishes",
        "blackheades": "acne_blemishes",
        "dark spots": "dark_spots_pigmentation",
        "pores": "enlarged_pores",
        "wrinkles": "wrinkles_aging",
    }
    si_observed = ["acne_blemishes", "dark_spots_pigmentation", "enlarged_pores", "wrinkles_aging", "normal_clear"]
    for folder_name, target_trait in si_map.items():
        cp = si_root / folder_name
        if not cp.is_dir():
            continue
        for img_path in sorted(cp.iterdir()):
            if img_path.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                continue
            labels = empty_vec()
            labels[target_trait] = 1
            masks = empty_vec()
            for t in si_observed:
                masks[t] = 1
            candidates.append(
                {
                    "image_path": str(img_path),
                    "source": "skin_issues_v2",
                    "raw_label": folder_name,
                    "subject_id": None,
                    "fitzpatrick": "",
                    "labels": labels,
                    "masks": masks,
                }
            )

    # 4. Multi-Class Skin Condition Dataset (excluding class3_Eczema)
    msc_root = DATASETS_ROOT / "multi_class_skin_condition_dataset.py" / "SKIN_PROJECT_CLEANED2 copy"
    msc_map = {
        "class0_normal": "normal_clear",
        "class1_acne": "acne_blemishes",
        "class2_wrinkles": "wrinkles_aging",
        "class4_Rosacea": "redness_irritation",
        "class5_dark_spots": "dark_spots_pigmentation",
    }
    msc_observed = [
        "acne_blemishes",
        "dark_spots_pigmentation",
        "redness_irritation",
        "wrinkles_aging",
        "normal_clear",
    ]
    for split_name in ["train", "val"]:
        sp = msc_root / split_name
        if not sp.is_dir():
            continue
        for folder_name, target_trait in msc_map.items():
            cp = sp / folder_name
            if not cp.is_dir():
                continue
            for img_path in sorted(cp.iterdir()):
                if img_path.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                    continue
                labels = empty_vec()
                labels[target_trait] = 1
                if target_trait == "normal_clear":
                    masks = {t: 1 for t in MODE3_TRAITS}
                else:
                    masks = empty_vec()
                    for t in msc_observed:
                        masks[t] = 1
                candidates.append(
                    {
                        "image_path": str(img_path),
                        "source": "msc_skincare",
                        "raw_label": folder_name,
                        "subject_id": None,
                        "fitzpatrick": "",
                        "labels": labels,
                        "masks": masks,
                    }
                )

    # 5. DermaCon-IN facial skincare-relevant rows
    dermacon_img_dir = DATASETS_ROOT / "broad_skin_disease_dataset" / "DATASET" / "images"
    dermacon_csv = DATASETS_ROOT / "broad_skin_disease_dataset" / "METADATA" / "Skin_Metadata-1.csv"
    with open(dermacon_csv, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            bp = row.get("Body_part", "")
            if not any(fp in bp for fp in DERMACON_FACE_PARTS):
                continue
            dl = row["Disease_label"].strip()
            target_trait = DERMACON_SKINCARE_MAP.get(dl)
            if not target_trait:
                excluded[f"dermacon_face:{dl}"] += 1
                continue
            img_path = dermacon_img_dir / row["Image_name"].strip()
            if not img_path.exists():
                continue
            labels = empty_vec()
            labels[target_trait] = 1
            masks = empty_vec()
            masks[target_trait] = 1
            masks["normal_clear"] = 1
            candidates.append(
                {
                    "image_path": str(img_path),
                    "source": "dermacon_face",
                    "raw_label": dl,
                    "subject_id": f"dermacon_{row['Subject_ID'].strip()}",
                    "fitzpatrick": row.get("Fitzpatrick", "").strip(),
                    "labels": labels,
                    "masks": masks,
                }
            )

    return candidates, excluded


def merge_duplicate_cluster(items: list[dict]) -> dict:
    """
    Merges multiple duplicate copies of the same image across datasets,
    combining observed positive labels and masks without losing annotations.
    """
    source_rank = {
        "roboflow_skin_problem_coco": 0,
        "dermacon_face": 1,
        "oily_dry_normal": 2,
        "skin_issues_v2": 3,
        "msc_skincare": 4,
    }
    items_sorted = sorted(items, key=lambda it: (source_rank.get(it["source"], 99), -it["width"] * it["height"]))
    rep = dict(items_sorted[0])

    merged_labels = empty_vec()
    merged_masks = empty_vec()
    sources_seen = sorted({it["source"] for it in items})
    raw_labels_seen = sorted({it["raw_label"] for it in items})

    for t in MODE3_TRAITS:
        known_vals = [it["labels"][t] for it in items if it["masks"][t] == 1]
        if known_vals:
            merged_masks[t] = 1
            merged_labels[t] = 1 if any(v == 1 for v in known_vals) else 0

    if any(merged_labels[t] == 1 for t in MODE3_TRAITS if t != "normal_clear"):
        merged_labels["normal_clear"] = 0
        merged_masks["normal_clear"] = 1

    rep["labels"] = merged_labels
    rep["masks"] = merged_masks
    rep["source"] = "+".join(sources_seen)
    rep["raw_label"] = "|".join(raw_labels_seen)
    return rep


def stratified_multilabel_group_split(records: list[dict], seed: int = SEED) -> dict[int, str]:
    """
    Splits split_group_ids into train / val / test (~75 / 12.5 / 12.5)
    stratified by the rarest positive trait in each group.
    """
    rng = np.random.default_rng(seed)
    trait_pos_counts = {
        t: sum(1 for r in records if r["labels"][t] == 1 and r["masks"][t] == 1)
        for t in MODE3_TRAITS
    }

    groups: dict[int, list[dict]] = defaultdict(list)
    for r in records:
        groups[r["split_group_id"]].append(r)

    anchor_to_gids: dict[str, list[int]] = defaultdict(list)
    for gid, items in groups.items():
        pos_traits = [t for t in MODE3_TRAITS if any(it["labels"][t] == 1 and it["masks"][t] == 1 for it in items)]
        if pos_traits:
            anchor = min(pos_traits, key=lambda t: trait_pos_counts[t])
        else:
            anchor = "none"
        anchor_to_gids[anchor].append(gid)

    gid_to_split: dict[int, str] = {}
    for anchor, gids in sorted(anchor_to_gids.items()):
        gids = list(gids)
        rng.shuffle(gids)
        n = len(gids)
        if n == 1:
            gid_to_split[gids[0]] = "train"
            continue
        if n == 2:
            gid_to_split[gids[0]] = "train"
            gid_to_split[gids[1]] = "val"
            continue

        n_val = max(1, round(n * VAL_RATIO))
        n_test = max(1, round(n * (1.0 - TRAIN_RATIO - VAL_RATIO)))
        if n_val + n_test >= n:
            n_val = 1
            n_test = 1
        n_train = n - n_val - n_test

        for g in gids[:n_train]:
            gid_to_split[g] = "train"
        for g in gids[n_train : n_train + n_val]:
            gid_to_split[g] = "val"
        for g in gids[n_train + n_val :]:
            gid_to_split[g] = "test"

    return gid_to_split


def main() -> None:
    PROCESSED_ROOT.mkdir(parents=True, exist_ok=True)
    candidates, excluded = collect_raw_candidates()
    print(f"Collected {len(candidates)} candidate Mode 3 records.")

    print("Hashing & validating Mode 3 images...")
    infos = batch_inspect_images([Path(rec["image_path"]) for rec in candidates], min_side=64, max_workers=8)
    valid_records: list[dict] = []
    dropped_invalid = 0
    for rec, info in zip(candidates, infos):
        if info is None:
            dropped_invalid += 1
            continue
        rec.update(info)
        valid_records.append(rec)

    print(f"Valid images (>=64px & readable): {len(valid_records)} (dropped {dropped_invalid})")

    # Visual deduplication across all Mode 3 sources (MD5 + DCT pHash <= 3)
    dedup_cids = cluster_near_duplicates(valid_records, max_hamming=3)
    for rec, cid in zip(valid_records, dedup_cids):
        rec["dedup_cluster_id"] = cid

    clusters: dict[int, list[dict]] = defaultdict(list)
    for rec in valid_records:
        clusters[rec["dedup_cluster_id"]].append(rec)

    dedup_records: list[dict] = []
    dups_merged = 0
    for cid, items in clusters.items():
        dups_merged += len(items) - 1
        dedup_records.append(merge_duplicate_cluster(items))

    print(f"After cross-dataset deduplication & label merge: {len(dedup_records)} unique images (merged {dups_merged} duplicates)")

    # Subject + visual cluster split groups
    split_gids = build_split_groups(
        [r["dedup_cluster_id"] for r in dedup_records],
        [r["subject_id"] for r in dedup_records],
    )
    for rec, gid in zip(dedup_records, split_gids):
        rec["split_group_id"] = gid

    gid_to_split = stratified_multilabel_group_split(dedup_records, seed=SEED)
    for rec in dedup_records:
        rec["split"] = gid_to_split[rec["split_group_id"]]

    # Save manifest CSV
    manifest_path = PROCESSED_ROOT / "mode3_manifest.csv"
    label_cols = [f"label_{t}" for t in MODE3_TRAITS]
    mask_cols = [f"mask_{t}" for t in MODE3_TRAITS]
    fieldnames = (
        [
            "image_path",
            "split",
            "source",
            "raw_label",
            "subject_id",
            "fitzpatrick",
            "width",
            "height",
            "md5",
            "dedup_cluster_id",
            "split_group_id",
        ]
        + label_cols
        + mask_cols
    )

    with open(manifest_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for rec in dedup_records:
            row = {
                "image_path": rec["image_path"],
                "split": rec["split"],
                "source": rec["source"],
                "raw_label": rec["raw_label"],
                "subject_id": rec.get("subject_id") or "",
                "fitzpatrick": rec.get("fitzpatrick", ""),
                "width": rec["width"],
                "height": rec["height"],
                "md5": rec["md5"],
                "dedup_cluster_id": rec["dedup_cluster_id"],
                "split_group_id": rec["split_group_id"],
            }
            for t in MODE3_TRAITS:
                row[f"label_{t}"] = rec["labels"][t]
                row[f"mask_{t}"] = rec["masks"][t]
            writer.writerow(row)

    # Save label map
    label_map_path = PROCESSED_ROOT / "mode3_label_map.json"
    with open(label_map_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "num_traits": len(MODE3_TRAITS),
                "traits": MODE3_TRAITS,
                "id_to_trait": {str(i): t for i, t in enumerate(MODE3_TRAITS)},
                "trait_to_id": {t: i for i, t in enumerate(MODE3_TRAITS)},
            },
            f,
            indent=2,
        )

    # Compute & save stats
    split_counts = Counter(r["split"] for r in dedup_records)
    trait_stats: dict[str, dict] = {}
    for t in MODE3_TRAITS:
        pos_by_split = Counter(r["split"] for r in dedup_records if r["labels"][t] == 1 and r["masks"][t] == 1)
        known_by_split = Counter(r["split"] for r in dedup_records if r["masks"][t] == 1)
        trait_stats[t] = {
            "positive_total": sum(pos_by_split.values()),
            "positive_train": pos_by_split.get("train", 0),
            "positive_val": pos_by_split.get("val", 0),
            "positive_test": pos_by_split.get("test", 0),
            "known_total": sum(known_by_split.values()),
        }

    stats = {
        "total_candidates": len(candidates),
        "dropped_invalid_or_tiny": dropped_invalid,
        "duplicates_merged": dups_merged,
        "final_total": len(dedup_records),
        "split_totals": dict(split_counts),
        "source_totals": dict(Counter(r["source"] for r in dedup_records)),
        "trait_stats": trait_stats,
        "excluded_counts": dict(excluded.most_common(30)),
    }
    stats_path = PROCESSED_ROOT / "mode3_stats.json"
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)

    print(f"\nSaved Mode 3 manifest to {manifest_path}")
    print(f"Saved Mode 3 stats to {stats_path}")
    print("Split totals:", stats["split_totals"])
    for t, ts in trait_stats.items():
        print(
            f"  {t:25s} -> pos={ts['positive_total']:5d} "
            f"(train={ts['positive_train']:4d}, val={ts['positive_val']:4d}, test={ts['positive_test']:4d}) "
            f"| known={ts['known_total']:5d}"
        )


if __name__ == "__main__":
    main()
