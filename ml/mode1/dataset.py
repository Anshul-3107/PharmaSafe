"""
Dataset loading and feature formatting helpers for PharmaSafe Mode 1
(Symptom Triage — 22 classes).
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def format_meta_tokens(chips: str | list[str] | None, body_part: str | None) -> str:
    tokens: list[str] = []
    if isinstance(chips, str):
        raw_chips = [c.strip().lower() for c in chips.split("|") if c.strip()]
    elif chips:
        raw_chips = [str(c).strip().lower() for c in chips if str(c).strip()]
    else:
        raw_chips = []

    for c in raw_chips:
        tokens.append(f"chip_{c}")

    bp = (body_part or "unspecified").strip().lower() or "unspecified"
    tokens.extend(f"body_{part.strip()}" for part in bp.split(",") if part.strip())
    return " ".join(tokens)


def build_feature_frame(df: pd.DataFrame) -> pd.DataFrame:
    texts = df["text"].fillna("").astype(str).str.strip()
    meta_tokens = [
        format_meta_tokens(c, bp)
        for c, bp in zip(df["chips"].fillna(""), df["body_part"].fillna("unspecified"))
    ]
    return pd.DataFrame({"text": texts.tolist(), "meta_tokens": meta_tokens})


def build_single_feature_frame(
    text: str,
    chips: list[str] | None = None,
    body_part: str | None = None,
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "text": [str(text or "").strip()],
            "meta_tokens": [format_meta_tokens(chips, body_part)],
        }
    )


def load_mode1_splits(
    manifest_path: Path,
    label_map_path: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    df = pd.read_csv(manifest_path, keep_default_na=False)
    with open(label_map_path, encoding="utf-8") as f:
        label_map = json.load(f)

    train_df = df[df["split"] == "train"].reset_index(drop=True)
    val_df = df[df["split"] == "val"].reset_index(drop=True)
    test_df = df[df["split"] == "test"].reset_index(drop=True)
    return train_df, val_df, test_df, label_map
