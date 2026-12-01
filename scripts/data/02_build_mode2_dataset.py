"""
Step 2: Curate, deduplicate, and split Mode 2 (Medical Skin & Wound Care) dataset.
Sources:
  - broad_skin_disease_dataset (DermaCon-IN, Subject_ID preserved)
  - Mpox_kaggle_dataset (Original Images fold1 only; no pre-augmented leakage)
  - wounds_dataset (Abrasions, Bruises, Burns, Cut, Laceration, Stab_wound)
  - additional_burn_dataset (paired YOLO images, preserving burn degree metadata)
  - multi_class_skin_condition_dataset (class3_Eczema only)

Outputs to D:/PharmaSafe/data/processed/:
  - mode2_manifest.csv
  - mode2_label_map.json
  - mode2_stats.json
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
VAL_RATIO = 0.125  # remaining ~0.125 -> test

# Unified 17-class Mode 2 taxonomy
MODE2_CLASSES = [
    "fungal_ringworm",
    "eczema_dermatitis",
    "burns",
    "vitiligo",
    "psoriasis_lichen",
    "scabies_parasitic",
    "acne_follicular",
    "bacterial_skin_infection",
    "urticaria_hives",
    "herpes_shingles",
    "chickenpox",
    "hfmd",
    "measles",
    "monkeypox_cowpox",
    "abrasion_bruise",
    "cut_laceration_wound",
    "healthy_skin",
]

DERMACON_EXACT_MAP = {
    # Fungal / Ringworm
    "Tinea Cruris": "fungal_ringworm",
    "Tinea Corporis": "fungal_ringworm",
    "Tinea Faciei": "fungal_ringworm",
    "Steroid Modified Tinea": "fungal_ringworm",
    "Tinea Versicolor": "fungal_ringworm",
    "Candidal Intertrigo": "fungal_ringworm",
    "Tinea Capitis": "fungal_ringworm",
    "Tinea": "fungal_ringworm",
    "Tinea Manuum": "fungal_ringworm",
    "Tinea pedis": "fungal_ringworm",
    "Infected Tinea": "fungal_ringworm",
    "Tinea Infected with secondary bacterial Infection": "fungal_ringworm",
    "Eczemated Tinea": "fungal_ringworm",
    "Candidal Balanoposthitis": "fungal_ringworm",
    "Candidal Vulvovaginitis": "fungal_ringworm",
    "Onychomycosis": "fungal_ringworm",
    "Oral Candidiasis": "fungal_ringworm",
    "Tinea Incognito": "fungal_ringworm",
    # Eczema & Dermatitis
    "Eczema": "eczema_dermatitis",
    "Infected Eczema": "eczema_dermatitis",
    "Ear Eczema": "eczema_dermatitis",
    "Disseminated Eczema": "eczema_dermatitis",
    "Dry Discoid Eczema": "eczema_dermatitis",
    "Crusted eczematous dermatitis": "eczema_dermatitis",
    "Chronic eczema with secondary infection": "eczema_dermatitis",
    "Contact Dermatitis": "eczema_dermatitis",
    "Allergic Contact Dermatitis": "eczema_dermatitis",
    "Contact Dermatitis with secondary infection": "eczema_dermatitis",
    "Seborrheic Dermatitis": "eczema_dermatitis",
    "Photodermatitis": "eczema_dermatitis",
    "Scrotal Dermatitis": "eczema_dermatitis",
    "Atopic Dermatitis": "eczema_dermatitis",
    "Actinic Dermatitis": "eczema_dermatitis",
    "Chronic actinic dermatitis": "eczema_dermatitis",
    "Textile Dermatitis": "eczema_dermatitis",
    "Phytophotodermatitis": "eczema_dermatitis",
    "Sweat Dermatitis": "eczema_dermatitis",
    "Pruritic dermatitis": "eczema_dermatitis",
    "Paederus dermatitis": "eczema_dermatitis",
    "Pellagra dermatitis": "eczema_dermatitis",
    "Diaper Dermatitis": "eczema_dermatitis",
    "Kumkum Dermatitis": "eczema_dermatitis",
    "Nutritional Dermatitis": "eczema_dermatitis",
    "Perioral dermatitis": "eczema_dermatitis",
    "Lichen Simplex Chronicus": "eczema_dermatitis",
    "Polymorphous Light Eruption": "eczema_dermatitis",
    "Cheilitis": "eczema_dermatitis",
    "Xerosis": "eczema_dermatitis",
    "Xerosis vulgaris": "eczema_dermatitis",
    "Dryness (xerosis)": "eczema_dermatitis",
    "Prurigo nodularis": "eczema_dermatitis",
    "Prurigo Simplex": "eczema_dermatitis",
    "Prurigo": "eczema_dermatitis",
    # Burns
    "Burn of skin": "burns",
    "Sunburn": "burns",
    # Vitiligo
    "Vitiligo": "vitiligo",
    # Psoriasis & Lichenoid
    "Psoriasis": "psoriasis_lichen",
    "Chronic plaque psoriasis": "psoriasis_lichen",
    "Guttate Psoriasis": "psoriasis_lichen",
    "Psoriasis Vulgaris": "psoriasis_lichen",
    "Palmar psoriasis": "psoriasis_lichen",
    "Inverse psoriasis": "psoriasis_lichen",
    "Pustular psoriasis": "psoriasis_lichen",
    "Lichen Planus": "psoriasis_lichen",
    "Lichen Planus pigmentosus": "psoriasis_lichen",
    "Hypertrophic Lichen Planus": "psoriasis_lichen",
    "Lichen nitidus": "psoriasis_lichen",
    "Lichen sclerosus": "psoriasis_lichen",
    "Lichen planopilaris": "psoriasis_lichen",
    "Pityriasis rosea": "psoriasis_lichen",
    "Pityriasis lichenoides chronica": "psoriasis_lichen",
    # Scabies / Parasitic
    "Scabies": "scabies_parasitic",
    "Nodular Scabies": "scabies_parasitic",
    "Scabies Infected": "scabies_parasitic",
    "Pustular Scabies": "scabies_parasitic",
    # Acne & Follicular
    "Acne": "acne_follicular",
    "Acne Conglobata": "acne_follicular",
    "Truncal Acne": "acne_follicular",
    "Folliculitis": "acne_follicular",
    "Folliculitis Decalvans": "acne_follicular",
    "Pseudofolliculitis barbae": "acne_follicular",
    "Hidradenitis": "acne_follicular",
    "Acne Keloidalis": "acne_follicular",
    # Bacterial skin infections
    "Pyoderma": "bacterial_skin_infection",
    "Furuncle": "bacterial_skin_infection",
    "Impetigo": "bacterial_skin_infection",
    "Infected Keratoderma": "bacterial_skin_infection",
    # Urticaria / Hives / Acute allergic eruptions
    "Urticaria": "urticaria_hives",
    "Pruritic Urticarial Papules": "urticaria_hives",
    "Urticarial vasculitis": "urticaria_hives",
    "Fixed Drug Eruption": "urticaria_hives",
    "Drug eruption": "urticaria_hives",
    "Insect Bite Reaction": "urticaria_hives",
    # Herpes / Shingles
    "Herpes Zoster": "herpes_shingles",
    "Herpes genitalis": "herpes_shingles",
    "Herpes Labialis": "herpes_shingles",
    # Viral Exanthems
    "Chickenpox exanthem": "chickenpox",
    "Varicella Zoster": "chickenpox",
    "Viral exanthem": "measles",
}

MPOX_MAP = {
    "Chickenpox": "chickenpox",
    "HFMD": "hfmd",
    "Measles": "measles",
    "Monkeypox": "monkeypox_cowpox",
    "Cowpox": "monkeypox_cowpox",
    "Healthy": "healthy_skin",
}

WOUNDS_MAP = {
    "Burns": "burns",
    "Abrasions": "abrasion_bruise",
    "Bruises": "abrasion_bruise",
    "Cut": "cut_laceration_wound",
    "Laceration": "cut_laceration_wound",
    "Stab_wound": "cut_laceration_wound",
    # Ingrown_nails excluded (too niche/distinct from cutaneous wound classes)
}


def collect_raw_candidates() -> tuple[list[dict], Counter]:
    candidates: list[dict] = []
    excluded: Counter = Counter()

    # 1. DermaCon-IN
    dermacon_img_dir = DATASETS_ROOT / "broad_skin_disease_dataset" / "DATASET" / "images"
    dermacon_csv = DATASETS_ROOT / "broad_skin_disease_dataset" / "METADATA" / "Skin_Metadata-1.csv"
    with open(dermacon_csv, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            raw_lbl = row["Disease_label"].strip()
            target = DERMACON_EXACT_MAP.get(raw_lbl)
            if target is None:
                excluded[f"dermacon:{raw_lbl}"] += 1
                continue
            img_path = dermacon_img_dir / row["Image_name"].strip()
            if not img_path.exists():
                excluded["dermacon:missing_file"] += 1
                continue
            candidates.append(
                {
                    "image_path": str(img_path),
                    "source": "dermacon_in",
                    "raw_label": raw_lbl,
                    "label": target,
                    "subject_id": f"dermacon_{row['Subject_ID'].strip()}",
                    "fitzpatrick": row.get("Fitzpatrick", "").strip(),
                    "monk_skin_tone": row.get("Monk_skin_tone", "").strip(),
                    "body_part": row.get("Body_part", "").strip(),
                    "descriptors": row.get("Descriptors", "").strip(),
                    "burn_degrees": "",
                }
            )

    # 2. Mpox Original Images (fold1 Train + Valid + Test = 755 unique images)
    mpox_fold1 = DATASETS_ROOT / "Mpox_kaggle_dataset" / "Original Images" / "Original Images" / "FOLDS" / "fold1"
    for split_dir in ["Train", "Valid", "Test"]:
        sp = mpox_fold1 / split_dir
        if not sp.is_dir():
            continue
        for cls_dir in sorted(sp.iterdir()):
            if not cls_dir.is_dir():
                continue
            target = MPOX_MAP.get(cls_dir.name)
            if target is None:
                excluded[f"mpox:{cls_dir.name}"] += len(list(cls_dir.iterdir()))
                continue
            for img_path in sorted(cls_dir.iterdir()):
                if img_path.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                    continue
                candidates.append(
                    {
                        "image_path": str(img_path),
                        "source": "mpox_v2_orig",
                        "raw_label": cls_dir.name,
                        "label": target,
                        "subject_id": None,
                        "fitzpatrick": "",
                        "monk_skin_tone": "",
                        "body_part": "",
                        "descriptors": "",
                        "burn_degrees": "",
                    }
                )

    # 3. Wounds Dataset
    wounds_dir = DATASETS_ROOT / "wounds_dataset" / "Wound_dataset"
    for cls_dir in sorted(wounds_dir.iterdir()):
        if not cls_dir.is_dir():
            continue
        target = WOUNDS_MAP.get(cls_dir.name)
        if target is None:
            excluded[f"wounds:{cls_dir.name}"] += len(list(cls_dir.iterdir()))
            continue
        for img_path in sorted(cls_dir.iterdir()):
            if img_path.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                continue
            candidates.append(
                {
                    "image_path": str(img_path),
                    "source": "wounds_dataset",
                    "raw_label": cls_dir.name,
                    "label": target,
                    "subject_id": None,
                    "fitzpatrick": "",
                    "monk_skin_tone": "",
                    "body_part": "",
                    "descriptors": "",
                    "burn_degrees": "",
                }
            )

    # 4. Additional Burn Dataset (paired YOLO images only)
    burn_dir = DATASETS_ROOT / "additional_burn_dataset"
    for img_path in sorted(burn_dir.iterdir()):
        if not img_path.is_file() or img_path.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        txt_path = img_path.with_suffix(".txt")
        if not txt_path.exists():
            excluded["additional_burn:missing_txt"] += 1
            continue
        lines = [l.strip() for l in txt_path.read_text(encoding="utf-8", errors="ignore").splitlines() if l.strip()]
        if not lines:
            excluded["additional_burn:empty_txt"] += 1
            continue
        degrees = sorted({l.split()[0] for l in lines})
        candidates.append(
            {
                "image_path": str(img_path),
                "source": "additional_burn",
                "raw_label": "burn_degree_" + "+".join(degrees),
                "label": "burns",
                "subject_id": None,
                "fitzpatrick": "",
                "monk_skin_tone": "",
                "body_part": "",
                "descriptors": "",
                "burn_degrees": ",".join(degrees),
            }
        )

    # 5. Multi-Class Skin Condition Dataset (class3_Eczema boost)
    msc_root = DATASETS_ROOT / "multi_class_skin_condition_dataset.py" / "SKIN_PROJECT_CLEANED2 copy"
    for split_name in ["train", "val"]:
        ecz_dir = msc_root / split_name / "class3_Eczema"
        if not ecz_dir.is_dir():
            continue
        for img_path in sorted(ecz_dir.iterdir()):
            if img_path.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                continue
            candidates.append(
                {
                    "image_path": str(img_path),
                    "source": "msc_eczema",
                    "raw_label": "class3_Eczema",
                    "label": "eczema_dermatitis",
                    "subject_id": None,
                    "fitzpatrick": "",
                    "monk_skin_tone": "",
                    "body_part": "",
                    "descriptors": "",
                    "burn_degrees": "",
                }
            )

    return candidates, excluded


def stratified_group_split(records: list[dict], seed: int = SEED) -> dict[int, str]:
    """
    Splits split_group_ids into train / val / test (~75 / 12.5 / 12.5)
    stratified by the rarest label present in each group.
    """
    rng = np.random.default_rng(seed)
    label_counts = Counter(r["label"] for r in records)

    groups: dict[int, list[dict]] = defaultdict(list)
    for r in records:
        groups[r["split_group_id"]].append(r)

    # Assign each group a stratification label (the rarest class in that group)
    cls_to_groups: dict[str, list[int]] = defaultdict(list)
    for gid, items in groups.items():
        rarest_lbl = min((it["label"] for it in items), key=lambda lbl: label_counts[lbl])
        cls_to_groups[rarest_lbl].append(gid)

    gid_to_split: dict[int, str] = {}
    for cls, gids in sorted(cls_to_groups.items()):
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
    print(f"Collected {len(candidates)} candidate Mode 2 records.")

    # Inspect images & compute MD5 + 64-bit DCT pHash in parallel
    print("Hashing & validating Mode 2 images...")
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

    # Visual deduplication (MD5 + DCT pHash <= 3)
    dedup_cids = cluster_near_duplicates(valid_records, max_hamming=3)
    for rec, cid in zip(valid_records, dedup_cids):
        rec["dedup_cluster_id"] = cid

    # Group by visual cluster and deduplicate
    clusters: dict[int, list[dict]] = defaultdict(list)
    for rec in valid_records:
        clusters[rec["dedup_cluster_id"]].append(rec)

    dedup_records: list[dict] = []
    exact_or_near_dups_removed = 0
    cross_label_conflicts_dropped = 0

    # Source preference when keeping representative from duplicate cluster
    source_rank = {"dermacon_in": 0, "additional_burn": 1, "mpox_v2_orig": 2, "wounds_dataset": 3, "msc_eczema": 4}

    for cid, items in clusters.items():
        labels_in_cluster = {it["label"] for it in items}
        if len(labels_in_cluster) > 1:
            # Drop ambiguous exact/near duplicates with conflicting class labels
            cross_label_conflicts_dropped += len(items)
            continue
        items_sorted = sorted(items, key=lambda it: (source_rank.get(it["source"], 99), -it["width"] * it["height"]))
        dedup_records.append(items_sorted[0])
        exact_or_near_dups_removed += len(items) - 1

    print(
        f"After deduplication: {len(dedup_records)} records "
        f"(removed {exact_or_near_dups_removed} duplicates, "
        f"dropped {cross_label_conflicts_dropped} cross-label conflicts)"
    )

    # Build leakage-free split groups (visual cluster + Subject_ID)
    split_gids = build_split_groups(
        [r["dedup_cluster_id"] for r in dedup_records],
        [r["subject_id"] for r in dedup_records],
    )
    for rec, gid in zip(dedup_records, split_gids):
        rec["split_group_id"] = gid

    gid_to_split = stratified_group_split(dedup_records, seed=SEED)
    label_to_id = {lbl: idx for idx, lbl in enumerate(MODE2_CLASSES)}

    for rec in dedup_records:
        rec["split"] = gid_to_split[rec["split_group_id"]]
        rec["label_id"] = label_to_id[rec["label"]]

    # Write manifest CSV
    manifest_path = PROCESSED_ROOT / "mode2_manifest.csv"
    fieldnames = [
        "image_path",
        "split",
        "label",
        "label_id",
        "source",
        "raw_label",
        "subject_id",
        "fitzpatrick",
        "monk_skin_tone",
        "body_part",
        "descriptors",
        "burn_degrees",
        "width",
        "height",
        "md5",
        "dedup_cluster_id",
        "split_group_id",
    ]
    with open(manifest_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for rec in dedup_records:
            writer.writerow({k: rec.get(k, "") for k in fieldnames})

    # Write label map
    label_map_path = PROCESSED_ROOT / "mode2_label_map.json"
    with open(label_map_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "num_classes": len(MODE2_CLASSES),
                "id_to_label": {str(i): lbl for i, lbl in enumerate(MODE2_CLASSES)},
                "label_to_id": label_to_id,
            },
            f,
            indent=2,
        )

    # Compute & save detailed stats
    split_counts = Counter(r["split"] for r in dedup_records)
    class_split_counts: dict[str, dict[str, int]] = {}
    for lbl in MODE2_CLASSES:
        sub = [r for r in dedup_records if r["label"] == lbl]
        c = Counter(r["split"] for r in sub)
        class_split_counts[lbl] = {
            "total": len(sub),
            "train": c.get("train", 0),
            "val": c.get("val", 0),
            "test": c.get("test", 0),
        }

    stats = {
        "total_candidates": len(candidates),
        "dropped_invalid_or_tiny": dropped_invalid,
        "duplicates_removed": exact_or_near_dups_removed,
        "cross_label_conflicts_dropped": cross_label_conflicts_dropped,
        "final_total": len(dedup_records),
        "split_totals": dict(split_counts),
        "source_totals": dict(Counter(r["source"] for r in dedup_records)),
        "class_split_counts": class_split_counts,
        "excluded_raw_counts_top30": dict(excluded.most_common(30)),
    }
    stats_path = PROCESSED_ROOT / "mode2_stats.json"
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)

    print(f"\nSaved Mode 2 manifest to {manifest_path}")
    print(f"Saved Mode 2 stats to {stats_path}")
    print("Split totals:", stats["split_totals"])
    for lbl, cs in class_split_counts.items():
        print(f"  {lbl:26s} -> total={cs['total']:4d} (train={cs['train']:4d}, val={cs['val']:3d}, test={cs['test']:3d})")


if __name__ == "__main__":
    main()
