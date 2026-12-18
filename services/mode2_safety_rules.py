"""
Clinical triage, first-aid, OTC safety, and red-flag escalation rules for
PharmaSafe Mode 2 (17 medical skin & wound conditions + uncertain fallback).

All guidance is strictly informational decision support and prioritizes harm
reduction (e.g., preventing steroid misuse on fungal/bacterial/herpetic lesions,
flagging contagious rashes, and escalating systemic/emergency red flags).
"""

from __future__ import annotations

from typing import Any

MEDICAL_DISCLAIMER = (
    "PharmaSafe provides informational skin screening and safe OTC education only—not a medical diagnosis. "
    "Consult a qualified clinician or dermatologist before starting treatment, especially for children, pregnancy, "
    "immunocompromised individuals, or worsening symptoms."
)

# Classes whose test-set support in Mode 2 v2 is small (<= 18 test samples)
LOW_SUPPORT_CLASSES = {
    "herpes_shingles",
    "bacterial_skin_infection",
    "measles",
    "chickenpox",
    "urticaria_hives",
}

EMERGENCY_RED_FLAGS = {
    "difficulty_breathing_or_swallowing",
    "facial_or_lip_swelling",
    "rapidly_spreading_redness_or_warmth",
    "high_fever",
    "pus_or_foul_drainage",
    "deep_uncontrolled_bleeding",
    "eye_or_genital_involvement",
    "large_or_blistering_burn",
    "immunocompromised_or_infant",
}

