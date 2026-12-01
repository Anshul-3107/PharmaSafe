"""
PyTorch Dataset, transforms, and imbalance-handling helpers for Mode 2
(Medical Skin & Wound Care, 17 classes) — v2 with stronger anti-overfitting augmentations.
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


def build_transforms(img_size: int = 320) -> tuple[transforms.Compose, transforms.Compose]:
    train_tf = transforms.Compose(
        [
            transforms.RandomResizedCrop(img_size, scale=(0.55, 1.0), ratio=(0.80, 1.25)),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.RandomVerticalFlip(p=0.25),
            transforms.RandomAffine(degrees=25, translate=(0.08, 0.08), scale=(0.90, 1.10), shear=8),
            transforms.RandomPerspective(distortion_scale=0.12, p=0.25),
            # Mild hue jitter so erythema/redness and pigmentation hues stay clinically realistic,
            # with stronger brightness/contrast/saturation jitter for phone camera variance.
            transforms.ColorJitter(brightness=0.22, contrast=0.22, saturation=0.18, hue=0.025),
            transforms.RandomAutocontrast(p=0.15),
            transforms.RandomApply([transforms.GaussianBlur(kernel_size=3, sigma=(0.1, 1.2))], p=0.20),
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
            transforms.RandomErasing(p=0.30, scale=(0.02, 0.16), ratio=(0.3, 3.3), value="random"),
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


class Mode2SkinDataset(Dataset):
    def __init__(self, df: pd.DataFrame, transform: transforms.Compose) -> None:
        self.df = df.reset_index(drop=True)
        self.paths = self.df["image_path"].tolist()
        self.labels = self.df["label_id"].astype(int).tolist()
        self.transform = transform

    def __len__(self) -> int:
        return len(self.paths)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, int]:
        path = self.paths[idx]
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            img_tensor = self.transform(im)
        return img_tensor, self.labels[idx]


def load_mode2_splits(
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


def build_imbalance_helpers(
    train_df: pd.DataFrame,
    num_classes: int,
    sampler_power: float = 0.40,
    loss_weight_power: float = 0.25,
) -> tuple[WeightedRandomSampler, torch.Tensor]:
    """
    Returns:
      - WeightedRandomSampler (damped 1 / count^0.40 so rare classes get strong
        coverage without excessively repeating tiny classes every epoch)
      - Mild damped class weights for CrossEntropyLoss (mean-normalized, clamped to [0.6, 2.4])
    """
    labels = train_df["label_id"].astype(int).to_numpy()
    counts = np.bincount(labels, minlength=num_classes).astype(np.float64)
    counts = np.maximum(counts, 1.0)

    # Sampler weights
    cls_sampler_w = 1.0 / np.power(counts, sampler_power)
    sample_weights = torch.as_tensor(cls_sampler_w[labels], dtype=torch.double)
    sampler = WeightedRandomSampler(
        weights=sample_weights,
        num_samples=len(labels),
        replacement=True,
    )

    # Loss class weights (mild, to avoid double-overweighting alongside sampler)
    cls_loss_w = 1.0 / np.power(counts, loss_weight_power)
    cls_loss_w = cls_loss_w / cls_loss_w.mean()
    cls_loss_w = np.clip(cls_loss_w, 0.6, 2.4)
    loss_weights = torch.as_tensor(cls_loss_w, dtype=torch.float32)

    return sampler, loss_weights
