"""
Step 5: Build the Mode 1 Symptom Triage dataset (22 clinical triage classes)
combining:
  1) Real clinical descriptor + body-part records from DermaCon-IN (via mode2_manifest.csv),
     preserving exact subject-level train/val/test splits and NEVER leaking diagnosis names
     into input features.
  2) Diverse, group-split clinical symptom & chip scenarios across skin/wound classes,
     cosmetic skincare routing (Mode 3), and common primary-care triage classes.

Outputs to D:/PharmaSafe/data/processed/:
  - mode1_symptom_dataset.csv
  - mode1_label_map.json
  - mode1_stats.json
"""

from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(r"D:\PharmaSafe")
MODE2_MANIFEST = PROJECT_ROOT / "data" / "processed" / "mode2_manifest.csv"
PROCESSED_ROOT = PROJECT_ROOT / "data" / "processed"

SEED = 42

# 22 Mode 1 classes: 16 pathological Mode 2 classes + 6 primary-care / routing classes
MODE1_CLASSES = [
    # 16 Mode 2 skin & wound classes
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
    # 6 additional Mode 1 routing & primary-care triage classes
    "cosmetic_skincare_concern",
    "allergic_anaphylaxis_alert",
    "respiratory_viral_flu",
    "gi_stomach_upset",
    "headache_migraine",
    "musculoskeletal_sprain",
]

# Map DermaCon-IN visual descriptors into patient-friendly symptom phrases & chips
DESCRIPTOR_TO_PHRASE = {
    "Erythema": ("redness / inflamed skin", "redness"),
    "Plaque": ("raised thickened patch", "raised_patch"),
    "Scale": ("flaky scaly skin", "scaly_flaky"),
    "Papule": ("small raised bumps", "raised_bumps"),
    "Pustule": ("pus-filled bumps", "pus_bumps"),
    "Vesicle": ("small fluid-filled blisters", "blisters_fluid"),
    "Bulla": ("large fluid blisters", "blisters_fluid"),
    "Crust": ("crusted oozing sores", "crusting_oozing"),
    "Exudate": ("weeping fluid drainage", "crusting_oozing"),
    "Abscess": ("painful swollen pus pocket", "pus_bumps"),
    "Wheal": ("itchy raised hives or welts", "hives_welts"),
    "Burrow": ("tiny burrow tracks with intense itching", "intense_night_itch"),
    "Comedo": ("blackheads and whiteheads", "clogged_pores"),
    "Cyst": ("deep painful lumps under skin", "deep_painful_lumps"),
    "Nodule": ("firm tender lumps", "deep_painful_lumps"),
    "White (Hypopigmentation)": ("pale or chalk-white depigmented patches", "white_patches"),
    "Lichenification": ("thick leathery skin from scratching", "thick_scaly_plaque"),
    "Hyperkeratotic plaques": ("thick rough scaly plaques", "thick_scaly_plaque"),
    "Excoriation": ("scratch marks from severe itching", "itchy"),
    "Fissure": ("cracked painful skin", "dry_cracked"),
    "Xerosis": ("very dry rough skin", "dry_cracked"),
    "Erosion": ("raw shallow broken skin", "raw_broken_skin"),
    "Ulcer": ("open sore or ulcer", "open_wound"),
    "Edema": ("swelling around the rash", "swelling"),
    "Patch": ("flat discolored patch", "discolored_patch"),
    "Macule": ("flat spot on skin", "discolored_patch"),
    "Purpura/Petechiae": ("tiny red or purple spots under skin", "purple_red_spots"),
    "Scar": ("scarred area", "scar_mark"),
    "Atrophy": ("thinning skin", "thin_skin"),
}


def simplify_body_part(raw_bp: str) -> tuple[str, str]:
    s = raw_bp.lower()
    if not s:
        return "unspecified", "on my skin"
    if "groin" in s or "inguinal" in s or "genital" in s or "gluteal" in s:
        return "groin_folds", "in my groin or skin folds"
    if "head" in s or "face" in s or "cheek" in s or "chin" in s or "nose" in s or "forehead" in s:
        return "face_head", "on my face or head"
    if "scalp" in s:
        return "scalp", "on my scalp"
    if "palm" in s or "feet" in s or "hand" in s or "sole" in s or "finger" in s or "toe" in s:
        return "hands_feet", "on my hands or feet"
    if "trunk" in s or "chest" in s or "abdomen" in s or "back" in s or "axilla" in s:
        return "trunk", "on my chest, back, or torso"
    if "upper extremities" in s or "lower extremities" in s or "arm" in s or "leg" in s or "thigh" in s:
        return "arms_legs", "on my arms or legs"
    return "other", "on my skin"


