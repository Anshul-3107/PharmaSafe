"""
Training, per-trait threshold tuning, masked evaluation, and TorchScript export script for
PharmaSafe Mode 3 (Skincare & Face Analysis — EfficientNetV2-S, 9 multi-label traits).

Tuned for NVIDIA RTX 3050 Laptop GPU (4 GB VRAM) using FP16 AMP + gradient accumulation.

Example terminal command:
  python D:/PharmaSafe/ml/mode3/train_mode3.py
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from torch.utils.data import DataLoader
from tqdm import tqdm

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from dataset import (
    Mode3SkincareDataset,
    build_multilabel_imbalance_helpers,
    build_transforms,
    load_mode3_splits,
)
from model import build_mode3_model, set_backbone_trainable

PROJECT_ROOT = Path(r"D:\PharmaSafe")
DEFAULT_MANIFEST = PROJECT_ROOT / "data" / "processed" / "mode3_manifest.csv"
DEFAULT_LABEL_MAP = PROJECT_ROOT / "data" / "processed" / "mode3_label_map.json"
DEFAULT_OUT_DIR = PROJECT_ROOT / "artifacts" / "mode3_efficientnet_v2_s"


def seed_everything(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def masked_bce_loss(
    logits: torch.Tensor,
    targets: torch.Tensor,
    masks: torch.Tensor,
    pos_weight: torch.Tensor,
    label_smoothing: float = 0.02,
) -> torch.Tensor:
    if label_smoothing > 0.0:
        smooth_targets = targets * (1.0 - label_smoothing) + 0.5 * label_smoothing
    else:
        smooth_targets = targets
    loss_mat = F.binary_cross_entropy_with_logits(
        logits,
        smooth_targets,
        pos_weight=pos_weight,
        reduction="none",
    )
    masked = loss_mat * masks
    return masked.sum() / masks.sum().clamp(min=1.0)


def train_one_epoch(
    model: nn.Module,
    loader: DataLoader,
    pos_weight: torch.Tensor,
    optimizer: torch.optim.Optimizer,
    scaler: torch.amp.GradScaler,
    device: torch.device,
    grad_accum: int,
    use_amp: bool,
    label_smoothing: float,
    epoch: int,
    total_epochs: int,
) -> float:
    model.train()
    running_loss = 0.0
    total_weight = 0.0

    optimizer.zero_grad(set_to_none=True)
    pbar = tqdm(loader, desc=f"Epoch {epoch}/{total_epochs} [Train]", leave=False)

    for step, (images, targets, masks) in enumerate(pbar):
        images = images.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)
        masks = masks.to(device, non_blocking=True)

        with torch.amp.autocast("cuda", enabled=use_amp):
            logits = model(images)
            loss = masked_bce_loss(logits, targets, masks, pos_weight, label_smoothing=label_smoothing) / grad_accum

        scaler.scale(loss).backward()

        if (step + 1) % grad_accum == 0 or (step + 1) == len(loader):
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            scaler.step(optimizer)
            scaler.update()
            optimizer.zero_grad(set_to_none=True)

        bs = images.size(0)
        running_loss += float(loss.item()) * grad_accum * bs
        total_weight += bs
        pbar.set_postfix(loss=f"{running_loss / max(1.0, total_weight):.4f}")

    return running_loss / max(1.0, total_weight)


@torch.no_grad()
def collect_outputs(
    model: nn.Module,
    loader: DataLoader,
    pos_weight: torch.Tensor,
    device: torch.device,
    use_amp: bool,
    desc: str = "Eval",
) -> tuple[float, np.ndarray, np.ndarray, np.ndarray]:
    model.eval()
    running_loss = 0.0
    total_n = 0
    all_probs = []
    all_targets = []
    all_masks = []

    for images, targets, masks in tqdm(loader, desc=desc, leave=False):
        images = images.to(device, non_blocking=True)
        targets_dev = targets.to(device, non_blocking=True)
        masks_dev = masks.to(device, non_blocking=True)

        with torch.amp.autocast("cuda", enabled=use_amp):
            logits = model(images)
            loss = masked_bce_loss(logits, targets_dev, masks_dev, pos_weight, label_smoothing=0.0)

        bs = images.size(0)
        running_loss += float(loss.item()) * bs
        total_n += bs
        all_probs.append(torch.sigmoid(logits.float()).cpu().numpy())
        all_targets.append(targets.numpy())
        all_masks.append(masks.numpy())

    return (
        running_loss / max(1, total_n),
        np.concatenate(all_probs, axis=0),
        np.concatenate(all_targets, axis=0),
        np.concatenate(all_masks, axis=0),
    )


def compute_masked_metrics(
    probs: np.ndarray,
    targets: np.ndarray,
    masks: np.ndarray,
    traits: list[str],
    thresholds: list[float] | None = None,
) -> dict:
    if thresholds is None:
        thresholds = [0.5] * len(traits)

    aucs = []
    aps = []
    f1s = []
    per_trait: dict[str, dict] = {}

    for idx, trait in enumerate(traits):
        known = masks[:, idx] == 1.0
        y_true = targets[known, idx].astype(int)
        y_prob = probs[known, idx]
        thr = float(thresholds[idx])
        y_pred = (y_prob >= thr).astype(int)

        if len(np.unique(y_true)) > 1:
            auc = float(roc_auc_score(y_true, y_prob))
            ap = float(average_precision_score(y_true, y_prob))
        else:
            auc = float("nan")
            ap = float("nan")

        prec = float(precision_score(y_true, y_pred, zero_division=0))
        rec = float(recall_score(y_true, y_pred, zero_division=0))
        f1 = float(f1_score(y_true, y_pred, zero_division=0))

        if not np.isnan(auc):
            aucs.append(auc)
        if not np.isnan(ap):
            aps.append(ap)
        f1s.append(f1)

        per_trait[trait] = {
            "threshold": round(thr, 2),
            "known_count": int(known.sum()),
            "pos_count": int(y_true.sum()),
            "roc_auc": round(auc, 4) if not np.isnan(auc) else None,
            "pr_auc": round(ap, 4) if not np.isnan(ap) else None,
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
        }

    return {
        "macro_roc_auc": round(float(np.mean(aucs)), 4) if aucs else 0.0,
        "macro_pr_auc": round(float(np.mean(aps)), 4) if aps else 0.0,
        "macro_f1": round(float(np.mean(f1s)), 4),
        "per_trait": per_trait,
    }


def tune_thresholds_on_val(
    val_probs: np.ndarray,
    val_targets: np.ndarray,
    val_masks: np.ndarray,
    traits: list[str],
) -> dict[str, float]:
    grid = np.arange(0.15, 0.86, 0.05)
    best_thresholds: dict[str, float] = {}
    for idx, trait in enumerate(traits):
        known = val_masks[:, idx] == 1.0
        y_true = val_targets[known, idx].astype(int)
        y_prob = val_probs[known, idx]
        best_thr = 0.5
        best_f1 = -1.0
        for thr in grid:
            f1 = f1_score(y_true, (y_prob >= thr).astype(int), zero_division=0)
            if f1 > best_f1:
                best_f1 = f1
                best_thr = float(round(float(thr), 2))
        best_thresholds[trait] = best_thr
    return best_thresholds


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train PharmaSafe Mode 3 EfficientNetV2-S multi-label model.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--label-map", type=Path, default=DEFAULT_LABEL_MAP)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--img-size", type=int, default=288)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--grad-accum", type=int, default=2)
    parser.add_argument("--epochs", type=int, default=22)
    parser.add_argument("--freeze-epochs", type=int, default=2)
    parser.add_argument("--head-lr", type=float, default=1e-3)
    parser.add_argument("--backbone-lr", type=float, default=1.5e-4)
    parser.add_argument("--weight-decay", type=float, default=2e-2)
    parser.add_argument("--label-smoothing", type=float, default=0.02)
    parser.add_argument("--dropout", type=float, default=0.3)
    parser.add_argument("--patience", type=int, default=6)
    parser.add_argument("--num-workers", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    seed_everything(args.seed)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_amp = device.type == "cuda"
    if use_amp:
        torch.backends.cudnn.benchmark = True

    print(f"Device: {device}" + (f" ({torch.cuda.get_device_name(0)})" if use_amp else ""))
    print(f"Config: img_size={args.img_size}, batch_size={args.batch_size}, grad_accum={args.grad_accum}, epochs={args.epochs}")

    train_df, val_df, test_df, traits = load_mode3_splits(args.manifest, args.label_map)
    num_traits = len(traits)
    print(f"Loaded Mode 3 splits -> train={len(train_df)}, val={len(val_df)}, test={len(test_df)}, traits={num_traits}")

    train_tf, eval_tf = build_transforms(args.img_size)
    train_ds = Mode3SkincareDataset(train_df, traits=traits, transform=train_tf)
    val_ds = Mode3SkincareDataset(val_df, traits=traits, transform=eval_tf)
    test_ds = Mode3SkincareDataset(test_df, traits=traits, transform=eval_tf)

    sampler, pos_weight = build_multilabel_imbalance_helpers(train_df, traits=traits)
    print("Per-trait damped pos_weight:", {t: round(float(w), 2) for t, w in zip(traits, pos_weight)})
    pos_weight = pos_weight.to(device)

    loader_kwargs = {
        "num_workers": args.num_workers,
        "pin_memory": use_amp,
        "persistent_workers": args.num_workers > 0,
    }
    train_loader = DataLoader(train_ds, batch_size=args.batch_size, sampler=sampler, drop_last=False, **loader_kwargs)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size * 2, shuffle=False, **loader_kwargs)
    test_loader = DataLoader(test_ds, batch_size=args.batch_size * 2, shuffle=False, **loader_kwargs)

    model = build_mode3_model(num_traits=num_traits, pretrained=True, dropout=args.dropout).to(device)
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    set_backbone_trainable(model, trainable=(args.freeze_epochs == 0))
    if args.freeze_epochs > 0:
        optimizer = torch.optim.AdamW(model.classifier.parameters(), lr=args.head_lr, weight_decay=args.weight_decay)
        scheduler = None
    else:
        optimizer = torch.optim.AdamW(
            [
                {"params": model.features.parameters(), "lr": args.backbone_lr},
                {"params": model.classifier.parameters(), "lr": args.backbone_lr * 4.0},
            ],
            weight_decay=args.weight_decay,
        )
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(1, args.epochs), eta_min=1e-6)

    best_val_auc = -1.0
    best_epoch = 0
    epochs_without_improve = 0
    history = []
    best_ckpt_path = args.output_dir / "best_mode3_efficientnet_v2_s.pt"
    last_ckpt_path = args.output_dir / "last_mode3_efficientnet_v2_s.pt"

    start_time = time.time()
    for epoch in range(1, args.epochs + 1):
        if args.freeze_epochs > 0 and epoch == args.freeze_epochs + 1:
            print(f"\n[Epoch {epoch}] Unfreezing EfficientNetV2-S backbone for full fine-tuning...")
            set_backbone_trainable(model, trainable=True)
            optimizer = torch.optim.AdamW(
                [
                    {"params": model.features.parameters(), "lr": args.backbone_lr},
                    {"params": model.classifier.parameters(), "lr": args.backbone_lr * 4.0},
                ],
                weight_decay=args.weight_decay,
            )
            remaining = max(1, args.epochs - args.freeze_epochs)
            scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=remaining, eta_min=1e-6)
            epochs_without_improve = 0

        tr_loss = train_one_epoch(
            model=model,
            loader=train_loader,
            pos_weight=pos_weight,
            optimizer=optimizer,
            scaler=scaler,
            device=device,
            grad_accum=args.grad_accum,
            use_amp=use_amp,
            label_smoothing=args.label_smoothing,
            epoch=epoch,
            total_epochs=args.epochs,
        )
        if scheduler is not None:
            scheduler.step()

        val_loss, val_probs, val_targets, val_masks = collect_outputs(
            model=model,
            loader=val_loader,
            pos_weight=pos_weight,
            device=device,
            use_amp=use_amp,
            desc=f"Epoch {epoch}/{args.epochs} [Val]",
        )
        val_metrics = compute_masked_metrics(val_probs, val_targets, val_masks, traits)
        val_auc = val_metrics["macro_roc_auc"]
        val_f1 = val_metrics["macro_f1"]

        row = {
            "epoch": epoch,
            "train_loss": round(tr_loss, 4),
            "val_loss": round(val_loss, 4),
            "val_macro_roc_auc": val_auc,
            "val_macro_pr_auc": val_metrics["macro_pr_auc"],
            "val_macro_f1_at_0.5": val_f1,
        }
        history.append(row)
        print(
            f"Epoch {epoch:02d}/{args.epochs} | "
            f"train_loss={tr_loss:.4f} | "
            f"val_loss={val_loss:.4f} val_macro_auc={val_auc:.4f} "
            f"val_pr_auc={val_metrics['macro_pr_auc']:.4f} val_f1@0.5={val_f1:.4f}"
        )

        ckpt_payload = {
            "epoch": epoch,
            "model_state_dict": model.state_dict(),
            "val_macro_roc_auc": val_auc,
            "val_macro_f1_at_0.5": val_f1,
            "img_size": args.img_size,
            "num_traits": num_traits,
            "traits": traits,
            "dropout": args.dropout,
        }
        torch.save(ckpt_payload, last_ckpt_path)

        if val_auc > best_val_auc:
            best_val_auc = val_auc
            best_epoch = epoch
            epochs_without_improve = 0
            torch.save(ckpt_payload, best_ckpt_path)
            print(f"  -> Saved new best checkpoint (val_macro_auc={best_val_auc:.4f})")
        elif epoch > args.freeze_epochs:
            epochs_without_improve += 1
            if epochs_without_improve >= args.patience:
                print(f"\nEarly stopping triggered at epoch {epoch} (no val_macro_auc gain for {args.patience} epochs).")
                break

    elapsed_min = (time.time() - start_time) / 60.0
    print(f"\nTraining finished in {elapsed_min:.1f} min. Best epoch={best_epoch}, best val_macro_auc={best_val_auc:.4f}")

    with open(args.output_dir / "training_history.json", "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)

    # Load best checkpoint -> tune per-trait thresholds on val -> evaluate on test
    best_ckpt = torch.load(best_ckpt_path, map_location=device, weights_only=False)
    model.load_state_dict(best_ckpt["model_state_dict"])

    _, val_probs, val_targets, val_masks = collect_outputs(model, val_loader, pos_weight, device, use_amp, desc="Tuning thresholds")
    optimal_thresholds = tune_thresholds_on_val(val_probs, val_targets, val_masks, traits)
    best_ckpt["optimal_thresholds"] = optimal_thresholds
    torch.save(best_ckpt, best_ckpt_path)
    print("Optimal val thresholds:", optimal_thresholds)

    _, test_probs, test_targets, test_masks = collect_outputs(model, test_loader, pos_weight, device, use_amp, desc="Testing")
    thr_list = [optimal_thresholds[t] for t in traits]
    test_tuned = compute_masked_metrics(test_probs, test_targets, test_masks, traits, thresholds=thr_list)
    test_default = compute_masked_metrics(test_probs, test_targets, test_masks, traits, thresholds=None)

    # Fitzpatrick breakdown on DermaCon-IN facial test rows (if present)
    fst_breakdown = {}
    if "fitzpatrick" in test_df.columns:
        for fst_val in sorted(x for x in test_df["fitzpatrick"].unique() if x):
            m = (test_df["fitzpatrick"] == fst_val).to_numpy()
            if m.sum() > 0:
                sub_metrics = compute_masked_metrics(
                    test_probs[m], test_targets[m], test_masks[m], traits, thresholds=thr_list
                )
                fst_breakdown[fst_val] = {
                    "count": int(m.sum()),
                    "macro_roc_auc": sub_metrics["macro_roc_auc"],
                    "macro_f1": sub_metrics["macro_f1"],
                }

    final_metrics = {
        "test_samples": int(len(test_df)),
        "optimal_thresholds": optimal_thresholds,
        "macro_roc_auc": test_tuned["macro_roc_auc"],
        "macro_pr_auc": test_tuned["macro_pr_auc"],
        "macro_f1_tuned": test_tuned["macro_f1"],
        "macro_f1_at_0.5": test_default["macro_f1"],
        "per_trait_tuned": test_tuned["per_trait"],
        "fitzpatrick_breakdown": fst_breakdown,
    }
    with open(args.output_dir / "test_metrics.json", "w", encoding="utf-8") as f:
        json.dump(final_metrics, f, indent=2)

    print("\n=== Mode 3 Test Set Summary ===")
    print(f"Macro ROC-AUC:     {final_metrics['macro_roc_auc']:.4f}")
    print(f"Macro PR-AUC:      {final_metrics['macro_pr_auc']:.4f}")
    print(f"Macro F1 (tuned):  {final_metrics['macro_f1_tuned']:.4f}")
    print(f"Macro F1 (@0.50):  {final_metrics['macro_f1_at_0.5']:.4f}")
    for t, tm in final_metrics["per_trait_tuned"].items():
        print(
            f"  {t:25s} | thr={tm['threshold']:.2f} | "
            f"AUC={tm['roc_auc']} AP={tm['pr_auc']} | "
            f"P={tm['precision']:.3f} R={tm['recall']:.3f} F1={tm['f1']:.3f}"
        )

    # Export TorchScript model for Django backend
    model.eval()
    example_inp = torch.randn(1, 3, args.img_size, args.img_size, device=device)
    traced = torch.jit.trace(model, example_inp)
    ts_path = args.output_dir / "best_mode3_efficientnet_v2_s.torchscript.pt"
    traced.save(str(ts_path))
    print(f"Exported TorchScript model to {ts_path}")


if __name__ == "__main__":
    main()
