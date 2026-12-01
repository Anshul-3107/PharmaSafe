"""
Production inference, symptom chip catalog, emergency red-flag screening,
OTC safety guidance, and Mode 1 <-> Mode 2 / Mode 3 routing engine for PharmaSafe Mode 1.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import joblib
import numpy as np

PROJECT_ROOT = Path(r"D:\PharmaSafe")
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.mode1.dataset import build_single_feature_frame  # noqa: E402

from .mode2_safety_rules import (
    EMERGENCY_RED_FLAGS as MODE2_RED_FLAGS,
    MEDICAL_DISCLAIMER,
    MODE2_CLINICAL_GUIDANCE,
    build_triage_recommendation,
)

DEFAULT_MODE1_MODEL = PROJECT_ROOT / "artifacts" / "mode1_symptom_triage" / "best_mode1_triage.joblib"
DEFAULT_REGISTRY = PROJECT_ROOT / "artifacts" / "production_models.json"

SYMPTOM_CHIP_CATALOG = [
    {"id": "itchy", "label": "Itchy"},
    {"id": "intense_night_itch", "label": "Intense Night Itching"},
    {"id": "redness", "label": "Redness / Inflammation"},
    {"id": "ring_border", "label": "Ring-Shaped / Raised Edge"},
    {"id": "scaly_flaky", "label": "Scaly / Flaky"},
    {"id": "thick_scaly_plaque", "label": "Thick Scaly Plaque"},
    {"id": "dry_cracked", "label": "Dry / Cracked Skin"},
    {"id": "blisters_fluid", "label": "Fluid-Filled Blisters"},
    {"id": "painful_tingling", "label": "Burning / Nerve Tingling"},
    {"id": "one_sided_rash", "label": "One-Sided Band Rash"},
    {"id": "pus_bumps", "label": "Pus Bumps / Boils"},
    {"id": "crusting_oozing", "label": "Yellow Crust / Oozing"},
    {"id": "spreading_redness", "label": "Spreading Warm Redness"},
    {"id": "hives_welts", "label": "Raised Hives / Welts"},
    {"id": "white_patches", "label": "Pale / White Patches"},
    {"id": "clogged_pores", "label": "Blackheads / Clogged Pores"},
    {"id": "painful_burn", "label": "Heat / Sun / Chemical Burn"},
    {"id": "raw_broken_skin", "label": "Scrape / Raw Skin"},
    {"id": "open_wound", "label": "Open Cut / Laceration"},
    {"id": "bleeding", "label": "Bleeding"},
    {"id": "swelling", "label": "Swelling"},
    {"id": "fever", "label": "Fever"},
    {"id": "cough_cold_eyes", "label": "Cough / Cold / Red Eyes"},
    {"id": "sore_throat", "label": "Sore Throat"},
    {"id": "mouth_sores", "label": "Mouth Sores"},
    {"id": "swollen_lymph_nodes", "label": "Swollen Glands"},
    {"id": "stomach_nausea", "label": "Nausea / Stomach Upset"},
    {"id": "headache_pain", "label": "Headache"},
    {"id": "joint_muscle_pain", "label": "Joint / Muscle Pain"},
    {"id": "skincare_routine", "label": "Skincare Routine / Glow"},
]

MODE1_RED_FLAGS = set(MODE2_RED_FLAGS) | {
    "chest_pain_or_pressure",
    "severe_headache_stiff_neck",
    "confusion_or_fainting",
    "persistent_vomiting_or_blood",
}

PRIMARY_CARE_GUIDANCE: dict[str, dict[str, Any]] = {
    "cosmetic_skincare_concern": {
        "display_name": "Cosmetic Skincare & Routine Concern",
        "category": "skincare",
        "urgency": "self_care",
        "recommended_next_mode": "mode3_skincare_scan",
        "contagious": False,
        "contagious_note": "Not contagious.",
        "first_aid_and_care": [
            "Switch to Mode 3 (Skincare & Face Analysis) with a clear front-facing photo in natural daylight for an AM/PM active-ingredient routine.",
            "Keep a consistent gentle cleanser, moisturizer, and broad-spectrum SPF 50+ baseline.",
        ],
        "otc_guidance": [
            "Introduce only one new active (e.g., Niacinamide 2–5%, Salicylic Acid 1–2%, Vitamin C 5–10%, or Retinol 0.1–0.3% PM) at a time.",
        ],
        "do_not_do": [
            "Do not layer Retinol with AHA/BHA exfoliants or Benzoyl Peroxide on the same night.",
        ],
        "red_flags": [
            "Sudden painful rash, swelling, or burning irritation—stop actives and review with a dermatologist.",
        ],
    },
    "allergic_anaphylaxis_alert": {
        "display_name": "Possible Severe Allergic Reaction (Anaphylaxis Alert)",
        "category": "emergency_allergic",
        "urgency": "emergency_immediate",
        "recommended_next_mode": "emergency_911",
        "contagious": False,
        "contagious_note": "Not contagious, but potentially life-threatening.",
        "first_aid_and_care": [
            "CALL EMERGENCY SERVICES IMMEDIATELY if experiencing trouble breathing, lip/tongue/throat swelling, hoarse voice, or dizziness.",
            "If prescribed an epinephrine auto-injector (EpiPen), use it immediately per emergency instructions and lie flat with legs elevated (unless breathing is difficult).",
        ],
        "otc_guidance": [],
        "do_not_do": [
            "DO NOT wait to see if antihistamines work when airway swelling or breathing symptoms are present.",
        ],
        "red_flags": [
            "Shortness of breath, wheezing, throat tightness, swollen lips/tongue, dizziness, or collapse.",
        ],
    },
    "respiratory_viral_flu": {
        "display_name": "Upper Respiratory / Flu-Like Viral Symptoms",
        "category": "primary_care_respiratory",
        "urgency": "self_care",
        "recommended_next_mode": "self_care_otc",
        "contagious": True,
        "contagious_note": "Respiratory droplets are contagious—wear a mask around high-risk contacts and wash hands.",
        "first_aid_and_care": [
            "Rest, drink warm fluids/water regularly, and use saline nasal spray or steam inhalation for congestion.",
            "Monitor temperature and breathing comfort.",
        ],
        "otc_guidance": [
            "Fever/body aches: Acetaminophen or Ibuprofen (verify safe dosing, kidney/stomach history, and never combine duplicate acetaminophen cold products).",
            "Congestion/cough: saline nasal spray, honey (for adults/children > 1 year), or single-ingredient OTC cough/antihistamine options reviewed with a pharmacist.",
        ],
        "do_not_do": [
            "Do not take multiple multi-symptom cold/flu meds together (risk of accidental acetaminophen overdose).",
            "Never give aspirin to children or teenagers with viral fever.",
        ],
        "red_flags": [
            "Shortness of breath, chest pain, oxygen saturation < 94%, confusion, persistent high fever > 3 days, or inability to keep fluids down.",
        ],
    },
    "gi_stomach_upset": {
        "display_name": "Gastrointestinal Upset / Reflux / Acute Gastroenteritis",
        "category": "primary_care_gi",
        "urgency": "self_care",
        "recommended_next_mode": "self_care_otc",
        "contagious": True,
        "contagious_note": "Viral gastroenteritis spreads via hands/surfaces—wash hands thoroughly with soap and water.",
        "first_aid_and_care": [
            "Prioritize small frequent sips of Oral Rehydration Solution (ORS) or electrolyte fluids.",
            "Eat bland foods (bananas, rice, toast, crackers) as nausea settles; avoid greasy/spicy food, caffeine, and dairy briefly.",
        ],
        "otc_guidance": [
            "Dehydration: WHO/standard Oral Rehydration Salts (ORS).",
            "Heartburn/acid reflux: OTC calcium carbonate antacid, famotidine, or short-course omeprazole per pharmacist advice.",
        ],
        "do_not_do": [
            "Avoid NSAIDs (ibuprofen/naproxen/aspirin) on an irritated or painful stomach.",
            "Do not take anti-diarrheal loperamide if you have high fever or bloody stools.",
        ],
        "red_flags": [
            "Severe right-lower abdominal pain, rigid abdomen, bloody vomit/black tarry stools, high fever, or signs of dehydration (no urine > 8 hours, dizziness).",
        ],
    },
    "headache_migraine": {
        "display_name": "Tension Headache / Migraine Pattern",
        "category": "primary_care_neuro",
        "urgency": "self_care",
        "recommended_next_mode": "self_care_otc",
        "contagious": False,
        "contagious_note": "Not contagious.",
        "first_aid_and_care": [
            "Rest in a quiet, darkened room, hydrate well, and apply a cool or warm compress to forehead/neck.",
        ],
        "otc_guidance": [
            "Acetaminophen or Ibuprofen/Naproxen early in headache onset (only if no stomach ulcer, kidney, or pregnancy contraindications; avoid frequent > 10–15 days/month use to prevent rebound headaches).",
        ],
        "do_not_do": [
            "Do not ignore a sudden 'worst headache of your life' or headache with fever/stiff neck.",
        ],
        "red_flags": [
            "SEEK EMERGENCY CARE IMMEDIATELY for: sudden explosive 'thunderclap' headache, fever + stiff neck, weakness/numbness, slurred speech, vision loss, confusion, or headache after head injury.",
        ],
    },
    "musculoskeletal_sprain": {
        "display_name": "Minor Muscle Strain / Joint Sprain",
        "category": "primary_care_msk",
        "urgency": "self_care",
        "recommended_next_mode": "self_care_otc",
        "contagious": False,
        "contagious_note": "Not contagious.",
        "first_aid_and_care": [
            "Follow Rest, wrapped Ice (15–20 min), gentle Compression, and Elevation (RICE) for the first 48 hours.",
        ],
        "otc_guidance": [
            "Topical diclofenac gel or short-term oral ibuprofen/acetaminophen if medically safe for you.",
        ],
        "do_not_do": [
            "Do not apply heat directly onto an acutely swollen bruised joint in the first 48 hours.",
        ],
        "red_flags": [
            "Visible bone/joint deformity, inability to bear weight or move the limb, numbness/tingling/cold limb, or pain after high-impact trauma.",
        ],
    },
}


class Mode1TriageEngine:
    def __init__(self, model_path: Path | None = None) -> None:
        resolved = model_path
        if resolved is None and DEFAULT_REGISTRY.exists():
            with open(DEFAULT_REGISTRY, encoding="utf-8") as f:
                reg = json.load(f)
            if "mode1" in reg and "model_path" in reg["mode1"]:
                resolved = PROJECT_ROOT / reg["mode1"]["model_path"]
        self.model_path = resolved or DEFAULT_MODE1_MODEL
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Mode 1 trained model not found at {self.model_path}. Run train_mode1.py first."
            )

        bundle = joblib.load(self.model_path)
        self.pipeline = bundle["pipeline"]
        self.model_name = str(bundle.get("model_name", "mode1_linear"))
        self.class_names: list[str] = list(bundle["class_names"])
        self.uncertain_threshold = float(bundle.get("uncertain_threshold", 0.45))
        self.high_conf_threshold = float(bundle.get("high_confidence_threshold", 0.65))

    @staticmethod
    def get_chip_catalog() -> dict[str, Any]:
        return {
            "symptom_chips": SYMPTOM_CHIP_CATALOG,
            "red_flag_chips": sorted(MODE1_RED_FLAGS),
            "body_parts": [
                "face_head",
                "scalp",
                "trunk",
                "groin_folds",
                "hands_feet",
                "arms_legs",
                "systemic_no_rash",
                "other",
            ],
        }

    def predict(
        self,
        symptom_text: str = "",
        symptom_chips: list[str] | None = None,
        body_part: str = "unspecified",
        duration_days: float | None = None,
        reported_red_flags: list[str] | None = None,
        pregnant_or_nursing: bool = False,
    ) -> dict[str, Any]:
        chips = [c.strip().lower() for c in (symptom_chips or []) if str(c).strip()]
        flags = [f.strip().lower() for f in (reported_red_flags or []) if f.strip() in MODE1_RED_FLAGS]

        if not (symptom_text or "").strip() and not chips:
            return {
                "mode": "mode1",
                "status": "insufficient_input",
                "message": "Please enter a brief description of your symptoms or select at least one symptom chip.",
                "top1": None,
                "top3_differential": [],
                "recommended_next_mode": "provide_symptoms",
            }

        X = build_single_feature_frame(symptom_text, chips=chips, body_part=body_part)
        probs = self.pipeline.predict_proba(X)[0]
        top_idx = np.argsort(probs)[::-1][:3]
        top3 = [
            {
                "class_id": int(i),
                "label": self.class_names[int(i)],
                "probability": round(float(probs[int(i)]), 4),
            }
            for i in top_idx
        ]

        top1_label = top3[0]["label"]
        top1_prob = top3[0]["probability"]

        # Immediate emergency override if severe red-flag chips are checked
        severe_emergency_flags = {
            "difficulty_breathing_or_swallowing",
            "facial_or_lip_swelling",
            "chest_pain_or_pressure",
            "severe_headache_stiff_neck",
            "confusion_or_fainting",
            "deep_uncontrolled_bleeding",
            "large_or_blistering_burn",
        }
        if any(f in severe_emergency_flags for f in flags):
            status = "emergency_override"
        elif top1_prob < self.uncertain_threshold:
            status = "uncertain"
        elif top1_prob < self.high_conf_threshold:
            status = "moderate_confidence"
        else:
            status = "confident"

        guidance = self._build_guidance(
            predicted_label=top1_label,
            status=status,
            top1_prob=top1_prob,
            flags=flags,
            duration_days=duration_days,
            pregnant_or_nursing=pregnant_or_nursing,
        )

        return {
            "mode": "mode1",
            "model_architecture": self.model_name,
            "status": status,
            "input_summary": {
                "symptom_text": symptom_text,
                "symptom_chips": chips,
                "body_part": body_part,
                "duration_days": duration_days,
                "reported_red_flags": flags,
                "pregnant_or_nursing": pregnant_or_nursing,
            },
            "top1": top3[0],
            "top3_differential": top3,
            "recommended_next_mode": guidance["recommended_next_mode"],
            "triage": guidance,
        }

    def _build_guidance(
        self,
        predicted_label: str,
        status: str,
        top1_prob: float,
        flags: list[str],
        duration_days: float | None,
        pregnant_or_nursing: bool,
    ) -> dict[str, Any]:
        if status == "emergency_override":
            base = dict(PRIMARY_CARE_GUIDANCE["allergic_anaphylaxis_alert"])
            base["display_name"] = "Immediate Medical / Emergency Attention Recommended"
            base["cautions"] = [
                f"Reported emergency red-flag symptom(s): {', '.join(flags)}. Seek emergency care or call local emergency services now."
            ]
            base["disclaimer"] = MEDICAL_DISCLAIMER
            return base

        if predicted_label in MODE2_CLINICAL_GUIDANCE:
            triage_status = "uncertain" if status == "uncertain" else status
            rec = build_triage_recommendation(
                predicted_label=predicted_label,
                status=triage_status,
                top1_prob=top1_prob,
                reported_red_flags=flags,
            )
            if rec["urgency"] == "emergency_immediate":
                next_mode = "emergency_911"
            elif predicted_label != "healthy_skin":
                next_mode = "mode2_photo_scan"
            else:
                next_mode = "self_care_otc"
            rec["recommended_next_mode"] = next_mode
        else:
            key = "cosmetic_skincare_concern" if predicted_label not in PRIMARY_CARE_GUIDANCE else predicted_label
            if status == "uncertain" and key != "allergic_anaphylaxis_alert":
                rec = build_triage_recommendation(
                    predicted_label="uncertain",
                    status="uncertain",
                    top1_prob=top1_prob,
                    reported_red_flags=flags,
                )
                rec["recommended_next_mode"] = "clinician_visit"
            else:
                base = dict(PRIMARY_CARE_GUIDANCE[key])
                escalated = bool(flags)
                if escalated:
                    base["urgency"] = "urgent_care" if base["urgency"] != "emergency_immediate" else "emergency_immediate"
                    base["otc_guidance"] = []
                rec = {
                    "guidance_key": key,
                    "display_name": base["display_name"],
                    "category": base["category"],
                    "urgency": base["urgency"],
                    "urgency_escalated": escalated,
                    "reported_red_flags": flags,
                    "contagious": base["contagious"],
                    "contagious_note": base["contagious_note"],
                    "cautions": (
                        [f"Escalated due to reported symptom(s): {', '.join(flags)}."] if escalated else []
                    ),
                    "first_aid_and_care": base["first_aid_and_care"],
                    "otc_guidance": base["otc_guidance"],
                    "do_not_do": base["do_not_do"],
                    "red_flags": base["red_flags"],
                    "recommended_next_mode": (
                        "emergency_911" if base["urgency"] == "emergency_immediate" else base["recommended_next_mode"]
                    ),
                    "disclaimer": MEDICAL_DISCLAIMER,
                }

        if duration_days is not None and duration_days >= 14 and rec["urgency"] == "self_care":
            rec["cautions"].append(
                f"Symptoms persisting >= {int(duration_days)} days generally merit an in-person pharmacist or doctor check."
            )
        if pregnant_or_nursing:
            rec["cautions"].append(
                "Pregnancy/nursing active: verify every OTC oral or topical medication with your obstetric clinician or pharmacist before use."
            )
        return rec


def fuse_mode1_and_mode2(
    mode1_result: dict[str, Any],
    mode2_result: dict[str, Any],
    mode1_weight: float = 0.25,
    mode2_weight: float = 0.75,
) -> dict[str, Any]:
    """
    Combines Mode 2 visual differential probabilities with Mode 1 symptom probabilities
    over overlapping skin/wound classes when the user provides both a photo and symptoms.
    """
    m2_top3 = {x["label"]: x["probability"] for x in mode2_result.get("top3_differential", [])}
    m1_top3 = {x["label"]: x["probability"] for x in mode1_result.get("top3_differential", [])}

    all_labels = set(m2_top3.keys()) | (set(m1_top3.keys()) & set(MODE2_CLINICAL_GUIDANCE.keys()))
    fused = []
    for lbl in all_labels:
        score = mode2_weight * m2_top3.get(lbl, 0.0) + mode1_weight * m1_top3.get(lbl, 0.0)
        fused.append({"label": lbl, "fused_score": round(score, 4)})
    fused.sort(key=lambda x: x["fused_score"], reverse=True)

    return {
        "fused_top3": fused[:3],
        "visual_top1": mode2_result.get("top1"),
        "symptom_top1": mode1_result.get("top1"),
        "agreement": (
            mode2_result.get("top1", {}).get("label") == mode1_result.get("top1", {}).get("label")
        ),
    }