# Diverse scenario banks per class: each item is (template_group_id, body_part, chips, sentences)
# Splitting by template_group_id ensures val/test never reuse exact phrasing templates from train.
CURATED_SCENARIOS: dict[str, list[tuple[str, str, list[str], list[str]]]] = {
    "fungal_ringworm": [
        ("fr_1", "groin_folds", ["itchy", "ring_border", "scaly_flaky", "redness"], [
            "I have a very itchy red rash with a raised scaly edge in my groin fold for over a week.",
            "Ring-shaped itchy rash in my inner thigh crease that burns when I sweat.",
        ]),
        ("fr_2", "arms_legs", ["ring_border", "itchy", "scaly_flaky"], [
            "Circular red patch on my forearm with clearer skin in the center and a scaly outer ring.",
            "Expanding round itchy spot on my leg that keeps growing outward along the rim.",
        ]),
        ("fr_3", "hands_feet", ["itchy", "scaly_flaky", "dry_cracked"], [
            "Peeling itchy skin between my toes with redness and mild burning.",
            "Cracked scaly itchy rash between my fourth and fifth toes after gym showers.",
        ]),
        ("fr_4", "trunk", ["ring_border", "itchy", "redness"], [
            "Started steroid cream on a round itchy rash on my chest and now it got bigger and redder.",
            "Multiple round scaly itchy patches spreading on my back and shoulder.",
        ]),
    ],
    "eczema_dermatitis": [
        ("ec_1", "arms_legs", ["itchy", "dry_cracked", "redness"], [
            "Dry itchy red patches inside my elbows and behind my knees that flare up in dry weather.",
            "My inner elbow creases are dry, cracked, and constantly itching.",
        ]),
        ("ec_2", "hands_feet", ["itchy", "dry_cracked", "redness"], [
            "Dry red cracked skin on my hands and knuckles after washing dishes with harsh soap.",
            "Intensely itchy dry patches on the backs of my hands that sting when I put lotion on.",
        ]),
        ("ec_3", "face_head", ["itchy", "dry_cracked", "redness", "scaly_flaky"], [
            "Red itchy flaky rash on my eyelids and cheeks after trying a new fragranced cleanser.",
            "Irritated dry itchy skin around my neck after wearing a new necklace or perfume.",
        ]),
        ("ec_4", "trunk", ["itchy", "dry_cracked", "raised_patch"], [
            "Sensitive dry itchy rash on my torso from a new laundry detergent.",
            "Recurring atopic dermatitis flare with dry scaly patches that itch badly at night.",
        ]),
    ],
    "burns": [
        ("bn_1", "hands_feet", ["painful_burn", "redness", "blisters_fluid"], [
            "Spilled boiling water on my hand while cooking, skin is bright red, stinging, and forming a blister.",
            "Touched a hot pan with my fingers, very painful red burn with a small fluid blister.",
        ]),
        ("bn_2", "arms_legs", ["painful_burn", "redness", "blisters_fluid"], [
            "Hot cooking oil splashed onto my forearm leaving painful red skin and blistering.",
            "Exhaust pipe burn on my calf that is throbbing, red, and starting to blister.",
        ]),
        ("bn_3", "trunk", ["painful_burn", "redness"], [
            "Bad sunburn across my shoulders and back after being outdoors all afternoon, hot and tender to touch.",
            "Steam scald on my chest, skin feels burning hot and painful.",
        ]),
        ("bn_4", "face_head", ["painful_burn", "blisters_fluid", "swelling"], [
            "Chemical cleaner splashed near my cheek causing burning pain and redness.",
            "Curling iron burn on my neck that is red, blistered, and stinging badly.",
        ]),
    ],
    "vitiligo": [
        ("vt_1", "face_head", ["white_patches"], [
            "Smooth chalk-white patches losing skin color around my mouth and eyes without itching or pain.",
            "Painless milky-white depigmented spots appearing on my chin and forehead.",
        ]),
        ("vt_2", "hands_feet", ["white_patches"], [
            "Pale white patches spreading symmetrically on my fingers and knuckles, not scaly or itchy.",
            "Skin pigment completely fading into white patches on the backs of both hands.",
        ]),
        ("vt_3", "arms_legs", ["white_patches"], [
            "Flat bright white patches on my elbows and shins that sunburn very easily.",
            "Gradual loss of skin pigment leaving smooth pale patches on my knees.",
        ]),
        ("vt_4", "trunk", ["white_patches"], [
            "Smooth depigmented white spots on my chest and armpits that have slowly grown over months.",
            "Clearly outlined white skin patches on my lower back without any rash or flaking.",
        ]),
    ],
    "psoriasis_lichen": [
        ("ps_1", "arms_legs", ["thick_scaly_plaque", "scaly_flaky", "redness"], [
            "Thick raised red plaques covered in silvery-white scales on both elbows and knees.",
            "Well-defined scaly thick patches on my shins and knees that flake off onto clothes.",
        ]),
        ("ps_2", "scalp", ["thick_scaly_plaque", "scaly_flaky", "itchy"], [
            "Thick crusty white scales along my hairline and scalp behind my ears.",
            "Stubborn raised scaly patches on my scalp that are worse than regular dandruff.",
        ]),
        ("ps_3", "hands_feet", ["thick_scaly_plaque", "itchy", "dry_cracked"], [
            "Flat-topped purplish itchy bumps on my wrists and ankles with fine white lines.",
            "Thickened leathery plaques on my palms with pitted fingernails.",
        ]),
        ("ps_4", "trunk", ["thick_scaly_plaque", "scaly_flaky", "redness"], [
            "Thick red scaly plaques on my lower back along with stiff aching finger joints.",
            "Chronic raised scaly skin plaques that flare after stress or a throat infection.",
        ]),
    ],
    "scabies_parasitic": [
        ("sc_1", "hands_feet", ["intense_night_itch", "itchy", "raised_bumps"], [
            "Unbearable itching that gets way worse at night with tiny bumps between my fingers and on my wrists.",
            "Tiny wavy burrow lines and intensely itchy red bumps in the webs of my fingers.",
        ]),
        ("sc_2", "groin_folds", ["intense_night_itch", "itchy", "raised_bumps"], [
            "Severe nighttime itching around my waistband, groin, and buttocks; my roommate has the same rash.",
            "Everyone in our house started itching violently at night with small crusted bumps around the waist.",
        ]),
        ("sc_3", "arms_legs", ["intense_night_itch", "itchy", "raw_broken_skin"], [
            "Intense nocturnal itch on my forearms and armpits with scratch marks and tiny red papules.",
            "Can't sleep because my wrists, elbows, and beltline itch intensely every night.",
        ]),
        ("sc_4", "trunk", ["intense_night_itch", "itchy", "raised_bumps"], [
            "Itchy rash spreading around my navel and underarms after staying in shared hostel bedding.",
            "Persistent nighttime itching for two weeks with tiny scattered bumps in body folds.",
        ]),
    ],
    "acne_follicular": [
        ("ac_1", "face_head", ["clogged_pores", "pus_bumps", "raised_bumps"], [
            "Whiteheads, blackheads, and painful red pimples with pus on my forehead and jawline.",
            "Recurring cystic acne bumps and oily breakouts on my cheeks and chin.",
        ]),
        ("ac_2", "trunk", ["pus_bumps", "raised_bumps", "redness"], [
            "Red pus-filled bumps and clogged pores breaking out across my upper back and shoulders.",
            "Sweaty workout folliculitis with small tender red pimples on my chest and back.",
        ]),
        ("ac_3", "arms_legs", ["pus_bumps", "raised_bumps", "redness"], [
            "Small inflamed bumps around hair follicles on my thighs after shaving or tight leggings.",
            "Tender pimple-like bumps around hair follicles on my buttock and upper arms.",
        ]),
        ("ac_4", "groin_folds", ["pus_bumps", "raised_bumps", "redness"], [
            "Razor bumps and infected hair follicles in the bikini line after shaving.",
            "Itchy tender pustules around hair roots after hot-tub exposure.",
        ]),
    ],
    "bacterial_skin_infection": [
        ("bs_1", "face_head", ["crusting_oozing", "pus_bumps", "spreading_redness"], [
            "Red sores around my child's nose and mouth oozing fluid and forming honey-colored yellow crusts.",
            "Spreading crusty golden-yellow scabs around the chin and nostrils.",
        ]),
        ("bs_2", "arms_legs", ["spreading_redness", "swelling", "fever", "pus_bumps"], [
            "Hot, swollen, painful spreading redness on my lower leg with fever and chills.",
            "A painful red boil on my arm that is warm to touch, swollen, and draining pus.",
        ]),
        ("bs_3", "hands_feet", ["spreading_redness", "swelling", "pus_bumps"], [
            "Red swollen painful skin around my fingernail with pus drainage after a hangnail.",
            "Minor scrape on my shin turned hot, red, swollen, and started oozing pus.",
        ]),
        ("bs_4", "trunk", ["pus_bumps", "swelling", "spreading_redness"], [
            "Painful throbbing abscess lump on my back that keeps getting redder and warmer.",
            "Spreading warm tender redness around an ingrown hair with red streaks and mild fever.",
        ]),
    ],
    "urticaria_hives": [
        ("ur_1", "trunk", ["hives_welts", "itchy", "raised_patch"], [
            "Sudden raised itchy pink welts appearing on my chest and back that change shape and move around.",
            "Itchy mosquito-bite-like hives popped up across my torso after starting a new antibiotic.",
        ]),
        ("ur_2", "arms_legs", ["hives_welts", "itchy", "swelling"], [
            "Blanching raised red hives on my arms and thighs that itch strongly and fade in one spot while popping up elsewhere.",
            "Allergic wheals and hives broke out on my legs after eating shellfish, no breathing trouble.",
        ]),
        ("ur_3", "face_head", ["hives_welts", "itchy", "swelling"], [
            "Raised itchy wheals on my neck and jawline that appeared suddenly over an hour.",
            "Stress or heat-triggered itchy red welts coming and going over the past two days.",
        ]),
        ("ur_4", "other", ["hives_welts", "itchy"], [
            "Sudden itchy hives all over my body without blisters or fever, just raised welts.",
            "Welts appear wherever tight clothing presses on my skin and itch intensely.",
        ]),
    ],
    "herpes_shingles": [
        ("hs_1", "trunk", ["blisters_fluid", "painful_tingling", "one_sided_rash"], [
            "Painful burning tingling on one side of my ribs followed by a band of clustered fluid blisters.",
            "Strip of painful fluid-filled blisters wrapping halfway around my right torso, never crossing the midline.",
        ]),
        ("hs_2", "face_head", ["blisters_fluid", "painful_tingling"], [
            "Tingling burning pain on my lip followed by a cluster of small painful cold-sore blisters.",
            "Painful clustered blisters on one side of my forehead near my eyebrow with throbbing nerve pain.",
        ]),
        ("hs_3", "arms_legs", ["blisters_fluid", "painful_tingling", "one_sided_rash"], [
            "Shooting nerve pain down one shoulder and arm with a patch of grouped blisters on red skin.",
            "Burning sensation for 2 days before grouped blisters erupted on one side of my lower back.",
        ]),
        ("hs_4", "groin_folds", ["blisters_fluid", "painful_tingling"], [
            "Painful clustered small blisters and shallow ulcers in the genital area with tingling beforehand.",
            "Tender burning cluster of fluid blisters on one buttock that hurts when sitting.",
        ]),
    ],
    "chickenpox": [
        ("cp_1", "trunk", ["blisters_fluid", "itchy", "fever"], [
            "Fever and fatigue followed by super itchy red spots turning into teardrop blisters all over chest and back.",
            "Itchy rash starting on the torso and spreading to face and scalp with blisters at different stages of crusting.",
        ]),
        ("cp_2", "face_head", ["blisters_fluid", "itchy", "fever"], [
            "Child has mild fever and crops of itchy fluid-filled blisters on the scalp, face, and belly.",
            "Widespread itchy blisters and crusted scabs appearing together after school chickenpox exposure.",
        ]),
        ("cp_3", "other", ["blisters_fluid", "itchy", "fever"], [
            "Low-grade fever, body aches, and hundreds of itchy dewdrop blisters breaking out over my body.",
            "New itchy blisters still popping up while older spots are already crusting over.",
        ]),
        ("cp_4", "arms_legs", ["blisters_fluid", "itchy", "fever"], [
            "Unvaccinated teen with fever, headache, and generalized itchy vesicular rash on trunk and limbs.",
            "Very itchy fluid blisters spreading from torso outward after sibling had varicella.",
        ]),
    ],
    "hfmd": [
        ("hf_1", "hands_feet", ["blisters_fluid", "fever", "mouth_sores"], [
            "Child has fever, painful sores inside the mouth, and small red spots/blisters on palms and soles of feet.",
            "Toddler refusing to eat or drink due to painful mouth ulcers, plus oval blisters on hands and feet.",
        ]),
        ("hf_2", "hands_feet", ["blisters_fluid", "mouth_sores", "fever"], [
            "Sore throat, drooling, and small tender blisters on fingers, palms, and soles after daycare outbreak.",
            "Painful blisters on the palms and feet with ulcers on the tongue and inside cheeks.",
        ]),
        ("hf_3", "hands_feet", ["blisters_fluid", "mouth_sores"], [
            "Grayish oval blisters on fingertips and heels along with sore throat and fever.",
            "Rash on palms, soles, and buttocks in a young child with mouth pain.",
        ]),
        ("hf_4", "face_head", ["mouth_sores", "fever", "blisters_fluid"], [
            "Fever for two days followed by painful mouth sores and flat red spots on hands and feet.",
            "Hands and feet have tender little blisters and inside of mouth has painful ulcers.",
        ]),
    ],
    "measles": [
        ("ms_1", "face_head", ["fever", "cough_cold_eyes", "redness"], [
            "High fever, hacking cough, runny nose, red watery eyes, and blotchy red rash starting on face and hairline.",
            "Rash started behind the ears and forehead and spread downward to chest after 3 days of high fever and red eyes.",
        ]),
        ("ms_2", "trunk", ["fever", "cough_cold_eyes", "discolored_patch"], [
            "High fever, cough, conjunctivitis, tiny white spots inside cheeks, and spreading blotchy red rash down torso.",
            "Blotchy red-brown rash spreading from face to neck and trunk with severe cough and light sensitivity.",
        ]),
        ("ms_3", "other", ["fever", "cough_cold_eyes"], [
            "Unvaccinated traveler with high fever, coryza, red eyes, and confluent maculopapular rash spreading top to bottom.",
            "Child very miserable with high fever, dry cough, watery red eyes, and blotchy rash spreading down the body.",
        ]),
        ("ms_4", "face_head", ["fever", "cough_cold_eyes", "redness"], [
            "Four days of high fever and cough before a red flat rash broke out on the face and spread to the trunk.",
            "Fever 103F, pink watery eyes, runny nose, and spreading flat red spots starting at the hairline.",
        ]),
    ],
    "monkeypox_cowpox": [
        ("mp_1", "hands_feet", ["blisters_fluid", "fever", "swollen_lymph_nodes"], [
            "Fever, body aches, and swollen lymph nodes followed by deep firm round blisters on palms and face.",
            "Firm umbilicated pustules with a dimpled center on my hands and torso after fever and swollen glands.",
        ]),
        ("mp_2", "groin_folds", ["blisters_fluid", "swollen_lymph_nodes", "fever"], [
            "Painful deep-seated pustular sores in the genital/perianal area with swollen groin lymph nodes and fever.",
            "Firm round blister-like lesions in groin and trunk that feel deep and tender with chills.",
        ]),
        ("mp_3", "face_head", ["blisters_fluid", "swollen_lymph_nodes", "fever"], [
            "Swollen neck glands, headache, and fever before deep round pustules appeared on my face and arms.",
            "Close contact exposure followed by fever and firm uniform pustular lesions.",
        ]),
        ("mp_4", "trunk", ["blisters_fluid", "swollen_lymph_nodes"], [
            "Deep firm blisters with central dimpling progressing at the same stage along with swollen lymph nodes.",
            "Painful vesicular-pustular lesions on torso and limbs after prodrome of fatigue and fever.",
        ]),
    ],
    "abrasion_bruise": [
        ("ab_1", "arms_legs", ["raw_broken_skin", "swelling"], [
            "Fell off my bicycle and scraped all the top skin off my knee and elbow on concrete.",
            "Road rash scrape on my shin with dirt around the raw skinned area and soreness.",
        ]),
        ("ab_2", "arms_legs", ["swelling", "bruise_discoloration"], [
            "Banged my shin hard against a table edge, large purple-blue bruise and tender swelling, skin intact.",
            "Twisted ankle yesterday and now there is a dark purple bruise and mild swelling on the side of my foot.",
        ]),
        ("ab_3", "hands_feet", ["raw_broken_skin", "bruise_discoloration"], [
            "Skinned my palm falling on asphalt, shallow stinging scrape with minor oozing.",
            "Slammed my finger in a door, painful purple bruise under the nail and swollen knuckle.",
        ]),
        ("ab_4", "face_head", ["raw_broken_skin", "bruise_discoloration"], [
            "Rug burn / friction scrape on my cheek and bruised cheekbone after a minor fall.",
            "Shallow skinned abrasion on my shoulder from sports turf.",
        ]),
    ],
    "cut_laceration_wound": [
        ("ct_1", "hands_feet", ["open_wound", "bleeding"], [
            "Sliced my finger deeply with a kitchen knife, bleeding steadily and edges of the cut look slightly apart.",
            "Broken glass cut my palm, bleeding a lot and I'm worried it might need stitches.",
        ]),
        ("ct_2", "arms_legs", ["open_wound", "bleeding"], [
            "Deep cut on my forearm from sharp metal that keeps oozing blood after 10 minutes of pressure.",
            "Stepped on a rusty nail or sharp metal edge causing a puncture cut on my foot.",
        ]),
        ("ct_3", "face_head", ["open_wound", "bleeding"], [
            "Split my eyebrow/chin open after falling, gaping cut bleeding on my face.",
            "Clean shallow razor cut on my shin bleeding mildly.",
        ]),
        ("ct_4", "trunk", ["open_wound", "bleeding"], [
            "Long sharp laceration on my shoulder with separated skin edges needing wound closure advice.",
            "Knife slip left a 2 cm cut that won't stay closed without holding it together.",
        ]),
    ],
    "cosmetic_skincare_concern": [
        ("cs_1", "face_head", ["skincare_routine", "clogged_pores", "oily_shine"], [
            "My T-zone gets very oily and shiny by midday with visible enlarged pores and blackheads on my nose.",
            "Looking for a safe AM/PM skincare routine for oily skin, open pores, and occasional dark spots.",
        ]),
        ("cs_2", "face_head", ["skincare_routine", "dark_spots", "dark_circles"], [
            "I have leftover dark spots from old pimples, dull uneven skin tone, and under-eye dark circles.",
            "Can I use Vitamin C, niacinamide, and retinol together for hyperpigmentation and fine lines?",
        ]),
        ("cs_3", "face_head", ["skincare_routine", "dry_cracked"], [
            "My facial skin feels tight, dull, and flaky around my cheeks and I want moisturizer and sunscreen advice.",
            "Looking for pregnancy-safe skincare ingredients for melasma, fine lines, and dry skin.",
        ]),
        ("cs_4", "face_head", ["skincare_routine", "dark_circles"], [
            "Tired-looking under-eye dark circles and early forehead wrinkles; what routine should I follow?",
            "Want a daily sunscreen and gentle anti-aging skincare regimen for combination skin.",
        ]),
    ],
    "allergic_anaphylaxis_alert": [
        ("aa_1", "face_head", ["hives_welts", "swelling", "breathing_or_swelling"], [
            "Sudden hives all over plus my lips and tongue are swelling and my throat feels tight.",
            "After eating peanuts my face swelled up, voice got hoarse, and I am wheezing and short of breath.",
        ]),
        ("aa_2", "other", ["hives_welts", "breathing_or_swelling"], [
            "Took a new pill and within 20 minutes I have widespread hives, dizziness, and trouble swallowing.",
            "Bee sting caused swollen eyelids, hives, chest tightness, and feeling faint.",
        ]),
        ("aa_3", "face_head", ["swelling", "breathing_or_swelling"], [
            "My lips and throat are swelling rapidly and it is getting hard to breathe.",
            "Severe allergic reaction with facial swelling, wheezing, and rapid heartbeat.",
        ]),
        ("aa_4", "trunk", ["hives_welts", "breathing_or_swelling", "swelling"], [
            "Allergic hives spreading fast with shortness of breath and lightheadedness.",
            "Swollen tongue and throat tightness right after a new medication.",
        ]),
    ],
    "respiratory_viral_flu": [
        ("rv_1", "systemic_no_rash", ["fever", "cough_cold_eyes", "sore_throat"], [
            "Runny nose, scratchy sore throat, dry cough, body aches, and mild fever for 2 days.",
            "Flu-like symptoms with chills, congestion, fatigue, and cough, no rash.",
        ]),
        ("rv_2", "systemic_no_rash", ["cough_cold_eyes", "sore_throat"], [
            "Blocked nose, sneezing, mild sore throat, and tickly cough since yesterday.",
            "Dry cough and nasal congestion keeping me awake at night, no shortness of breath.",
        ]),
        ("rv_3", "systemic_no_rash", ["fever", "sore_throat"], [
            "Painful sore throat when swallowing, swollen neck glands, and fever without a cough.",
            "Sudden fever, headache, muscle aches, and fatigue like seasonal influenza.",
        ]),
        ("rv_4", "systemic_no_rash", ["cough_cold_eyes", "fever"], [
            "Chest congestion, productive cough, and low fever for three days.",
            "Common cold symptoms with sinus pressure and watery eyes.",
        ]),
    ],
    "gi_stomach_upset": [
        ("gi_1", "systemic_no_rash", ["stomach_nausea"], [
            "Stomach cramps, loose watery stools, and mild nausea after eating outside food yesterday.",
            "Nausea, vomiting twice, and mild abdominal cramping since last night.",
        ]),
        ("gi_2", "systemic_no_rash", ["stomach_nausea"], [
            "Burning heartburn and acid reflux in my upper stomach after spicy meals.",
            "Bloating, indigestion, and sour burps after dinner.",
        ]),
        ("gi_3", "systemic_no_rash", ["stomach_nausea", "fever"], [
            "Acute diarrhea and upset stomach with mild dehydration and low-grade fever.",
            "Stomach flu with nausea, poor appetite, and loose motions for one day.",
        ]),
        ("gi_4", "systemic_no_rash", ["stomach_nausea"], [
            "Constipation and mild lower belly discomfort for four days.",
            "Acidic stomach pain and nausea in the morning, looking for safe OTC antacid or ORS advice.",
        ]),
    ],
    "headache_migraine": [
        ("hm_1", "face_head", ["headache_pain"], [
            "Throbbing one-sided headache with nausea and sensitivity to bright lights and sound.",
            "Migraine aura with zigzag lines in vision followed by pounding headache.",
        ]),
        ("hm_2", "face_head", ["headache_pain"], [
            "Tight band-like dull headache across my forehead and back of neck after long screen hours.",
            "Tension headache and stiff shoulders at the end of a stressful workday.",
        ]),
        ("hm_3", "face_head", ["headache_pain"], [
            "Sinus pressure headache around my cheekbones and forehead that worsens when bending forward.",
            "Recurring moderate headache, asking which OTC pain reliever is safe with stomach sensitivity.",
        ]),
        ("hm_4", "face_head", ["headache_pain"], [
            "Pounding headache behind one eye for the past 6 hours without fever or neck stiffness.",
            "Dull throbbing head pain and eye strain after dehydration.",
        ]),
    ],
    "musculoskeletal_sprain": [
        ("mk_1", "arms_legs", ["joint_muscle_pain", "swelling"], [
            "Rolled my ankle stepping off a curb, mild swelling and soreness when walking.",
            "Sore pulled hamstring muscle in my thigh after sprinting without warming up.",
        ]),
        ("mk_2", "trunk", ["joint_muscle_pain"], [
            "Stiff aching lower back muscle strain after lifting heavy boxes.",
            "Sore neck and upper shoulder muscle spasm from sleeping awkwardly.",
        ]),
        ("mk_3", "arms_legs", ["joint_muscle_pain", "swelling"], [
            "Wrist sprain soreness after catching myself during a slip, can still move fingers normally.",
            "Aching knee pain after hiking downhill.",
        ]),
        ("mk_4", "hands_feet", ["joint_muscle_pain"], [
            "Soreness in my thumb and wrist joints from repetitive typing.",
            "General post-workout muscle soreness in calves and shoulders.",
        ]),
    ],
}

