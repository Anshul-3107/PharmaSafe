"""Gretel symptom_to_diagnosis (Apache-2.0), experimental text-only supplement.

Source https://huggingface.co/datasets/gretelai/symptom_to_diagnosis
The filters check for usable text, not clinical correctness.
"""
import re

import pandas as pd

from ml.mode1.screen_gretel import MAP, SOURCE, read_source, screen
from ml.mode1.train_v2 import keys


ANCHORS = {
    "chicken pox": r"rash|blister|spots?|bumps?|pimples?",
    "impetigo": r"blister\w*|pus|crust\w*|ooz\w*|fluid|yellow\w*|sores?|scabs?",
    "psoriasis": r"scal\w*|flak\w*|nails?|patch\w*|peel\w*",
    "common cold": r"throat|cough\w*|sneez\w*|nose|nasal",
    "migraine": r"headache\w*|head",
}
DISCLOSURE = r"\b(?:a (?:really |bad |nasty )*cold|this cold|cough and cold|chicken\s*pox|psoriasis|impetigo|common cold|migraines?)\b"


def prepare(train, val, test, names):
    external = read_source(SOURCE / "train.jsonl")
    held = read_source(SOURCE / "test.jsonl")
    if (len(external), len(held)) != (853, 212):
        raise ValueError("Unexpected Gretel dataset size")
    original = pd.concat([train, val, test], ignore_index=True)
    pool = screen(external, held, original)
    flags = pool["flags"].copy()
    for i, row in pool.iterrows():
        if flags.at[i]:
            continue
        if re.search(DISCLOSURE, row.text, re.I):
            flags.at[i] = "diagnosis_in_text"
        elif not re.search(r"\b(?:" + ANCHORS[row.diagnosis] + r")\b", row.text, re.I):
            flags.at[i] = "insufficient_context"
    pool["flags"] = flags
    pool.to_json(SOURCE / "v3_screening.jsonl", lines=True, orient="records")
    extra = pool.loc[flags.eq("")].copy()
    if extra.empty or keys(extra).duplicated().any() or keys(extra).isin(keys(original)).any():
        raise ValueError("Empty or overlapping supplemental data")
    # Use the original Gretel test split for reporting only, never selection.
    held = held.loc[held.diagnosis.isin(MAP)].copy()
    held["label"] = held.diagnosis.map(MAP)
    for part in (extra, held):
        part["label_id"] = part.label.map(names.index)
        part["chips"] = ""
        part["body_part"] = "unspecified"
        part["source"] = "gretel"
    if keys(held).isin(keys(pd.concat([original, extra]))).any():
        raise ValueError("Overlapping held-out text")
    summary = {"accepted": extra.diagnosis.value_counts().to_dict(),
               "excluded": flags[flags.ne("")].value_counts().to_dict(),
               "reserved": len(held)}
    return extra, held, summary
