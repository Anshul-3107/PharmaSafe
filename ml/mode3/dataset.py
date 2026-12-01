"""
PyTorch Dataset, skincare-safe transforms, masked multi-label loading, and
pos_weight / sampler helpers for Mode 3 (Skincare & Face Analysis, 9 traits).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from PIL import Image, ImageOps
from torch.utils.data import Dataset, WeightedRandomSampler
from torchvision import transforms

IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)


def build_transforms(img_size: int = 288) -> tuple[transforms.Compose, transforms.Compose]:
    # Faces stay upright (no vertical flip) and color jitter is kept subtle
    # so redness, hyperpigmentation, and shine cues remain accurate.
    train_tf = transforms.Compose(
        [
            transforms.RandomResizedCrop(img_size, scale=(0.75, 1.0), ratio=(0.88, 1.12)),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.RandomRotation(degrees=12),
            transforms.ColorJitter(brightness=0.12, contrast=0.12, saturation=0.06, hue=0.01),
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
            transforms.RandomErasing(p=0.15, scale=(0.02, 0.08)),
        ]
    )

    eval_resize = int(round(img_size * 1.12))
    eval_tf = transforms.Compose(
        [
            transforms.Resize(eval_resize),
            transforms.CenterCrop(img_size),
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
        ]
    )
    return train_tf, eval_tf


class Mode3SkincareDataset(Dataset):
    def __init__(
        self,
        df: pd.DataFrame,
        traits: list[str],
        transform: transforms.Compose,
    ) -> None:
        self.df = df.reset_index(drop=True)
        self.paths = self.df["image_path"].tolist()
        self.traits = traits
        self.labels = self.df[[f"label_{t}" for t in traits]].to_numpy(dtype=np.float32)
        self.masks = self.df[[f"mask_{t}" for t in traits]].to_numpy(dtype=np.float32)
        self.transform = transform

    def __len__(self) -> int:
        return len(self.paths)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        path = self.paths[idx]
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            img_tensor = self.transform(im)
        return (
            img_tensor,
            torch.from_numpy(self.labels[idx]),
            torch.from_numpy(self.masks[idx]),
        )


def load_mode3_splits(
    manifest_path: Path,
    label_map_path: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list[str]]:
    df = pd.read_csv(manifest_path, keep_default_na=False)
    with open(label_map_path, encoding="utf-8") as f:
        label_map = json.load(f)
    traits = list(label_map["traits"])

    train_df = df[df["split"] == "train"].reset_index(drop=True)
    val_df = df[df["split"] == "val"].reset_index(drop=True)
    test_df = df[df["split"] == "test"].reset_index(drop=True)
    return train_df, val_df, test_df, traits


def build_multilabel_imbalance_helpers(
    train_df: pd.DataFrame,
    traits: list[str],
    sampler_power: float = 0.35,
    pos_weight_max: float = 6.0,
) -> tuple[WeightedRandomSampler, torch.Tensor]:
    """
    Computes:
      1) Per-trait damped pos_weight = clip(sqrt(neg / pos), 1.0, pos_weight_max)
         evaluated strictly over mask == 1 rows.
      2) Mild WeightedRandomSampler based on each sample's rarest positive trait
         so rare traits (e.g. dark_circles) get steady exposure without overfitting.
    """
    labels = train_df[[f"label_{t}" for t in traits]].to_numpy(dtype=np.float32)
    masks = train_df[[f"mask_{t}" for t in traits]].to_numpy(dtype=np.float32)

    pos_counts = ((labels == 1.0) & (masks == 1.0)).sum(axis=0).astype(np.float64)
    neg_counts = ((labels == 0.0) & (masks == 1.0)).sum(axis=0).astype(np.float64)

    raw_ratio = neg_counts / np.maximum(pos_counts, 1.0)
    damped_pw = np.clip(np.sqrt(raw_ratio), 1.0, pos_weight_max)
    pos_weight = torch.as_tensor(damped_pw, dtype=torch.float32)

    trait_rarity = 1.0 / np.power(np.maximum(pos_counts, 1.0), sampler_power)
    median_w = float(np.median(trait_rarity))
    sample_weights = np.full(len(train_df), median_w, dtype=np.float64)
    for i in range(len(train_df)):
        pos_idx = np.where((labels[i] == 1.0) & (masks[i] == 1.0))[0]
        if len(pos_idx) > 0:
            sample_weights[i] = float(np.max(trait_rarity[pos_idx]))

    sampler = WeightedRandomSampler(
        weights=torch.as_tensor(sample_weights, dtype=torch.double),
        num_samples=len(train_df),
        replacement=True,
    )
    return sampler, pos_weight