MODE2_CLINICAL_GUIDANCE: dict[str, dict[str, Any]] = {
    "fungal_ringworm": {
        "display_name": "Fungal Skin Infection (Tinea / Ringworm)",
        "category": "infectious_fungal",
        "urgency": "pharmacist_or_gp",
        "contagious": True,
        "contagious_note": "Spreads through skin-to-skin contact, shared towels, bedding, gym mats, or pets.",
        "first_aid_and_care": [
            "Keep the area clean and thoroughly dry (moisture worsens fungal growth).",
            "Wear loose, breathable cotton clothing and wash towels/bedding in hot water.",
            "Wash hands after touching the rash to prevent autoinoculation to other body sites.",
        ],
        "otc_guidance": [
            "Topical OTC antifungals (e.g., Terbinafine 1% cream, Clotrimazole 1%, or Miconazole 2%) applied 1–2 cm beyond the rash border as directed by a pharmacist.",
            "Continue antifungal treatment for the full recommended duration (typically 2–4 weeks) even after skin looks clear to avoid relapse.",
        ],
        "do_not_do": [
            "DO NOT apply hydrocortisone or steroid creams (including combination steroid+antifungal creams without a prescription)—steroids suppress local immunity and cause 'tinea incognito' (spreading, harder-to-treat infection).",
            "Do not share towels, razors, socks, or clothing.",
        ],
        "red_flags": [
            "Scalp hair loss/broken hairs or nail thickening (topical creams alone rarely cure scalp/nail tinea—needs oral prescription).",
            "No improvement after 2 weeks of consistent OTC antifungal use, or pus/increasing warmth.",
        ],
    },
    "eczema_dermatitis": {
        "display_name": "Eczema / Dermatitis",
        "category": "inflammatory",
        "urgency": "self_care",
        "contagious": False,
        "contagious_note": "Not contagious.",
        "first_aid_and_care": [
            "Use lukewarm (not hot) short showers and fragrance-free gentle cleansers.",
            "Apply a thick, fragrance-free ceramide or petrolatum moisturizer within 3 minutes of bathing ('soak and seal').",
            "Identify and remove recent triggers (new soaps, fragrances, wool, harsh detergents, nickel).",
        ],
        "otc_guidance": [
            "Frequent plain emollients / barrier ointments (petrolatum, colloidal oatmeal, ceramides).",
            "For mild, non-infected, itchy patches on trunk/limbs in adults, a pharmacist may discuss short-term low-potency OTC hydrocortisone 0.5%–1% (avoid face, groin, skin folds, or prolonged use without doctor review).",
        ],
        "do_not_do": [
            "Do not apply OTC hydrocortisone if yellow honey-colored crusting, oozing pus, or spreading warmth is present (signs of secondary infection).",
            "Avoid fragranced lotions, alcohol toners, or scrubbing dry patches.",
        ],
        "red_flags": [
            "Yellow crusting, oozing pus, fever, or sudden painful clusters of tiny blisters (possible secondary bacterial or herpes infection—eczema herpeticum is urgent).",
            "Severe sleep disruption or widespread involvement not improving after 7 days.",
        ],
    },
    "burns": {
        "display_name": "Thermal / Chemical Burn",
        "category": "wound_trauma",
        "urgency": "urgent_care",
        "contagious": False,
        "contagious_note": "Not contagious, but open burn skin is vulnerable to infection.",
        "first_aid_and_care": [
            "Cool the burn immediately under cool (not ice-cold) running water for 15–20 minutes.",
            "Gently remove rings, watches, or tight clothing near the area before swelling starts (unless stuck to skin).",
            "Cover loosely with a sterile, non-stick dressing or clean plastic wrap after cooling.",
        ],
        "otc_guidance": [
            "For minor superficial (first-degree, intact skin, small area) burns only: plain sterile petrolatum or soothing aloe/burn hydrogel after cooling, plus OTC oral pain relief (acetaminophen or ibuprofen if medically safe for you).",
        ],
        "do_not_do": [
            "DO NOT apply ice, butter, cooking oil, toothpaste, turmeric/home pastes, or cotton wool directly onto a burn.",
            "DO NOT pop or peel intact burn blisters—they protect underlying healing tissue from infection.",
        ],
        "red_flags": [
            "Seek URGENT/EMERGENCY care immediately for: burns on face, hands, feet, groin, or over major joints; circumferential burns; white/charred/leathery painless skin (deep/3rd-degree); electrical or chemical burns; blisters larger than your palm; or any burn in an infant/elderly person.",
        ],
    },
    "vitiligo": {
        "display_name": "Vitiligo (Depigmentation)",
        "category": "pigmentary",
        "urgency": "pharmacist_or_gp",
        "contagious": False,
        "contagious_note": "Not contagious (autoimmune loss of pigment cells).",
        "first_aid_and_care": [
            "Protect depigmented patches strictly from UV sunburn—lacking melanin makes these areas burn rapidly.",
            "Apply broad-spectrum SPF 50+ daily on exposed patches and wear protective clothing.",
        ],
        "otc_guidance": [
            "Broad-spectrum SPF 50+ mineral or sensitive-skin sunscreen is essential.",
            "Cosmetic camouflage creams/self-tanners are safe OTC options if desired; repigmentation requires dermatologist-prescribed therapies (topical calcineurin inhibitors, targeted steroids, ruxolitinib, or narrowband UVB phototherapy).",
        ],
        "do_not_do": [
            "Do not use bleaching creams, harsh exfoliants, or unverified 'repigmentation' herbal irritants.",
            "Avoid skin trauma/friction (Koebner phenomenon can trigger new patches at injury sites).",
        ],
        "red_flags": [
            "Rapidly spreading depigmentation or associated fatigue/weight changes (clinicians often screen thyroid/autoimmune health).",
            "Any blistering sunburn on depigmented skin.",
        ],
    },
    "psoriasis_lichen": {
        "display_name": "Psoriasis / Lichenified Plaque",
        "category": "inflammatory",
        "urgency": "pharmacist_or_gp",
        "contagious": False,
        "contagious_note": "Not contagious.",
        "first_aid_and_care": [
            "Moisturize thick plaques daily with heavy, fragrance-free ointments to reduce cracking and scale.",
            "Use lukewarm water and gentle cleansers; avoid picking or scraping scales.",
        ],
        "otc_guidance": [
            "Keratolytic moisturizers (urea 5%–10% or low-strength salicylic acid lotions) or coal tar shampoos/ointments for scalp/body scales as advised by a pharmacist.",
            "Dermatologist evaluation is recommended for accurate diagnosis (psoriasis vs. lichen simplex/planus) and targeted prescription treatment.",
        ],
        "do_not_do": [
            "Do not pick or peel plaques aggressively—skin injury can worsen psoriasis (Koebner phenomenon).",
            "Do not use strong topical steroids on large areas or thin skin without medical supervision.",
        ],
        "red_flags": [
            "Joint pain/stiffness/swollen fingers or toes (screen for psoriatic arthritis).",
            "Sudden widespread redness covering most of the body, fever, or pustules (seek urgent care).",
        ],
    },
    "scabies_parasitic": {
        "display_name": "Scabies / Parasitic Infestation",
        "category": "infectious_parasitic",
        "urgency": "pharmacist_or_gp",
        "contagious": True,
        "contagious_note": "Highly contagious through prolonged skin-to-skin contact and shared bedding/clothing.",
        "first_aid_and_care": [
            "Wash all clothing, bedsheets, and towels used in the past 3 days in hot water (>= 50°C) and dry on high heat; seal non-washable items in a closed bag for 72+ hours.",
            "All close household contacts and sexual partners typically require simultaneous treatment even if asymptomatic.",
        ],
        "otc_guidance": [
            "Consult a doctor or pharmacist for confirmed diagnosis and proper topical scabicide (e.g., Permethrin 5% cream applied neck-to-toe as directed, where OTC/prescribed per local regulations).",
            "Oral OTC antihistamines or bland emollients may help post-treatment itch (itching can persist 2–4 weeks after mites are cleared).",
        ],
        "do_not_do": [
            "Do not use topical steroid creams alone—they mask the rash while allowing mites to multiply ('scabies incognito').",
            "Do not treat only one person in a household if others share beds/close contact.",
        ],
        "red_flags": [
            "Thick crusted/scaly plaques (crusted/Norwegian scabies—requires urgent medical care).",
            "Pus, yellow crusting, or fever from scratched lesions (secondary bacterial infection).",
        ],
    },
    "acne_follicular": {
        "display_name": "Acne / Folliculitis",
        "category": "inflammatory",
        "urgency": "self_care",
        "contagious": False,
        "contagious_note": "Acne is not contagious (warm-water/hot-tub folliculitis can be hygiene-related).",
        "first_aid_and_care": [
            "Wash gently twice daily with a mild, non-comedogenic cleanser.",
            "Shower promptly after sweating and avoid tight, occlusive friction over affected body areas.",
        ],
        "otc_guidance": [
            "OTC options include Benzoyl Peroxide 2.5% wash/gel, Salicylic Acid 0.5%–2%, or Adapalene 0.1% gel (introduce one active at a time + daily non-comedogenic SPF).",
            "For widespread body folliculitis, keep skin dry and clean; see a clinician if painful boils develop.",
        ],
        "do_not_do": [
            "DO NOT squeeze, pop, or pick deep nodules or pustules (increases scarring and infection).",
            "Do not stack multiple strong drying acids/retinoids together at once.",
        ],
        "red_flags": [
            "Deep painful cysts/nodules leaving scars, fever, or rapidly expanding painful red boils/abscesses.",
        ],
    },
    "bacterial_skin_infection": {
        "display_name": "Possible Bacterial Skin Infection (Impetigo / Cellulitis)",
        "category": "infectious_bacterial",
        "urgency": "urgent_care",
        "contagious": True,
        "contagious_note": "Impetigo and draining bacterial sores are contagious via direct contact or towels.",
        "first_aid_and_care": [
            "Cover draining sores loosely with a clean gauze dressing and wash hands thoroughly after touching.",
            "Do not share towels, pillowcases, or razors; wash linens in hot water.",
        ],
        "otc_guidance": [
            "Requires prompt clinician evaluation—bacterial skin infections frequently need targeted prescription topical (e.g., mupirocin) or oral antibiotics rather than OTC care alone.",
        ],
        "do_not_do": [
            "DO NOT apply hydrocortisone/steroid creams—steroids worsen bacterial infections.",
            "Do not squeeze boils or try to drain abscesses at home.",
        ],
        "red_flags": [
            "Seek URGENT medical care for rapidly spreading redness, marked warmth/swelling, red streaks, fever/chills, severe pain, or facial/periorbital involvement.",
        ],
    },
    "urticaria_hives": {
        "display_name": "Urticaria (Hives) / Acute Wheals",
        "category": "inflammatory_allergic",
        "urgency": "pharmacist_or_gp",
        "contagious": False,
        "contagious_note": "Not contagious.",
        "first_aid_and_care": [
            "Apply cool compresses and wear loose, cool clothing.",
            "Note any new medications, foods, insect stings, or viral illnesses within the past 24 hours.",
        ],
        "otc_guidance": [
            "Non-drowsy second-generation OTC oral antihistamines (e.g., cetirizine, loratadine, fexofenadine) can relieve itching per pharmacist guidance.",
        ],
        "do_not_do": [
            "Do not ignore lip/tongue swelling or breathing symptoms—hives can accompany anaphylaxis.",
            "Avoid hot baths/showers or scratching, which release more histamine.",
        ],
        "red_flags": [
            "CALL EMERGENCY SERVICES IMMEDIATELY if accompanied by swelling of lips/tongue/throat, hoarse voice, wheezing, shortness of breath, dizziness, or fainting (anaphylaxis).",
            "Individual wheals lasting > 24 hours, bruising/blistering, or fever warrant prompt doctor review.",
        ],
    },
    "herpes_shingles": {
        "display_name": "Possible Herpes Simplex / Shingles (Herpes Zoster)",
        "category": "infectious_viral",
        "urgency": "urgent_care",
        "contagious": True,
        "contagious_note": "Fluid inside blisters is contagious (shingles can transmit chickenpox to non-immune people).",
        "first_aid_and_care": [
            "Keep blisters clean, dry, and loosely covered to prevent spreading fluid.",
            "Avoid contact with pregnant individuals, newborns, and immunocompromised people until all blisters crust over.",
        ],
        "otc_guidance": [
            "See a clinician PROMPTLY (ideally within 48–72 hours of rash onset)—oral prescription antivirals work best when started early and reduce nerve pain/complications.",
            "Cool compresses and OTC oral pain relief (acetaminophen/ibuprofen if safe) while awaiting medical review.",
        ],
        "do_not_do": [
            "DO NOT apply topical steroid creams to suspected herpes or shingles blisters.",
            "Do not pop blisters or touch your eyes after touching the rash.",
        ],
        "red_flags": [
            "URGENT/EMERGENCY: Rash near the eye, nose tip, forehead, or ear; vision changes; severe headache/confusion; or immunocompromised status.",
        ],
    },
    "chickenpox": {
        "display_name": "Possible Chickenpox (Varicella)",
        "category": "viral_systemic",
        "urgency": "pharmacist_or_gp",
        "contagious": True,
        "contagious_note": "Highly contagious via airborne droplets and blister fluid until every blister has crusted over.",
        "first_aid_and_care": [
            "Isolate at home until all blisters have dried and crusted over.",
            "Trim fingernails short and use cool baths or calamine lotion to prevent scratching and secondary bacterial infection.",
        ],
        "otc_guidance": [
            "Calamine lotion, colloidal oatmeal baths, and acetaminophen for fever/discomfort (confirm dosing for age/weight).",
            "Contact a clinician early, especially for adults, pregnant individuals, infants, or high-risk patients who may need antivirals.",
        ],
        "do_not_do": [
            "NEVER give aspirin or aspirin-containing medicines to children/teenagers with chickenpox (risk of Reye's syndrome).",
            "Avoid ibuprofen in chickenpox unless explicitly advised by a doctor (some guidelines caution about secondary skin infection risk).",
        ],
        "red_flags": [
            "Difficulty breathing, persistent high fever, severe headache/stiff neck, confusion, dehydration, or red/hot/pus-filled blisters.",
        ],
    },
    "hfmd": {
        "display_name": "Hand, Foot, and Mouth Disease (HFMD)",
        "category": "viral_systemic",
        "urgency": "pharmacist_or_gp",
        "contagious": True,
        "contagious_note": "Contagious through saliva, nasal secretions, blister fluid, and stool.",
        "first_aid_and_care": [
            "Focus on hydration—cool liquids, popsicles, and soft non-acidic foods if mouth sores hurt.",
            "Wash hands frequently, disinfect toys/surfaces, and stay home while fever or open blisters are present.",
        ],
        "otc_guidance": [
            "Supportive care: OTC acetaminophen or ibuprofen (if age-appropriate and no contraindications) for fever/mouth pain.",
        ],
        "do_not_do": [
            "Do not give aspirin to children or teenagers.",
            "Avoid spicy, salty, or citrus drinks that sting mouth ulcers; do not pop hand/foot blisters.",
        ],
        "red_flags": [
            "Signs of dehydration (dry mouth, no tears, very few wet diapers/urination), high fever > 3 days, lethargy, stiff neck, or rapid breathing.",
        ],
    },
    "measles": {
        "display_name": "Possible Measles / Viral Exanthem",
        "category": "viral_systemic",
        "urgency": "urgent_care",
        "contagious": True,
        "contagious_note": "Measles is airborne and extremely contagious—call your clinic BEFORE arriving so they can isolate you.",
        "first_aid_and_care": [
            "Isolate immediately from others (especially infants, pregnant people, and unvaccinated/immunocompromised contacts).",
            "Call your healthcare provider or local health line ahead of visiting.",
        ],
        "otc_guidance": [
            "Requires medical evaluation rather than self-treatment; supportive hydration and fever control per clinician advice.",
        ],
        "do_not_do": [
            "Do not walk into a crowded clinic waiting room without calling ahead if measles is suspected.",
            "Do not give aspirin to children/teens.",
        ],
        "red_flags": [
            "Shortness of breath, persistent high fever, ear pain, severe drowsiness/confusion, or dehydration.",
        ],
    },
    "monkeypox_cowpox": {
        "display_name": "Possible Mpox / Orthopox Vesicular Lesion",
        "category": "infectious_viral",
        "urgency": "urgent_care",
        "contagious": True,
        "contagious_note": "Contagious via close physical contact, lesion fluid/crusts, and contaminated linens until scabs fall off and fresh skin forms.",
        "first_aid_and_care": [
            "Isolate lesions by covering them cleanly and avoid close skin-to-skin contact until evaluated by a clinician.",
            "Do not share bedding, towels, or utensils.",
        ],
        "otc_guidance": [
            "Seek prompt clinical testing/evaluation; supportive pain/itch relief per clinician advice.",
        ],
        "do_not_do": [
            "Do not pop, scratch, or shave over lesions.",
            "Do not apply topical steroid creams.",
        ],
        "red_flags": [
            "Eye pain/vision changes, severe rectal/oral pain preventing hydration, breathing difficulty, or immunocompromised status.",
        ],
    },
    "abrasion_bruise": {
        "display_name": "Abrasion (Scrape) / Bruise",
        "category": "wound_trauma",
        "urgency": "self_care",
        "contagious": False,
        "contagious_note": "Not contagious.",
        "first_aid_and_care": [
            "For abrasions: rinse thoroughly under clean running tap water for several minutes to flush dirt/gravel, and clean surrounding skin with mild soap.",
            "Keep the scrape moist with a thin layer of plain petrolatum jelly and cover with a clean sterile non-stick bandage.",
            "For closed bruises: apply a wrapped cold pack for 15–20 minutes and elevate if swollen.",
        ],
        "otc_guidance": [
            "Plain sterile petrolatum (Vaseline/Aquaphor) + sterile gauze/non-stick dressing supports faster moist wound healing than leaving scabs dry.",
        ],
        "do_not_do": [
            "Avoid pouring hydrogen peroxide or rubbing alcohol into open scrapes—they damage healthy healing tissue.",
            "Do not leave embedded dirt/gravel inside an abrasion (risk of infection and 'traumatic tattooing').",
        ],
        "red_flags": [
            "Embedded debris you cannot rinse out, dirty wound with outdated tetanus shot (> 5 years), increasing redness/pus/warmth/fever, or severe joint swelling/inability to bear weight.",
        ],
    },
    "cut_laceration_wound": {
        "display_name": "Cut / Laceration Wound",
        "category": "wound_trauma",
        "urgency": "urgent_care",
        "contagious": False,
        "contagious_note": "Not contagious.",
        "first_aid_and_care": [
            "Apply firm, direct pressure with a clean cloth or sterile gauze for 10–15 minutes to stop bleeding; elevate the injured limb if possible.",
            "Once bleeding slows on minor shallow cuts, rinse gently under clean running water and cover with a sterile dressing.",
        ],
        "otc_guidance": [
            "Minor shallow cuts only: clean with running water, thin layer of plain petrolatum, and sterile bandage changed daily.",
        ],
        "do_not_do": [
            "Do not use hydrogen peroxide/iodine deep inside gaping wounds.",
            "Do not remove a deeply embedded object—stabilize it and seek emergency care.",
        ],
        "red_flags": [
            "SEEK URGENT CARE / STITCHES (ideally within 6–12 hours) if: bleeding won't stop after 10–15 min of firm pressure; wound is deep, gaping, >1–2 cm, or shows fat/muscle/tendon; cut on face/hand/joint; animal/human bite; dirty/rusty object (check tetanus booster); or numbness/loss of movement.",
        ],
    },
    "healthy_skin": {
        "display_name": "No clear signs of a wound or burn in this photo",
        "category": "normal",
        "urgency": "self_care",
        "contagious": None,
        "contagious_note": "A photo cannot rule out an infection.",
        "first_aid_and_care": [
            "The scan did not identify a clear skin problem. It can miss conditions and cannot confirm that your skin is healthy.",
            "Continue routine gentle cleansing, moisturizing, and daily broad-spectrum sunscreen.",
        ],
        "otc_guidance": [
            "If you still notice pain, itching, or a changing spot, upload a sharper close-up in bright indirect lighting or consult a clinician.",
        ],
        "do_not_do": [
            "Do not ignore symptoms (itching, pain, changing mole) solely because a photo appears clear.",
        ],
        "red_flags": [
            "Any mole showing ABCDE changes (Asymmetry, Border irregularity, Color variation, Diameter > 6mm, Evolving) should be checked by a dermatologist.",
        ],
    },
    "uncertain": {
        "display_name": "Uncertain Visual Match — Needs Closer Review",
        "category": "uncertain",
        "urgency": "pharmacist_or_gp",
        "contagious": None,
        "contagious_note": "Treat unknown rashes/sores cautiously (avoid sharing towels) until evaluated.",
        "first_aid_and_care": [
            "The model's top confidence is below the safety threshold (< 60%), so avoid guessing medicated creams.",
            "Try retaking a sharp, well-lit close-up without flash glare, or review the Top-3 differential possibilities with a pharmacist/doctor.",
        ],
        "otc_guidance": [
            "Keep the area clean, dry, and protected with bland fragrance-free moisturizer or clean gauze if weeping.",
            "Avoid medicated steroid or antibiotic creams until a clinician confirms the cause.",
        ],
        "do_not_do": [
            "DO NOT apply hydrocortisone/steroid creams on an uncertain rash (can worsen fungal, bacterial, or viral infections).",
        ],
        "red_flags": [
            "Seek prompt care for fever, spreading redness/warmth, pus, severe pain, eye/genital involvement, or breathing/swelling symptoms.",
        ],
    },
}


