"""Screen local Gretel JSONL files for review. No downloads or model fitting."""
from collections import Counter
import json
from pathlib import Path
import re

import pandas as pd
from sklearn.feature_extraction.text import HashingVectorizer

from ml.mode1.train_v2 import DATA, LABELS, ROOT, keys

SOURCE = ROOT / "datasets" / "gretel_symptoms"
# Candidate mappings only. Never turn generic allergy into an emergency label.
MAP = {
    "chicken pox": "chickenpox",
    "psoriasis": "psoriasis_lichen",
    "impetigo": "bacterial_skin_infection",
    "common cold": "respiratory_viral_flu",
    "migraine": "headache_migraine",
}


def read_source(path):
    rows = []
    with Path(path).open(encoding="utf-8-sig") as source:
        for i, line in enumerate(source, 1):
            item = json.loads(line)
            text, label = item["input_text"], item["output_text"]
            if not isinstance(text, str) or not text.strip() or not isinstance(label, str):
                raise ValueError(f"Invalid record in {path.name} row {i}")
            rows.append({"text": text.strip(), "diagnosis": label.strip().casefold(),
                         "group_id": f"gretel_{path.stem}_{i}"})
    if not rows:
        raise ValueError(f"Empty file {path.name}")
    return pd.DataFrame(rows)


def screen(train, held_out, original):
    reference = pd.concat([original, held_out], ignore_index=True)
    candidates = train[train.diagnosis.isin(MAP)].copy().reset_index(drop=True)
    if candidates.empty:
        raise ValueError("No matching diagnoses. Check source and label format.")
    candidates["label"] = candidates.diagnosis.map(MAP)
    # Stateless hashing avoids fitting a vocabulary on any evaluation data.
    encoder = HashingVectorizer(analyzer="char_wb", ngram_range=(3, 5),
                                alternate_sign=False, n_features=2**19)
    phrases = keys(candidates)
    vectors = encoder.transform(phrases)
    ref_keys = keys(reference)
    nearest = (vectors @ encoder.transform(ref_keys).T).max(axis=1).toarray().ravel()
    internal = vectors @ vectors.T
    internal.setdiag(0)
    repeats = internal.max(axis=1).toarray().ravel()
    flags = []
    for i, phrase in enumerate(phrases):
        reasons = []
        if not phrase:
            reasons.append("empty")
        if nearest[i] >= .90 or repeats[i] >= .90:
            reasons.append("possible_duplicate")
        if re.search(r"\b(?:chicken\s*pox|psoriasis|impetigo|common cold|migraines?)\b", phrase):
            reasons.append("diagnosis_in_text")
        flags.append(",".join(reasons))
    candidates["flags"] = flags
    return candidates


def main():
    train = read_source(SOURCE / "train.jsonl")
    test = read_source(SOURCE / "test.jsonl")
    if (len(train), len(test)) != (853, 212):
        raise ValueError("Unexpected release size. Check both source files before use.")
    labels = json.loads(LABELS.read_text(encoding="utf-8"))["label_to_id"]
    if not set(MAP.values()).issubset(labels):
        raise ValueError("Unknown PharmaSafe class")
    candidates = screen(train, test, pd.read_csv(DATA, keep_default_na=False))
    print("Matching train examples:", dict(Counter(candidates.diagnosis)))
    print("Flags:", dict(Counter(candidates["flags"].replace("", "needs_review"))))
    print("Reserved test rows:", int(test.diagnosis.isin(MAP).sum()))
    output = SOURCE / "candidates.jsonl"
    candidates.to_json(output, orient="records", lines=True, force_ascii=False)
    print("Training candidates for review:", output)


if __name__ == "__main__":
    main()