# Extra phrasing variations to expand curated scenarios cleanly without cross-split leakage
PREFIXES = [
    "",
    "Since yesterday, ",
    "For the past few days, ",
    "Need advice: ",
    "Can you check these symptoms? ",
]
SUFFIXES = [
    "",
    " What should I do?",
    " Is there safe OTC care?",
    " Should I see a doctor?",
]


def dermacon_row_to_sample(row: pd.Series) -> dict:
    raw_descs = [d.strip() for d in str(row["descriptors"]).split(",") if d.strip()]
    phrases: list[str] = []
    chips: set[str] = set()
    for d in raw_descs:
        mapped = DESCRIPTOR_TO_PHRASE.get(d)
        if mapped:
            phrases.append(mapped[0])
            chips.add(mapped[1])
        else:
            phrases.append(d.lower())

    bp_code, bp_phrase = simplify_body_part(str(row["body_part"]))
    label = str(row["label"])

    # Add clinically realistic symptom context aligned to descriptors (never using raw_label!)
    if "itch" not in " ".join(phrases) and ("Scale" in raw_descs or "Wheal" in raw_descs or "Burrow" in raw_descs or "Excoriation" in raw_descs):
        chips.add("itchy")
    if label == "fungal_ringworm" and "Plaque" in raw_descs and "Scale" in raw_descs:
        phrases.append("with a scaly raised border")
        chips.add("ring_border")
    if label == "scabies_parasitic" and ("Burrow" in raw_descs or "Excoriation" in raw_descs):
        phrases.append("that itches intensely at night")
        chips.add("intense_night_itch")

    desc_str = ", ".join(dict.fromkeys(phrases)) if phrases else "skin changes"
    text = f"I have {desc_str} {bp_phrase}."

    return {
        "text": text,
        "chips": "|".join(sorted(chips)),
        "body_part": bp_code,
        "label": label,
        "split": str(row["split"]),
        "source": "dermacon_metadata",
        "group_id": str(row["subject_id"]),
    }


