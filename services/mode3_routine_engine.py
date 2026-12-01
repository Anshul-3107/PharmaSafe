"""
Skincare routine builder & active-ingredient conflict resolution engine for
PharmaSafe Mode 3 (Skincare & Face Analysis).

Combines:
  - Mode 3 EfficientNetV2-S predicted facial traits
  - Optional user quiz profile (age_group, skin_type, sensitive, primary_concern, pregnant_or_nursing)
  - 1,120 sanitized rules in D:/PharmaSafe/data/processed/skincare_rules_clean.json
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(r"D:\PharmaSafe")
DEFAULT_RULES_PATH = PROJECT_ROOT / "data" / "processed" / "skincare_rules_clean.json"

TRAIT_DISPLAY_NAMES = {
    "acne_blemishes": "Acne & Blemishes",
    "dark_spots_pigmentation": "Dark Spots & Uneven Tone",
    "redness_irritation": "Redness & Sensitivity",
    "oily_shine": "Excess Oil / Shine",
    "dry_flaky": "Dryness & Dehydration",
    "enlarged_pores": "Enlarged Pores",
    "dark_circles": "Under-Eye Dark Circles",
    "wrinkles_aging": "Fine Lines & Aging",
    "normal_clear": "Balanced / Clear Skin",
}

TRAIT_PRIORITY_ORDER = [
    "redness_irritation",
    "acne_blemishes",
    "dark_spots_pigmentation",
    "enlarged_pores",
    "wrinkles_aging",
    "dark_circles",
]

# Actives to exclude or flag during pregnancy / nursing
PREGNANCY_AVOID_ACTIVES = {"Retinol", "Salicylic Acid", "Alpha Arbutin", "Kojic Acid", "Tranexamic Acid"}
PREGNANCY_SAFE_FALLBACKS = {
    "acne_blemishes": [("Azelaic Acid", "10%"), ("Niacinamide", "4%")],
    "dark_spots_pigmentation": [("Azelaic Acid", "10%"), ("Vitamin C", "10%")],
    "wrinkles_aging": [("Peptides", "2%"), ("Hyaluronic Acid", "1.5%")],
    "enlarged_pores": [("Niacinamide", "4%"), ("Zinc PCA", "1%")],
}

CONFLICT_RULES = [
    (
        {"Retinol"},
        {"Glycolic Acid", "Lactic Acid", "Salicylic Acid"},
        "Retinol and AHA/BHA exfoliants (Glycolic/Lactic/Salicylic Acid) are separated onto alternating evenings (Night A vs Night B) to prevent barrier irritation.",
    ),
    (
        {"Retinol"},
        {"Benzoyl Peroxide"},
        "Retinol and Benzoyl Peroxide are separated onto alternating evenings because Benzoyl Peroxide can oxidize Retinol and cause excessive dryness.",
    ),
    (
        {"Vitamin C"},
        {"Benzoyl Peroxide"},
        "Vitamin C is scheduled in AM and Benzoyl Peroxide in PM so they do not neutralize each other.",
    ),
    (
        {"Vitamin C"},
        {"Glycolic Acid", "Lactic Acid", "Salicylic Acid"},
        "Vitamin C is scheduled in AM and exfoliating acids in PM to minimize stinging and pH irritation.",
    ),
    (
        {"Glycolic Acid", "Lactic Acid"},
        {"Salicylic Acid"},
        "Multiple exfoliating acids (AHA + BHA) are never layered together on the same night; use only one exfoliant 2–3 nights/week.",
    ),
]

AM_PREFERRED = {
    "Vitamin C",
    "Niacinamide",
    "Hyaluronic Acid",
    "Caffeine",
    "Green Tea Extract",
    "Centella Asiatica",
    "Aloe Vera",
    "Chamomile Extract",
    "Peptides",
    "Coenzyme Q10",
    "Licorice Extract",
    "Alpha Arbutin",
}

PM_ONLY_ACTIVES = {
    "Retinol",
    "Salicylic Acid",
    "Glycolic Acid",
    "Lactic Acid",
    "Benzoyl Peroxide",
    "Kojic Acid",
    "Tranexamic Acid",
    "Willow Bark Extract",
    "Clay",
}

STRONG_EXFOLIANT_OR_RETINOID = {
    "Retinol",
    "Glycolic Acid",
    "Lactic Acid",
    "Salicylic Acid",
    "Benzoyl Peroxide",
}


class SkincareRoutineEngine:
    def __init__(self, rules_path: Path = DEFAULT_RULES_PATH) -> None:
        with open(rules_path, encoding="utf-8") as f:
            self.rules: list[dict[str, Any]] = json.load(f)

    def _infer_skin_profile(
        self,
        detected_traits: list[str],
        trait_probs: dict[str, float],
        quiz: dict[str, Any] | None,
    ) -> dict[str, Any]:
        quiz = quiz or {}

        # Infer skin_type if not supplied by quiz
        skin_type = quiz.get("skin_type")
        if not skin_type:
            has_oily = "oily_shine" in detected_traits or trait_probs.get("oily_shine", 0.0) >= 0.65
            has_dry = "dry_flaky" in detected_traits or trait_probs.get("dry_flaky", 0.0) >= 0.40
            if has_oily and has_dry:
                skin_type = "Combination"
            elif has_oily:
                skin_type = "Oily"
            elif has_dry:
                skin_type = "Dry"
            else:
                skin_type = "Normal"

        # Infer sensitivity if quiz didn't specify or if facial redness is detected
        if "sensitive" in quiz and quiz["sensitive"] is not None:
            sensitive = bool(quiz["sensitive"]) or ("redness_irritation" in detected_traits)
        else:
            sensitive = "redness_irritation" in detected_traits

        age_group = quiz.get("age_group") or ("25-36" if "wrinkles_aging" not in detected_traits else "37-45")
        pregnant_or_nursing = bool(quiz.get("pregnant_or_nursing", False))
        primary_concern = quiz.get("concern")

        return {
            "age_group": str(age_group),
            "skin_type": str(skin_type),
            "sensitive": sensitive,
            "pregnant_or_nursing": pregnant_or_nursing,
            "quiz_concern": primary_concern,
        }

    def _select_best_rule_for_trait(
        self,
        trait: str,
        profile: dict[str, Any],
    ) -> dict[str, Any] | None:
        candidates = [r for r in self.rules if r.get("mode3_trait") == trait]
        if not candidates:
            return None

        def score_rule(r: dict[str, Any]) -> tuple[int, int, int, int]:
            s_sens = 2 if r["sensitive"] == profile["sensitive"] else 0
            s_skin = 2 if r["skin_type"].lower() == profile["skin_type"].lower() else 0
            s_age = 1 if r["age_group"] == profile["age_group"] else 0
            s_concern = (
                2
                if profile.get("quiz_concern")
                and r["concern"].lower() == str(profile["quiz_concern"]).lower()
                else 0
            )
            # Prefer fewer harsh warnings when sensitivity is true
            s_clean = -len(r.get("safety_warnings", []))
            return (s_sens + s_skin + s_concern + s_age, s_sens, s_skin, s_clean)

        return max(candidates, key=score_rule)

    def build_routine(
        self,
        trait_results: list[dict[str, Any]],
        quiz: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        detected = [t["trait"] for t in trait_results if t["detected"]]
        probs = {t["trait"]: float(t["probability"]) for t in trait_results}
        profile = self._infer_skin_profile(detected, probs, quiz)

        # Pick up to top 2 actionable concerns (excluding pure skin-type traits oily/dry/normal)
        actionable = [t for t in TRAIT_PRIORITY_ORDER if t in detected]
        if not actionable and profile.get("quiz_concern"):
            # Map quiz concern via rules if model saw normal/clear
            matched = [r["mode3_trait"] for r in self.rules if r["concern"].lower() == str(profile["quiz_concern"]).lower()]
            if matched:
                actionable = [matched[0]]

        # If skin is purely normal/clear and no concern requested, provide balanced barrier maintenance
        if not actionable:
            return self._build_maintenance_routine(profile, detected)

        # Sort actionable traits by predicted probability descending, keeping redness priority when strong
        actionable.sort(key=lambda t: probs.get(t, 0.0), reverse=True)
        chosen_traits = actionable[:2]

        matched_rules: list[dict[str, Any]] = []
        active_conc_map: dict[str, str] = {}
        raw_effects: list[str] = []
        require_spf = False

        for trait in chosen_traits:
            rule = self._select_best_rule_for_trait(trait, profile)
            if rule is None:
                continue
            matched_rules.append(
                {
                    "rule_id": rule["rule_id"],
                    "trait": trait,
                    "concern": rule["concern"],
                    "ingredients_formatted": rule["ingredients_formatted"],
                    "effects": rule["effects"],
                }
            )
            require_spf = require_spf or bool(rule.get("require_broad_spectrum_spf50", False))
            raw_effects.append(rule["effects"])
            for ing, conc in zip(rule["ingredients"], rule["concentrations"]):
                if ing not in active_conc_map:
                    active_conc_map[ing] = conc

        # Pregnancy / nursing safety filtering
        pregnancy_notes: list[str] = []
        if profile["pregnant_or_nursing"]:
            removed = [ing for ing in list(active_conc_map.keys()) if ing in PREGNANCY_AVOID_ACTIVES]
            for ing in removed:
                active_conc_map.pop(ing, None)
            if removed:
                pregnancy_notes.append(
                    f"Pregnancy/nursing filter removed {', '.join(removed)} and substituted pregnancy-safe alternatives."
                )
            for trait in chosen_traits:
                for fb_ing, fb_conc in PREGNANCY_SAFE_FALLBACKS.get(trait, []):
                    if fb_ing not in active_conc_map:
                        active_conc_map[fb_ing] = fb_conc

        # Sensitive / barrier-first cap: avoid harsh retinoid+acid combos when redness_irritation is active
        sensitivity_notes: list[str] = []
        if profile["sensitive"]:
            sensitivity_notes.append(
                "Sensitive/redness profile detected: introduce one active every 5–7 days and patch-test first."
            )
            if "redness_irritation" in detected and "Glycolic Acid" in active_conc_map:
                active_conc_map.pop("Glycolic Acid", None)
                active_conc_map.setdefault("Centella Asiatica", "2%")
                sensitivity_notes.append(
                    "Replaced Glycolic Acid with soothing Centella Asiatica (2%) because active redness was detected."
                )

        # Ensure dry skin always has hydration support
        if profile["skin_type"] in {"Dry", "Combination"} and "Hyaluronic Acid" not in active_conc_map:
            active_conc_map["Hyaluronic Acid"] = "1%"

        # Split actives into AM vs PM
        am_actives: list[dict[str, str]] = []
        pm_candidates: list[dict[str, str]] = []
        for ing, conc in active_conc_map.items():
            item = {"ingredient": ing, "concentration": conc}
            if ing in PM_ONLY_ACTIVES:
                pm_candidates.append(item)
            elif ing in AM_PREFERRED:
                am_actives.append(item)
            else:
                am_actives.append(item)

        # Detect and automatically resolve conflicts (e.g. Retinol vs AHA/BHA/BPO -> Night A / Night B)
        all_ings = set(active_conc_map.keys())
        conflict_notes: list[str] = []
        for set_a, set_b, msg in CONFLICT_RULES:
            if (all_ings & set_a) and (all_ings & set_b):
                conflict_notes.append(msg)

        pm_strong = [x for x in pm_candidates if x["ingredient"] in STRONG_EXFOLIANT_OR_RETINOID]
        pm_gentle = [x for x in pm_candidates if x["ingredient"] not in STRONG_EXFOLIANT_OR_RETINOID]

        if len(pm_strong) > 1:
            # Separate conflicting strong PM actives into Night A and Night B
            night_a = [pm_strong[0]] + pm_gentle
            night_b = [pm_strong[1]] + pm_gentle
            pm_schedule = {
                "mode": "alternating_nights",
                "night_a": night_a,
                "night_b": night_b,
                "note": "Alternate Night A and Night B (with barrier-rest recovery nights if dryness occurs). Never layer these strong actives on the same evening.",
            }
        else:
            pm_schedule = {
                "mode": "nightly" if not (profile["sensitive"] and pm_strong) else "start_3x_weekly",
                "night_a": pm_strong + pm_gentle,
                "night_b": [],
                "note": (
                    "Start 2–3 evenings/week on dry skin and increase as tolerated."
                    if (profile["sensitive"] and pm_strong)
                    else "Apply after cleansing, followed by moisturizer."
                ),
            }

        cleanser_type = (
            "Gentle hydrating non-foaming cleanser (ceramides/glycerin)"
            if profile["skin_type"] == "Dry" or profile["sensitive"]
            else "Gentle pH-balanced gel cleanser"
        )
        moisturizer_type = (
            "Rich ceramide + squalane barrier cream"
            if profile["skin_type"] == "Dry"
            else "Lightweight oil-free gel-cream (non-comedogenic)"
            if profile["skin_type"] == "Oily"
            else "Balanced ceramide lotion (non-comedogenic)"
        )

        # Always recommend daily SPF 50 in AM, mandatory when using photosensitizing/pigment actives
        spf_step = (
            "Broad-Spectrum SPF 50+ PA++++ sunscreen (mandatory every morning; reapply every 2–3 hours outdoors)"
            if require_spf or any(x in all_ings for x in STRONG_EXFOLIANT_OR_RETINOID | {"Vitamin C", "Alpha Arbutin"})
            else "Broad-Spectrum SPF 30–50+ sunscreen every morning"
        )

        return {
            "inferred_profile": profile,
            "targeted_traits": [
                {"trait": t, "display_name": TRAIT_DISPLAY_NAMES.get(t, t)} for t in chosen_traits
            ],
            "am_routine": {
                "step_1_cleanse": cleanser_type,
                "step_2_actives": am_actives[:3],
                "step_3_moisturize": moisturizer_type,
                "step_4_protect": spf_step,
            },
            "pm_routine": {
                "step_1_cleanse": cleanser_type,
                "step_2_schedule": pm_schedule,
                "step_3_moisturize": moisturizer_type,
            },
            "active_conflicts_resolved": conflict_notes,
            "safety_warnings": pregnancy_notes + sensitivity_notes,
            "matched_reference_rules": matched_rules,
            "disclaimer": "Cosmetic skincare guidance only; discontinue any active if persistent burning, peeling, or rash occurs and consult a dermatologist.",
        }

    def _build_maintenance_routine(self, profile: dict[str, Any], detected: list[str]) -> dict[str, Any]:
        cleanser = (
            "Gentle hydrating non-foaming cleanser"
            if profile["skin_type"] == "Dry" or profile["sensitive"]
            else "Gentle pH-balanced daily cleanser"
        )
        moisturizer = (
            "Ceramide barrier cream"
            if profile["skin_type"] == "Dry"
            else "Lightweight non-comedogenic gel moisturizer"
        )
        am_actives = [{"ingredient": "Niacinamide", "concentration": "4%"}]
        if profile["skin_type"] == "Dry" or "dry_flaky" in detected:
            am_actives.append({"ingredient": "Hyaluronic Acid", "concentration": "1%"})

        return {
            "inferred_profile": profile,
            "targeted_traits": [{"trait": "normal_clear", "display_name": TRAIT_DISPLAY_NAMES["normal_clear"]}],
            "am_routine": {
                "step_1_cleanse": cleanser,
                "step_2_actives": am_actives,
                "step_3_moisturize": moisturizer,
                "step_4_protect": "Broad-Spectrum SPF 30–50+ sunscreen every morning",
            },
            "pm_routine": {
                "step_1_cleanse": cleanser,
                "step_2_schedule": {
                    "mode": "nightly",
                    "night_a": [{"ingredient": "Hyaluronic Acid", "concentration": "1%"}],
                    "night_b": [],
                    "note": "Barrier maintenance only—no harsh exfoliants needed.",
                },
                "step_3_moisturize": moisturizer,
            },
            "active_conflicts_resolved": [],
            "safety_warnings": (
                ["Sensitive profile: patch-test new products before full-face use."] if profile["sensitive"] else []
            ),
            "matched_reference_rules": [],
            "disclaimer": "Cosmetic skincare guidance only; discontinue any product if persistent irritation occurs.",
        }
