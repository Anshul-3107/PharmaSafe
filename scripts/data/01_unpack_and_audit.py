"""
Step 1: Unpack zipped raw datasets (DermaCon-IN DATASET_0.zip & DATASET_1.zip)
and verify image readability across all 9 raw datasets in D:/PharmaSafe/datasets.
Does not modify or delete original raw files.
"""

from __future__ import annotations

import csv
import json
import zipfile
from pathlib import Path

from PIL import Image
from tqdm import tqdm

PROJECT_ROOT = Path(r"D:\PharmaSafe")
DATASETS_ROOT = PROJECT_ROOT / "datasets"
PROCESSED_ROOT = PROJECT_ROOT / "data" / "processed"

DERMACON_DIR = DATASETS_ROOT / "broad_skin_disease_dataset"
DERMACON_ZIPS = [
    DERMACON_DIR / "DATASET" / "DATASET_0.zip",
    DERMACON_DIR / "DATASET" / "DATASET_1.zip",
]
DERMACON_UNPACK_DIR = DERMACON_DIR / "DATASET" / "images"
DERMACON_META_CSV = DERMACON_DIR / "METADATA" / "Skin_Metadata-1.csv"


def unpack_dermacon() -> dict:
    DERMACON_UNPACK_DIR.mkdir(parents=True, exist_ok=True)
    extracted = 0
    skipped = 0

    for zip_path in DERMACON_ZIPS:
        if not zip_path.exists():
            raise FileNotFoundError(f"Missing zip: {zip_path}")
        with zipfile.ZipFile(zip_path, "r") as zf:
            members = [m for m in zf.infolist() if not m.is_dir()]
            for member in tqdm(members, desc=f"Unpacking {zip_path.name}"):
                fname = Path(member.filename).name
                if not fname:
                    continue
                out_path = DERMACON_UNPACK_DIR / fname
                if out_path.exists() and out_path.stat().st_size == member.file_size:
                    skipped += 1
                    continue
                with zf.open(member) as src, open(out_path, "wb") as dst:
                    dst.write(src.read())
                extracted += 1

    # Verify against Skin_Metadata-1.csv
    with open(DERMACON_META_CSV, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    missing = [r["Image_name"] for r in rows if not (DERMACON_UNPACK_DIR / r["Image_name"]).exists()]
    return {
        "extracted_new": extracted,
        "already_present": skipped,
        "metadata_rows": len(rows),
        "missing_from_disk": len(missing),
        "missing_examples": missing[:10],
    }


def verify_images_in_dir(root: Path, extensions: tuple[str, ...] = (".jpg", ".jpeg", ".png", ".webp")) -> dict:
    total = 0
    corrupt = []
    tiny = []
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in extensions:
            continue
        total += 1
        try:
            with Image.open(p) as im:
                w, h = im.size
                im.verify()
            if min(w, h) < 64:
                tiny.append((str(p), w, h))
        except Exception as exc:
            corrupt.append((str(p), str(exc)))
    return {
        "total_images": total,
        "corrupt_count": len(corrupt),
        "tiny_under_64px": len(tiny),
        "corrupt_examples": corrupt[:5],
        "tiny_examples": tiny[:5],
    }


def main() -> None:
    PROCESSED_ROOT.mkdir(parents=True, exist_ok=True)
    report: dict = {}

    print("1) Unpacking DermaCon-IN archives...")
    report["dermacon_unpack"] = unpack_dermacon()

    dirs_to_check = {
        "dermacon_images": DERMACON_UNPACK_DIR,
        "wounds_dataset": DATASETS_ROOT / "wounds_dataset" / "Wound_dataset",
        "mpox_original_fold1": DATASETS_ROOT / "Mpox_kaggle_dataset" / "Original Images" / "Original Images" / "FOLDS" / "fold1",
        "additional_burn_dataset": DATASETS_ROOT / "additional_burn_dataset",
        "oily_dry_normal": DATASETS_ROOT / "oily_dry_normal_dataset" / "Oily-Dry-Skin-Types",
        "skin_problem_coco": DATASETS_ROOT / "Skin-Problem-Detection-Multiple-Clean.v1i.coco",
        "skin_issues_v2": DATASETS_ROOT / "skin_issues_dataset.py" / "Skin v2",
        "multi_class_skin": DATASETS_ROOT / "multi_class_skin_condition_dataset.py" / "SKIN_PROJECT_CLEANED2 copy",
    }

    print("2) Verifying image integrity across all datasets...")
    report["image_checks"] = {}
    for name, path in dirs_to_check.items():
        print(f"   Checking {name}...")
        report["image_checks"][name] = verify_images_in_dir(path)

    out_json = PROCESSED_ROOT / "01_unpack_audit_report.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"\nDone. Report saved to {out_json}")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