def build_curated_samples(rng: random.Random) -> list[dict]:
    records: list[dict] = []
    for label, scenarios in CURATED_SCENARIOS.items():
        # Deterministically assign 4 template groups: [0, 1] -> train, [2] -> val, [3] -> test
        # (So val and test test unseen symptom phrasings!)
        for idx, (gid, bp, chips, sentences) in enumerate(scenarios):
            if idx <= 1:
                split = "train"
            elif idx == 2:
                split = "val"
            else:
                split = "test"

            chip_str = "|".join(sorted(set(chips)))
            for sent in sentences:
                if split == "train":
                    # Expand train phrasing mildly for robust TF-IDF coverage
                    for p_idx in range(4):
                        pref = PREFIXES[(p_idx + len(sent)) % len(PREFIXES)]
                        suff = SUFFIXES[(p_idx + idx) % len(SUFFIXES)]
                        body_sent = sent[0].lower() + sent[1:] if pref else sent
                        text = f"{pref}{body_sent}{suff}".strip()
                        records.append(
                            {
                                "text": text,
                                "chips": chip_str,
                                "body_part": bp,
                                "label": label,
                                "split": split,
                                "source": "curated_triage",
                                "group_id": f"{label}_{gid}",
                            }
                        )
                else:
                    # Keep val/test clean and uninflated
                    records.append(
                        {
                            "text": sent,
                            "chips": chip_str,
                            "body_part": bp,
                            "label": label,
                            "split": split,
                            "source": "curated_triage",
                            "group_id": f"{label}_{gid}",
                        }
                    )
                    # Add 1 chip-dropped natural variant in val/test so model works even if user only types text
                    records.append(
                        {
                            "text": sent,
                            "chips": "",
                            "body_part": bp,
                            "label": label,
                            "split": split,
                            "source": "curated_triage_textonly",
                            "group_id": f"{label}_{gid}_textonly",
                        }
                    )
    rng.shuffle(records)
    return records