def build_triage_recommendation(
    predicted_label: str,
    status: str,
    top1_prob: float,
    reported_red_flags: list[str] | None = None,
) -> dict[str, Any]:
    """
    Produces final clinical triage guidance, automatically falling back to `uncertain`
    when confidence is below threshold (`status == "uncertain"`), adding low-support
    cautions where appropriate, and escalating urgency if the user reports red flags.
    """
    guidance_key = "uncertain" if status == "uncertain" else predicted_label
    base = dict(MODE2_CLINICAL_GUIDANCE.get(guidance_key, MODE2_CLINICAL_GUIDANCE["uncertain"]))

    urgency = base["urgency"]
    active_flags = [f for f in (reported_red_flags or []) if f in EMERGENCY_RED_FLAGS]
    escalated = False

    if active_flags:
        escalated = True
        if active_flags and (
            "difficulty_breathing_or_swallowing" in active_flags
            or "facial_or_lip_swelling" in active_flags
            or "deep_uncontrolled_bleeding" in active_flags
            or "large_or_blistering_burn" in active_flags
        ):
            urgency = "emergency_immediate"
        else:
            urgency = "urgent_care"

    cautions: list[str] = []
    if status == "uncertain":
        cautions.append(
            f"Top visual confidence ({top1_prob:.0%}) is below the 60% safety cutoff; showing Top-3 differential possibilities instead of a single match."
        )
    elif status == "moderate_confidence":
        cautions.append(
            f"Moderate confidence ({top1_prob:.0%}); review the Top-3 differential possibilities and consider retaking in brighter indirect light."
        )

    if predicted_label in LOW_SUPPORT_CLASSES and status != "uncertain":
        cautions.append(
            "Note: This condition had fewer training examples in our validation dataset—confirm with a pharmacist or doctor before starting medicated treatment."
        )

    if escalated:
        cautions.insert(
            0,
            f"URGENT ESCALATION: Reported red-flag symptom(s) ({', '.join(active_flags)}) require prompt medical evaluation rather than self-care.",
        )

    return {
        "guidance_key": guidance_key,
        "display_name": base["display_name"],
        "category": base["category"],
        "urgency": urgency,
        "urgency_escalated": escalated,
        "reported_red_flags": active_flags,
        "contagious": base["contagious"],
        "contagious_note": base["contagious_note"],
        "cautions": cautions,
        "first_aid_and_care": base["first_aid_and_care"],
        "otc_guidance": [] if escalated else base["otc_guidance"],
        "do_not_do": base["do_not_do"],
        "red_flags": base["red_flags"],
        "disclaimer": MEDICAL_DISCLAIMER,
    }
