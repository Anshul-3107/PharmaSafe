"""
Step 4: Sanitize and structure CELESTIA_SKINCARE_DATASET_FINAL.csv into a clinically safe
PharmaSafe skincare ingredient & AM/PM conflict-checked reference table.

Fixes upstream concentration-swap artifacts (e.g. Salicylic Acid 10%, Retinol 5%,
Alpha Arbutin 10%) by clamping to safe OTC cosmetic/dermatological ranges,
adds AM/PM scheduling, mandatory SPF 50 rules, and active-conflict warnings.

Outputs to D:/PharmaSafe/data/processed/:
  - skincare_rules_clean.csv
  - skincare_rules_clean.json
  - skincare_rules_audit.json
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(r"D:\PharmaSafe")
RAW_CSV = PROJECT_ROOT / "datasets" / "derma_skincare_dataset" / "CELESTIA_SKINCARE_DATASET_FINAL.csv"
PROCESSED_ROOT = PROJECT_ROOT / "data" / "processed"

# Safe OTC concentration bounds (min%, max%, default_sensitive%, default_normal%)
SAFE_OTC_RANGES: dict[str, tuple[float, float, float, float]] = {
    "Aloe Vera": (0.5, 5.0, 1.0, 2.0),
    "Alpha Arbutin": (0.5, 2.0, 1.0, 2.0),
    "Azelaic Acid": (5.0, 10.0, 5.0, 10.0),
    "Benzoyl Peroxide": (2.5, 5.0, 2.5, 2.5),
    "Caffeine": (1.0, 5.0, 2.0, 3.0),
    "Centella Asiatica": (0.5, 5.0, 1.0, 2.0),
    "Chamomile Extract": (0.5, 5.0, 1.0, 2.0),
    "Clay": (1.0, 10.0, 2.0, 5.0),
    "Coenzyme Q10": (0.1, 2.0, 0.5, 1.0),
    "Glycolic Acid": (2.0, 8.0, 3.0, 5.0),
    "Green Tea Extract": (0.5, 5.0, 1.0, 3.0),
    "Hyaluronic Acid": (0.5, 2.0, 1.0, 1.5),
    "Kojic Acid": (0.5, 2.0, 1.0, 1.0),
    "Lactic Acid": (2.0, 10.0, 3.0, 5.0),
    "Licorice Extract": (0.5, 2.0, 1.0, 2.0),
    "Niacinamide": (2.0, 5.0, 2.0, 5.0),
    "Peptides": (0.5, 5.0, 1.0, 2.0),
    "Retinol": (0.1, 0.5, 0.1, 0.3),
    "Salicylic Acid": (0.5, 2.0, 1.0, 2.0),
    "Tranexamic Acid": (2.0, 5.0, 2.0, 3.0),
    "Vitamin C": (5.0, 15.0, 5.0, 10.0),
    "Willow Bark Extract": (0.5, 5.0, 1.0, 2.0),
    "Zinc PCA": (0.5, 2.0, 1.0, 1.5),
}

CONCERN_TO_MODE3_TRAIT = {
    "Acne": "acne_blemishes",
    "Whiteheads / Blackheads": "acne_blemishes",
    "Dark Spots": "dark_spots_pigmentation",
    "Hyperpigmentation": "dark_spots_pigmentation",
    "Dullness": "dark_spots_pigmentation",
    "Sun Tan": "dark_spots_pigmentation",
    "Redness": "redness_irritation",
    "Open Pores": "enlarged_pores",
    "Dark Circles": "dark_circles",
    "Wrinkles": "wrinkles_aging",
}

AM_ACTIVES = {"Vitamin C", "Niacinamide", "Hyaluronic Acid", "Caffeine", "Green Tea Extract", "Centella Asiatica", "Aloe Vera", "Chamomile Extract", "Peptides", "Coenzyme Q10", "Licorice Extract", "Alpha Arbutin"}
PM_ACTIVES = {"Retinol", "Salicylic Acid", "Glycolic Acid", "Lactic Acid", "Azelaic Acid", "Benzoyl Peroxide", "Kojic Acid", "Tranexamic Acid", "Willow Bark Extract", "Clay", "Zinc PCA"}

CONFLICT_PAIRS = [
    ({"Retinol"}, {"Glycolic Acid", "Lactic Acid", "Salicylic Acid"}, "Do not layer Retinol with AHA/BHA exfoliants in the same night; alternate nights to prevent barrier irritation."),
    ({"Retinol"}, {"Benzoyl Peroxide"}, "Do not apply Benzoyl Peroxide and Retinol together; Benzoyl Peroxide can oxidize Retinol and cause severe dryness."),
    ({"Vitamin C"}, {"Benzoyl Peroxide"}, "Avoid layering Vitamin C with Benzoyl Peroxide in the same step; use Vitamin C in AM and Benzoyl Peroxide in PM."),
    ({"Vitamin C"}, {"Glycolic Acid", "Lactic Acid", "Salicylic Acid"}, "Avoid stacking strong acids directly with high-strength Vitamin C on sensitive skin; split between AM and PM."),
    ({"Glycolic Acid", "Lactic Acid"}, {"Salicylic Acid"}, "Do not combine multiple exfoliating acids (AHA + BHA) in the same routine; pick one gentle exfoliant 2-3x/week."),
]

SPF_REQUIRED_CONCERNS = {"Dark Spots", "Hyperpigmentation", "Dullness", "Sun Tan", "Acne", "Whiteheads / Blackheads", "Wrinkles"}


def parse_pct(val: str) -> float:
    return float(val.replace("%", "").strip())


def format_pct(val: float) -> str:
    return f"{int(val)}%" if float(val).is_integer() else f"{val:g}%"


def sanitize_ingredient_conc(ing: str, raw_conc: str, sensitive: bool) -> tuple[str, bool]:
    pct = parse_pct(raw_conc)
    lo, hi, def_sens, def_norm = SAFE_OTC_RANGES[ing]
    # Sensitive skin cap: don't exceed sensitive default for strong actives
    strong_actives = {"Retinol", "Salicylic Acid", "Glycolic Acid", "Lactic Acid", "Benzoyl Peroxide", "Vitamin C", "Kojic Acid", "Azelaic Acid"}
    effective_hi = min(hi, def_sens) if (sensitive and ing in strong_actives) else hi
    if pct < lo or pct > effective_hi:
        fixed = def_sens if sensitive else min(max(pct, lo), effective_hi)
        if pct > hi:
            fixed = def_sens if sensitive else def_norm
        return format_pct(fixed), True
    return format_pct(pct), False


def detect_conflicts_and_schedule(ings: list[str], concern: str, sensitive: bool) -> tuple[list[str], list[str], list[str], bool]:
    ing_set = set(ings)
    warnings: list[str] = []
    for set_a, set_b, msg in CONFLICT_PAIRS:
        if (ing_set & set_a) and (ing_set & set_b):
            warnings.append(msg)

    am_list: list[str] = []
    pm_list: list[str] = []
    for ing in ings:
        if ing in PM_ACTIVES and ing not in AM_ACTIVES:
            pm_list.append(ing)
        elif ing in AM_ACTIVES and ing not in PM_ACTIVES:
            am_list.append(ing)
        else:
            am_list.append(ing)

    # Ensure PM isn't overloaded with clashing actives
    if "Retinol" in pm_list and any(x in pm_list for x in ("Glycolic Acid", "Lactic Acid", "Salicylic Acid", "Benzoyl Peroxide")):
        warnings.append("Schedule on alternate evenings (do not apply on the same night).")
    if sensitive:
        warnings.append("Sensitive skin: patch-test first and introduce one new active every 5-7 days.")

    require_spf = concern in SPF_REQUIRED_CONCERNS or bool(ing_set & {"Vitamin C", "Alpha Arbutin", "Kojic Acid", "Retinol", "Glycolic Acid", "Lactic Acid", "Salicylic Acid"})
    return am_list, pm_list, warnings, require_spf


def main() -> None:
    PROCESSED_ROOT.mkdir(parents=True, exist_ok=True)
    with open(RAW_CSV, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    cleaned_records: list[dict] = []
    fixed_counts: Counter = Counter()
    total_fixes = 0

    for idx, r in enumerate(rows):
        ings = [x.strip() for x in r["Ingredients"].split("+")]
        raw_concs = [x.strip() for x in r["Concentrations"].split("+")]
        sensitive = r["Sensitivity"].strip().lower() == "yes"
        concern = r["Concern"].strip()

        sanitized_concs = []
        row_fixed = False
        for ing, rc in zip(ings, raw_concs):
            fc, was_fixed = sanitize_ingredient_conc(ing, rc, sensitive)
            sanitized_concs.append(fc)
            if was_fixed:
                fixed_counts[ing] += 1
                row_fixed = True
        if row_fixed:
            total_fixes += 1

        am_list, pm_list, warnings, require_spf = detect_conflicts_and_schedule(ings, concern, sensitive)
        paired = [f"{i} ({c})" for i, c in zip(ings, sanitized_concs)]

        cleaned_records.append(
            {
                "rule_id": idx + 1,
                "age_group": r["Age_Group"].strip(),
                "skin_type": r["Skin_Type"].strip(),
                "skin_subtype": r["Skin_Subtype"].strip(),
                "sensitive": sensitive,
                "concern": concern,
                "mode3_trait": CONCERN_TO_MODE3_TRAIT.get(concern, "other"),
                "internal_type": r["Internal_Type"].strip(),
                "ingredients": ings,
                "concentrations": sanitized_concs,
                "ingredients_formatted": " + ".join(paired),
                "am_actives": am_list,
                "pm_actives": pm_list,
                "require_broad_spectrum_spf50": require_spf,
                "safety_warnings": warnings,
                "effects": r["Effects"].strip(),
            }
        )

    # Save JSON
    out_json = PROCESSED_ROOT / "skincare_rules_clean.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(cleaned_records, f, indent=2)

    # Save flat CSV
    out_csv = PROCESSED_ROOT / "skincare_rules_clean.csv"
    csv_fields = [
        "rule_id",
        "age_group",
        "skin_type",
        "skin_subtype",
        "sensitive",
        "concern",
        "mode3_trait",
        "internal_type",
        "ingredients_formatted",
        "am_actives",
        "pm_actives",
        "require_broad_spectrum_spf50",
        "safety_warnings",
        "effects",
    ]
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=csv_fields)
        writer.writeheader()
        for rec in cleaned_records:
            row_out = dict(rec)
            row_out["am_actives"] = "; ".join(rec["am_actives"])
            row_out["pm_actives"] = "; ".join(rec["pm_actives"])
            row_out["safety_warnings"] = " | ".join(rec["safety_warnings"])
            writer.writerow({k: row_out[k] for k in csv_fields})

    audit = {
        "total_rules": len(cleaned_records),
        "rows_with_clamped_concentrations": total_fixes,
        "clamped_by_ingredient": dict(fixed_counts.most_common()),
        "rows_with_conflict_warnings": sum(1 for rec in cleaned_records if rec["safety_warnings"]),
        "rows_requiring_spf50": sum(1 for rec in cleaned_records if rec["require_broad_spectrum_spf50"]),
    }
    audit_json = PROCESSED_ROOT / "skincare_rules_audit.json"
    with open(audit_json, "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)

    print("Skincare rules cleaning complete:")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