def main() -> None:
    PROCESSED_ROOT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    m2 = pd.read_csv(MODE2_MANIFEST, keep_default_na=False)
    dc = m2[m2["source"] == "dermacon_in"].copy()
    # Deduplicate per (subject_id, label, descriptors, body_part) so repeated photos of the same patient lesion
    # do not artificially inflate duplicate text rows across splits.
    dc = dc.drop_duplicates(subset=["subject_id", "label", "descriptors", "body_part"]).reset_index(drop=True)

    dermacon_records = [dermacon_row_to_sample(row) for _, row in dc.iterrows()]
    # Cap ultra-dominant dermacon train classes so TF-IDF / linear weights stay balanced
    train_cap = 350
    capped_dc: list[dict] = []
    train_counts: Counter = Counter()
    rng.shuffle(dermacon_records)
    for rec in dermacon_records:
        if rec["split"] == "train":
            if train_counts[rec["label"]] >= train_cap:
                continue
            train_counts[rec["label"]] += 1
        capped_dc.append(rec)

    curated_records = build_curated_samples(rng)
    all_records = capped_dc + curated_records

    label_to_id = {lbl: idx for idx, lbl in enumerate(MODE1_CLASSES)}
    id_to_label = {str(idx): lbl for idx, lbl in enumerate(MODE1_CLASSES)}

    df_out = pd.DataFrame(all_records)
    df_out = df_out[df_out["label"].isin(label_to_id)].reset_index(drop=True)
    df_out["label_id"] = df_out["label"].map(label_to_id)

    manifest_csv = PROCESSED_ROOT / "mode1_symptom_dataset.csv"
    df_out.to_csv(manifest_csv, index=False)

    label_map = {
        "num_classes": len(MODE1_CLASSES),
        "id_to_label": id_to_label,
        "label_to_id": label_to_id,
    }
    with open(PROCESSED_ROOT / "mode1_label_map.json", "w", encoding="utf-8") as f:
        json.dump(label_map, f, indent=2)

    # Leakage verification across group_id
    splits_by_gid: dict[str, set[str]] = {}
    for _, r in df_out.iterrows():
        splits_by_gid.setdefault(r["group_id"], set()).add(r["split"])
    leak_groups = sum(1 for s in splits_by_gid.values() if len(s) > 1)

    class_split_counts = {}
    for lbl in MODE1_CLASSES:
        sub = df_out[df_out["label"] == lbl]
        class_split_counts[lbl] = {
            "total": int(len(sub)),
            "train": int((sub["split"] == "train").sum()),
            "val": int((sub["split"] == "val").sum()),
            "test": int((sub["split"] == "test").sum()),
        }

    stats = {
        "total_rows": int(len(df_out)),
        "split_totals": {s: int((df_out["split"] == s).sum()) for s in ("train", "val", "test")},
        "source_totals": {s: int((df_out["source"] == s).sum()) for s in sorted(df_out["source"].unique())},
        "group_leakage_count": int(leak_groups),
        "class_split_counts": class_split_counts,
    }
    with open(PROCESSED_ROOT / "mode1_stats.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)

    print("Mode 1 symptom dataset created:")
    print(json.dumps({"total_rows": stats["total_rows"], "split_totals": stats["split_totals"], "group_leakage_count": leak_groups}, indent=2))


if __name__ == "__main__":
    main()
