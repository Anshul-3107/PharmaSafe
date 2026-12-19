"""
Training, calibration, evaluation, and TorchScript export script for
PharmaSafe Mode 2 v2 (Medical Skin & Wound Care — ConvNeXt-Tiny, 17 classes).

v2 upgrades over v1 baseline (which overfit at 99.4% train / 75.4% test, 0.6272 Macro-F1):
  - 320x320 resolution (~2.3 GB VRAM on RTX 3050 4GB with FP16 AMP)
  - Stronger clinical-safe augmentations + RandomErasing + Stochastic Depth (0.3) + Dropout (0.4)
  - Batch MixUp + CutMix with class-weighted soft Cross-Entropy
  - Linear LR warmup after backbone unfreezing + CosineAnnealingLR + Weight Decay (0.02)
  - Model EMA (Exponential Moving Average) evaluated alongside raw weights
  - 2-view Test-Time Augmentation (Original + Horizontal Flip) with honest single-view & TTA reporting

Example terminal command:
  python D:/PharmaSafe/ml/mode2/train_mode2.py
"""

from __future__ import annotations

import argparse
import copy
import gc
import json
import math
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
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    top_k_accuracy_score,
)
from torch.utils.data import DataLoader
from tqdm import tqdm

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from dataset import (
    Mode2SkinDataset,
    build_imbalance_helpers,
    build_transforms,
    load_mode2_splits,
)
from model import build_mode2_model, set_backbone_trainable

PROJECT_ROOT = THIS_DIR.parents[1]
DEFAULT_MANIFEST = PROJECT_ROOT / "data" / "processed" / "mode2_manifest.csv"
DEFAULT_LABEL_MAP = PROJECT_ROOT / "data" / "processed" / "mode2_label_map.json"
DEFAULT_OUT_DIR = PROJECT_ROOT / "artifacts" / "mode2_convnext_tiny_v2"


def seed_everything(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


class ModelEMA:
    """Maintains an Exponential Moving Average copy of model weights and buffers."""

    def __init__(self, model: nn.Module, decay: float = 0.999) -> None:
        self.ema_model = copy.deepcopy(model).eval()
        for p in self.ema_model.parameters():
            p.requires_grad_(False)
        self.decay = decay
        self.num_updates = 0

    @torch.no_grad()
    def update(self, model: nn.Module) -> None:
        self.num_updates += 1
        # Ramp up decay cleanly during early updates so initial EMA doesn't lag
        effective_decay = min(self.decay, (1.0 + self.num_updates) / (10.0 + self.num_updates))
        msd = model.state_dict()
        for k, v in self.ema_model.state_dict().items():
            src = msd[k]
            if v.dtype.is_floating_point:
                v.mul_(effective_decay).add_(src.detach(), alpha=1.0 - effective_decay)
            else:
                v.copy_(src)


def _rand_bbox(size: torch.Size, lam: float) -> tuple[int, int, int, int]:
    h, w = size[2], size[3]
    cut_rat = math.sqrt(max(0.0, 1.0 - lam))
    cut_w = int(w * cut_rat)
    cut_h = int(h * cut_rat)

    cx = random.randint(0, w - 1)
    cy = random.randint(0, h - 1)

    x1 = max(0, cx - cut_w // 2)
    y1 = max(0, cy - cut_h // 2)
    x2 = min(w, cx + cut_w // 2)
    y2 = min(h, cy + cut_h // 2)
    return x1, y1, x2, y2


def apply_mixup_cutmix(
    images: torch.Tensor,
    targets: torch.Tensor,
    num_classes: int,
    label_smoothing: float,
    mix_prob: float,
    mixup_alpha: float,
    cutmix_alpha: float,
) -> tuple[torch.Tensor, torch.Tensor]:
    """
    Converts integer targets into smoothed soft labels and optionally applies
    MixUp or CutMix to the batch.
    """
    bs = images.size(0)
    one_hot = F.one_hot(targets, num_classes=num_classes).float()
    if label_smoothing > 0.0:
        soft_targets = one_hot * (1.0 - label_smoothing) + (label_smoothing / num_classes)
    else:
        soft_targets = one_hot

    if bs < 2 or mix_prob <= 0.0 or random.random() >= mix_prob:
        return images, soft_targets

    perm = torch.randperm(bs, device=images.device)
    use_cutmix = random.random() < 0.5

    if use_cutmix:
        lam = float(np.random.beta(cutmix_alpha, cutmix_alpha))
        x1, y1, x2, y2 = _rand_bbox(images.size(), lam)
        if x2 > x1 and y2 > y1:
            mixed_images = images.clone()
            mixed_images[:, :, y1:y2, x1:x2] = images[perm, :, y1:y2, x1:x2]
            lam = 1.0 - ((x2 - x1) * (y2 - y1) / float(images.size(2) * images.size(3)))
            mixed_targets = lam * soft_targets + (1.0 - lam) * soft_targets[perm]
            return mixed_images, mixed_targets

    lam = float(np.random.beta(mixup_alpha, mixup_alpha))
    mixed_images = lam * images + (1.0 - lam) * images[perm]
    mixed_targets = lam * soft_targets + (1.0 - lam) * soft_targets[perm]
    return mixed_images, mixed_targets


def weighted_soft_cross_entropy(
    logits: torch.Tensor,
    soft_targets: torch.Tensor,
    class_weights: torch.Tensor,
) -> torch.Tensor:
    log_probs = F.log_softmax(logits, dim=1)
    weighted_targets = soft_targets * class_weights.unsqueeze(0)
    loss = -(weighted_targets * log_probs).sum() / weighted_targets.sum().clamp(min=1e-6)
    return loss


def train_one_epoch(
    model: nn.Module,
    loader: DataLoader,
    class_weights: torch.Tensor,
    optimizer: torch.optim.Optimizer,
    scaler: torch.amp.GradScaler,
    device: torch.device,
    grad_accum: int,
    use_amp: bool,
    num_classes: int,
    label_smoothing: float,
    mix_prob: float,
    mixup_alpha: float,
    cutmix_alpha: float,
    ema: ModelEMA | None,
    epoch: int,
    total_epochs: int,
) -> tuple[float, float]:
    model.train()
    running_loss = 0.0
    correct = 0
    total = 0

    optimizer.zero_grad(set_to_none=True)
    pbar = tqdm(loader, desc=f"Epoch {epoch}/{total_epochs} [Train]", leave=False)

    for step, (images, targets) in enumerate(pbar):
        images = images.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)

        mixed_images, soft_targets = apply_mixup_cutmix(
            images=images,
            targets=targets,
            num_classes=num_classes,
            label_smoothing=label_smoothing,
            mix_prob=mix_prob,
            mixup_alpha=mixup_alpha,
            cutmix_alpha=cutmix_alpha,
        )

        with torch.amp.autocast("cuda", enabled=use_amp):
            logits = model(mixed_images)
            loss = weighted_soft_cross_entropy(logits, soft_targets, class_weights) / grad_accum

        scaler.scale(loss).backward()

        if (step + 1) % grad_accum == 0 or (step + 1) == len(loader):
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            scaler.step(optimizer)
            scaler.update()
            optimizer.zero_grad(set_to_none=True)
            if ema is not None:
                ema.update(model)

        bs = targets.size(0)
        running_loss += float(loss.item()) * grad_accum * bs
        preds = logits.detach().argmax(dim=1)
        hard_ref = soft_targets.argmax(dim=1)
        correct += int((preds == hard_ref).sum().item())
        total += bs
        pbar.set_postfix(loss=f"{running_loss / total:.4f}", acc=f"{correct / total:.4f}")

    return running_loss / max(1, total), correct / max(1, total)


@torch.no_grad()
def collect_logits(
    model: nn.Module,
    loader: DataLoader,
    class_weights: torch.Tensor,
    label_smoothing: float,
    device: torch.device,
    use_amp: bool,
    use_tta: bool = False,
    desc: str = "Eval",
) -> tuple[float, np.ndarray, np.ndarray]:
    model.eval()
    running_loss = 0.0
    all_logits = []
    all_targets = []
    num_classes = len(class_weights)

    for images, targets in tqdm(loader, desc=desc, leave=False):
        images = images.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)
        with torch.amp.autocast("cuda", enabled=use_amp):
            logits = model(images)
            if use_tta:
                logits_flip = model(torch.flip(images, dims=[3]))
                logits = 0.5 * (logits + logits_flip)
            one_hot = F.one_hot(targets, num_classes=num_classes).float()
            soft_t = one_hot * (1.0 - label_smoothing) + (label_smoothing / num_classes)
            loss = weighted_soft_cross_entropy(logits, soft_t, class_weights)
        running_loss += float(loss.item()) * targets.size(0)
        all_logits.append(logits.float().cpu().numpy())
        all_targets.append(targets.cpu().numpy())

    logits_np = np.concatenate(all_logits, axis=0)
    targets_np = np.concatenate(all_targets, axis=0)
    avg_loss = running_loss / max(1, len(targets_np))
    return avg_loss, logits_np, targets_np


def fit_temperature(val_logits: np.ndarray, val_targets: np.ndarray) -> float:
    """Fits scalar temperature T > 0 on validation logits to calibrate probabilities."""
    logits_t = torch.tensor(val_logits, dtype=torch.float32)
    targets_t = torch.tensor(val_targets, dtype=torch.long)
    log_temp = torch.nn.Parameter(torch.zeros(1))
    optimizer = torch.optim.LBFGS([log_temp], lr=0.05, max_iter=50)

    def closure():
        optimizer.zero_grad()
        temp = torch.exp(log_temp).clamp(0.3, 5.0)
        loss = F.cross_entropy(logits_t / temp, targets_t)
        loss.backward()
        return loss

    optimizer.step(closure)
    return float(torch.exp(log_temp).clamp(0.3, 5.0).item())


def evaluate_predictions(
    logits: np.ndarray,
    targets: np.ndarray,
    temperature: float,
    class_names: list[str],
    test_df: pd.DataFrame,
    out_dir: Path,
    save_cm: bool = True,
) -> dict:
    probs = F.softmax(torch.tensor(logits / temperature, dtype=torch.float32), dim=1).numpy()
    preds = probs.argmax(axis=1)
    max_probs = probs.max(axis=1)

    acc = float(accuracy_score(targets, preds))
    top3_acc = float(
        top_k_accuracy_score(targets, probs, k=min(3, len(class_names)), labels=list(range(len(class_names))))
    )
    macro_f1 = float(f1_score(targets, preds, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(targets, preds, average="weighted", zero_division=0))

    cls_report = classification_report(
        targets,
        preds,
        labels=list(range(len(class_names))),
        target_names=class_names,
        output_dict=True,
        zero_division=0,
    )

    if save_cm:
        cm = confusion_matrix(targets, preds, labels=list(range(len(class_names))))
        cm_df = pd.DataFrame(cm, index=class_names, columns=class_names)
        cm_df.to_csv(out_dir / "test_confusion_matrix.csv")

    threshold_curve = {}
    for thr in [0.40, 0.50, 0.60, 0.70, 0.80]:
        mask = max_probs >= thr
        cov = float(mask.mean())
        sel_acc = float(accuracy_score(targets[mask], preds[mask])) if mask.any() else None
        threshold_curve[f"{thr:.2f}"] = {
            "coverage": round(cov, 4),
            "selective_accuracy": round(sel_acc, 4) if sel_acc is not None else None,
        }

    healthy = class_names.index("healthy_skin")
    accepted = max_probs >= 0.60
    healthy_checks = {
        "healthy_total": int((targets == healthy).sum()),
        "healthy_called_burn": int(((targets == healthy) & (preds == class_names.index("burns")) & accepted).sum()),
        "healthy_called_condition": int(((targets == healthy) & (preds != healthy) & accepted).sum()),
        "condition_called_healthy": int(((targets != healthy) & (preds == healthy) & accepted).sum()),
        "healthy_uncertain": int(((targets == healthy) & ~accepted).sum()),
    }
    fst_metrics = {}
    if "fitzpatrick" in test_df.columns:
        for fst_val in sorted(x for x in test_df["fitzpatrick"].unique() if x):
            m = (test_df["fitzpatrick"] == fst_val).to_numpy()
            if m.sum() > 0:
                fst_metrics[fst_val] = {
                    "count": int(m.sum()),
                    "accuracy": round(float(accuracy_score(targets[m], preds[m])), 4),
                    "macro_f1": round(float(f1_score(targets[m], preds[m], average="macro", zero_division=0)), 4),
                }

    return {
        "temperature": round(temperature, 4),
        "test_samples": int(len(targets)),
        "accuracy": round(acc, 4),
        "top3_accuracy": round(top3_acc, 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "confidence_threshold_curve": threshold_curve,
        "healthy_checks_at_0.60": healthy_checks,
        "fitzpatrick_breakdown": fst_metrics,
        "per_class_report": cls_report,
    }


def build_warmup_cosine_scheduler(
    optimizer: torch.optim.Optimizer,
    total_epochs: int,
    warmup_epochs: int = 1,
    min_lr_ratio: float = 0.01,
) -> torch.optim.lr_scheduler.LambdaLR:
    def lr_lambda(epoch_idx: int) -> float:
        # epoch_idx starts at 0 for first Phase-2 epoch
        if warmup_epochs > 0 and epoch_idx < warmup_epochs:
            return float(epoch_idx + 1) / float(warmup_epochs)
        progress = (epoch_idx - warmup_epochs) / max(1, total_epochs - warmup_epochs)
        cosine = 0.5 * (1.0 + math.cos(math.pi * min(1.0, progress)))
        return min_lr_ratio + (1.0 - min_lr_ratio) * cosine

    return torch.optim.lr_scheduler.LambdaLR(optimizer, lr_lambda)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train PharmaSafe Mode 2 ConvNeXt-Tiny classifier.")
    parser.add_argument("--benchmark", choices=("tiny", "small"),
                        help="Use the fixed V3 data and isolated benchmark output.")
    parser.add_argument("--v3", action="store_true", help="Use the research manifest and isolated v3 outputs")
    parser.add_argument("--check-only", action="store_true", help="Validate data and exit before model creation")
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--label-map", type=Path, default=DEFAULT_LABEL_MAP)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--img-size", type=int, default=320)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--grad-accum", type=int, default=2)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--freeze-epochs", type=int, default=2)
    parser.add_argument("--warmup-epochs", type=int, default=1)
    parser.add_argument("--head-lr", type=float, default=1e-3)
    parser.add_argument("--backbone-lr", type=float, default=1.2e-4)
    parser.add_argument("--weight-decay", type=float, default=2e-2)
    parser.add_argument("--label-smoothing", type=float, default=0.08)
    parser.add_argument("--dropout", type=float, default=0.4)
    parser.add_argument("--stochastic-depth", type=float, default=0.3)
    parser.add_argument("--sampler-power", type=float, default=0.40)
    parser.add_argument("--loss-weight-power", type=float, default=0.25)
    parser.add_argument("--mix-prob", type=float, default=0.50)
    parser.add_argument("--mixup-alpha", type=float, default=0.3)
    parser.add_argument("--cutmix-alpha", type=float, default=1.0)
    parser.add_argument("--ema-decay", type=float, default=0.999)
    parser.add_argument("--tta", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--patience", type=int, default=9)
    parser.add_argument("--num-workers", type=int, default=4)
    parser.add_argument("--eval-only", action="store_true", help="Skip training and evaluate/export saved best checkpoint.")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    args.architecture = args.benchmark or "tiny"
    if args.benchmark:
        if args.manifest or args.output_dir or args.label_map != DEFAULT_LABEL_MAP or args.eval_only:
            parser.error("Benchmark runs require fixed paths and do not support eval-only")
        args.v3 = True
        args.output_dir = PROJECT_ROOT / "artifacts" / "mode2_benchmark" / args.architecture
    if args.v3:
        args.manifest = args.manifest or DEFAULT_MANIFEST.with_name("mode2_v3_manifest.csv")
        args.output_dir = args.output_dir or DEFAULT_OUT_DIR.with_name("mode2_convnext_tiny_v3")
        if args.output_dir.resolve() == DEFAULT_OUT_DIR.resolve():
            parser.error("Choose a separate directory for v3")
    else:
        args.manifest = args.manifest or DEFAULT_MANIFEST
        args.output_dir = args.output_dir or DEFAULT_OUT_DIR
    return args


def main() -> None:
    args = parse_args()
    seed_everything(args.seed)


    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_amp = device.type == "cuda"
    if use_amp:
        torch.backends.cudnn.benchmark = True

    print(f"Device: {device}" + (f" ({torch.cuda.get_device_name(0)})" if use_amp else ""))
    print(
        f"Config: img_size={args.img_size}, batch_size={args.batch_size}, grad_accum={args.grad_accum}, "
        f"epochs={args.epochs}, mix_prob={args.mix_prob}, ema_decay={args.ema_decay}, "
        f"stochastic_depth={args.stochastic_depth}, dropout={args.dropout}, tta={args.tta}"
    )

    train_df, val_df, test_df, label_map = load_mode2_splits(args.manifest, args.label_map)
    num_classes = int(label_map["num_classes"])
    class_names = [label_map["id_to_label"][str(i)] for i in range(num_classes)]
    print(f"Loaded Mode 2 splits -> train={len(train_df)}, val={len(val_df)}, test={len(test_df)}, classes={num_classes}")

    if args.v3 or args.check_only:
        frame = pd.concat([train_df, val_df, test_df])
        if len(frame) != len(pd.read_csv(args.manifest)):
            raise ValueError("Invalid split names")
        for key in ("split_group_id", "md5", "dedup_cluster_id", "subject_id"):
            known = frame[frame[key] != ""]
            if known.groupby(key)["split"].nunique().gt(1).any():
                raise ValueError(f"Cross-split leakage: {key}")
        for part in (train_df, val_df, test_df):
            if set(part.label) != set(class_names):
                raise ValueError("Incomplete class coverage")
        for row in frame.itertuples():
            if label_map["label_to_id"][row.label] != row.label_id:
                raise ValueError(row.image_path)
            if not Path(row.image_path).is_file():
                raise FileNotFoundError(row.image_path)
        if args.check_only:
            print("Manifest checks passed. No model created.")
            return

    args.output_dir.mkdir(parents=True, exist_ok=True)
    best_ckpt_path = args.output_dir / f"best_mode2_convnext_{args.architecture}.pt"
    last_ckpt_path = args.output_dir / f"last_mode2_convnext_{args.architecture}.pt"

    if args.benchmark and (last_ckpt_path.exists() or (args.output_dir / "test_metrics.json").exists()):
        raise FileExistsError("Benchmark output already exists. Archive it before another run.")
    if args.v3 and not args.eval_only and best_ckpt_path.exists():
        raise FileExistsError("Existing v3 checkpoint. Use --output-dir for another run.")
    if args.eval_only and best_ckpt_path.exists():
        ckpt_meta = torch.load(best_ckpt_path, map_location="cpu", weights_only=False)
        args.img_size = int(ckpt_meta.get("img_size", args.img_size))
        args.dropout = float(ckpt_meta.get("dropout", args.dropout))
        args.stochastic_depth = float(ckpt_meta.get("stochastic_depth_prob", args.stochastic_depth))

    train_tf, eval_tf = build_transforms(args.img_size)
    val_ds = Mode2SkinDataset(val_df, transform=eval_tf)
    test_ds = Mode2SkinDataset(test_df, transform=eval_tf)

    _, loss_weights = build_imbalance_helpers(
        train_df,
        num_classes=num_classes,
        sampler_power=args.sampler_power,
        loss_weight_power=args.loss_weight_power,
    )
    loss_weights = loss_weights.to(device)

    # On Windows, spawning multiple persistent DataLoader pools triggers WinError 1455 (pagefile limit)
    # because each spawned worker maps PyTorch CUDA DLLs. Keep eval loaders single-process on Windows.
    eval_workers = 0 if sys.platform == "win32" else min(2, args.num_workers)
    eval_loader_kwargs = {
        "num_workers": eval_workers,
        "pin_memory": use_amp,
        "persistent_workers": False,
    }
    val_loader = DataLoader(val_ds, batch_size=args.batch_size * 2, shuffle=False, **eval_loader_kwargs)

    model = build_mode2_model(
        num_classes=num_classes,
        architecture=args.architecture,
        pretrained=not args.eval_only,
        dropout=args.dropout,
        stochastic_depth_prob=args.stochastic_depth,
    ).to(device)

    if not args.eval_only:
        train_ds = Mode2SkinDataset(train_df, transform=train_tf)
        sampler, _ = build_imbalance_helpers(
            train_df,
            num_classes=num_classes,
            sampler_power=args.sampler_power,
            loss_weight_power=args.loss_weight_power,
        )
        train_loader_kwargs = {
            "num_workers": args.num_workers,
            "pin_memory": use_amp,
            "persistent_workers": args.num_workers > 0,
        }
        train_loader = DataLoader(
            train_ds, batch_size=args.batch_size, sampler=sampler, drop_last=False, **train_loader_kwargs
        )
        scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

        # Phase 1: warmup classifier head (no MixUp/CutMix or EMA yet)
        set_backbone_trainable(model, trainable=(args.freeze_epochs == 0))
        ema: ModelEMA | None = None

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
            scheduler = build_warmup_cosine_scheduler(
                optimizer, total_epochs=max(1, args.epochs), warmup_epochs=args.warmup_epochs
            )
            if args.ema_decay > 0.0:
                ema = ModelEMA(model, decay=args.ema_decay)

        best_val_f1 = -1.0
        best_epoch = 0
        best_source = "raw"
        epochs_without_improve = 0
        history = []

        start_time = time.time()
        for epoch in range(1, args.epochs + 1):
            # Transition from Phase 1 (frozen) -> Phase 2 (full fine-tune + MixUp/CutMix + EMA)
            if args.freeze_epochs > 0 and epoch == args.freeze_epochs + 1:
                print(
                    f"\n[Epoch {epoch}] Unfreezing ConvNeXt-{args.architecture} backbone for full fine-tuning (MixUp/CutMix + EMA active)..."
                )
                set_backbone_trainable(model, trainable=True)
                optimizer = torch.optim.AdamW(
                    [
                        {"params": model.features.parameters(), "lr": args.backbone_lr},
                        {"params": model.classifier.parameters(), "lr": args.backbone_lr * 4.0},
                    ],
                    weight_decay=args.weight_decay,
                )
                remaining = max(1, args.epochs - args.freeze_epochs)
                scheduler = build_warmup_cosine_scheduler(
                    optimizer, total_epochs=remaining, warmup_epochs=args.warmup_epochs
                )
                if args.ema_decay > 0.0:
                    ema = ModelEMA(model, decay=args.ema_decay)
                epochs_without_improve = 0

            is_finetune = epoch > args.freeze_epochs
            cur_mix_prob = args.mix_prob if is_finetune else 0.0

            tr_loss, tr_acc = train_one_epoch(
                model=model,
                loader=train_loader,
                class_weights=loss_weights,
                optimizer=optimizer,
                scaler=scaler,
                device=device,
                grad_accum=args.grad_accum,
                use_amp=use_amp,
                num_classes=num_classes,
                label_smoothing=args.label_smoothing,
                mix_prob=cur_mix_prob,
                mixup_alpha=args.mixup_alpha,
                cutmix_alpha=args.cutmix_alpha,
                ema=ema,
                epoch=epoch,
                total_epochs=args.epochs,
            )
            if scheduler is not None:
                scheduler.step()

            # Evaluate raw model on validation
            val_loss_raw, val_logits_raw, val_targets = collect_logits(
                model=model,
                loader=val_loader,
                class_weights=loss_weights,
                label_smoothing=args.label_smoothing,
                device=device,
                use_amp=use_amp,
                use_tta=args.tta,
                desc=f"Epoch {epoch}/{args.epochs} [Val]",
            )
            val_preds_raw = val_logits_raw.argmax(axis=1)
            val_acc_raw = float(accuracy_score(val_targets, val_preds_raw))
            val_f1_raw = float(f1_score(val_targets, val_preds_raw, average="macro", zero_division=0))

            # Evaluate EMA model if active and pick better val score
            chosen_model = model
            chosen_source = "raw"
            val_loss = val_loss_raw
            val_acc = val_acc_raw
            val_f1 = val_f1_raw
            val_f1_ema = None

            if ema is not None:
                val_loss_ema, val_logits_ema, _ = collect_logits(
                    model=ema.ema_model,
                    loader=val_loader,
                    class_weights=loss_weights,
                    label_smoothing=args.label_smoothing,
                    device=device,
                    use_amp=use_amp,
                    use_tta=args.tta,
                    desc=f"Epoch {epoch}/{args.epochs} [Val-EMA]",
                )
                val_preds_ema = val_logits_ema.argmax(axis=1)
                val_acc_ema = float(accuracy_score(val_targets, val_preds_ema))
                val_f1_ema = float(f1_score(val_targets, val_preds_ema, average="macro", zero_division=0))
                if val_f1_ema >= val_f1_raw:
                    chosen_model = ema.ema_model
                    chosen_source = "ema"
                    val_loss = val_loss_ema
                    val_acc = val_acc_ema
                    val_f1 = val_f1_ema

            row = {
                "epoch": epoch,
                "train_loss": round(tr_loss, 4),
                "train_acc": round(tr_acc, 4),
                "val_loss": round(val_loss, 4),
                "val_acc": round(val_acc, 4),
                "val_macro_f1": round(val_f1, 4),
                "val_macro_f1_raw": round(val_f1_raw, 4),
                "val_macro_f1_ema": round(val_f1_ema, 4) if val_f1_ema is not None else None,
                "chosen_source": chosen_source,
            }
            history.append(row)
            ema_str = f" (raw={val_f1_raw:.4f}, ema={val_f1_ema:.4f})" if val_f1_ema is not None else ""
            print(
                f"Epoch {epoch:02d}/{args.epochs} | "
                f"train_loss={tr_loss:.4f} train_acc={tr_acc:.4f} | "
                f"val_loss={val_loss:.4f} val_acc={val_acc:.4f} val_macro_f1={val_f1:.4f}{ema_str}"
            )

            ckpt_payload = {
                "epoch": epoch,
                "source": chosen_source,
                "architecture": args.architecture,
                "model_state_dict": chosen_model.state_dict(),
                "val_macro_f1": val_f1,
                "val_acc": val_acc,
                "img_size": args.img_size,
                "num_classes": num_classes,
                "class_names": class_names,
                "dropout": args.dropout,
                "stochastic_depth_prob": args.stochastic_depth,
                "tta_hflip": bool(args.tta),
            }
            torch.save(ckpt_payload, last_ckpt_path)

            if val_f1 > best_val_f1:
                best_val_f1 = val_f1
                best_epoch = epoch
                best_source = chosen_source
                epochs_without_improve = 0
                torch.save(ckpt_payload, best_ckpt_path)
                print(f"  -> Saved new best checkpoint ({chosen_source}, val_macro_f1={best_val_f1:.4f})")
            elif epoch > args.freeze_epochs:
                epochs_without_improve += 1
                if epochs_without_improve >= args.patience:
                    print(f"\nEarly stopping triggered at epoch {epoch} (no val_macro_f1 gain for {args.patience} epochs).")
                    break

        elapsed_min = (time.time() - start_time) / 60.0
        print(
            f"\nTraining finished in {elapsed_min:.1f} min. "
            f"Best epoch={best_epoch} ({best_source}), best val_macro_f1={best_val_f1:.4f}"
        )

        with open(args.output_dir / "training_history.json", "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2)

        # Free persistent train worker processes before test evaluation
        del train_loader, optimizer, scaler
        if ema is not None:
            del ema
        gc.collect()
    else:
        if not best_ckpt_path.exists():
            raise FileNotFoundError(f"Checkpoint not found for --eval-only: {best_ckpt_path}")
        print(f"Eval-only mode: loading checkpoint from {best_ckpt_path}")

    test_loader = DataLoader(test_ds, batch_size=args.batch_size * 2, shuffle=False, **eval_loader_kwargs)

    # Load best checkpoint for calibration + test evaluation + TorchScript export
    best_ckpt = torch.load(best_ckpt_path, map_location=device, weights_only=False)
    model.load_state_dict(best_ckpt["model_state_dict"])

    # Always compute single-view test metrics for direct apples-to-apples comparison with v1
    _, val_logits_single, val_targets = collect_logits(
        model, val_loader, loss_weights, args.label_smoothing, device, use_amp, use_tta=False, desc="Calibrating (1-view)"
    )
    temp_single = fit_temperature(val_logits_single, val_targets)
    _, test_logits_single, test_targets = collect_logits(
        model, test_loader, loss_weights, args.label_smoothing, device, use_amp, use_tta=False, desc="Testing (1-view)"
    )
    single_metrics = evaluate_predictions(
        logits=test_logits_single,
        targets=test_targets,
        temperature=temp_single,
        class_names=class_names,
        test_df=test_df,
        out_dir=args.output_dir,
        save_cm=not args.tta,
    )

    if args.tta:
        _, val_logits_tta, _ = collect_logits(
            model, val_loader, loss_weights, args.label_smoothing, device, use_amp, use_tta=True, desc="Calibrating (2-view TTA)"
        )
        temp_tta = fit_temperature(val_logits_tta, val_targets)
        _, test_logits_tta, _ = collect_logits(
            model, test_loader, loss_weights, args.label_smoothing, device, use_amp, use_tta=True, desc="Testing (2-view TTA)"
        )
        tta_metrics = evaluate_predictions(
            logits=test_logits_tta,
            targets=test_targets,
            temperature=temp_tta,
            class_names=class_names,
            test_df=test_df,
            out_dir=args.output_dir,
            save_cm=True,
        )
        primary_metrics = dict(tta_metrics)
        primary_metrics["single_view_comparison"] = {
            "temperature": single_metrics["temperature"],
            "accuracy": single_metrics["accuracy"],
            "top3_accuracy": single_metrics["top3_accuracy"],
            "macro_f1": single_metrics["macro_f1"],
            "weighted_f1": single_metrics["weighted_f1"],
        }
        best_ckpt["temperature"] = temp_tta
        best_ckpt["temperature_single_view"] = temp_single
        print(f"Calibrated Temperature T (2-view TTA) = {temp_tta:.4f} | (1-view) = {temp_single:.4f}")
    else:
        primary_metrics = single_metrics
        best_ckpt["temperature"] = temp_single
        print(f"Calibrated Temperature T = {temp_single:.4f}")

    torch.save(best_ckpt, best_ckpt_path)

    if args.benchmark:
        import hashlib
        test_logits = test_logits_tta if args.tta else test_logits_single
        benchmark_temp = temp_tta if args.tta else temp_single
        probabilities = torch.as_tensor(test_logits).div(benchmark_temp).softmax(1)
        confidence, predicted = probabilities.max(1)
        pd.DataFrame({
            "truth": test_targets, "prediction": predicted.cpu().numpy(),
            "confidence": confidence.cpu().numpy(),
        }).to_csv(args.output_dir / "paired.csv", index=False)
        primary_metrics["benchmark"] = {
            "architecture": args.architecture,
            "manifest_sha256": hashlib.sha256(args.manifest.read_bytes()).hexdigest(),
            "parameters": sum(p.numel() for p in model.parameters()),
            "class_names": class_names,
            "peak_gpu_mib": torch.cuda.max_memory_allocated() / (1024 ** 2) if use_amp else None,
            "training_settings": {k: v for k, v in vars(args).items()
                                  if k not in {"benchmark", "architecture", "output_dir", "manifest",
                                               "label_map", "check_only", "eval_only"}},
        }
    with open(args.output_dir / "test_metrics.json", "w", encoding="utf-8") as f:
        json.dump(primary_metrics, f, indent=2)

    print("\n=== Mode 2 Test Set Summary ===")
    if args.tta:
        print(
            f"[1-view] Acc={single_metrics['accuracy']:.4f} Top3={single_metrics['top3_accuracy']:.4f} "
            f"Macro-F1={single_metrics['macro_f1']:.4f} Weighted-F1={single_metrics['weighted_f1']:.4f}"
        )
    print(f"Accuracy:      {primary_metrics['accuracy']:.4f}")
    print(f"Top-3 Acc:     {primary_metrics['top3_accuracy']:.4f}")
    print(f"Macro-F1:      {primary_metrics['macro_f1']:.4f}")
    print(f"Weighted-F1:   {primary_metrics['weighted_f1']:.4f}")
    print("Confidence curve:", primary_metrics["confidence_threshold_curve"])
    if primary_metrics["fitzpatrick_breakdown"]:
        print("Fitzpatrick breakdown:", primary_metrics["fitzpatrick_breakdown"])

    # Export TorchScript model for Django backend
    model.eval()
    example_inp = torch.randn(1, 3, args.img_size, args.img_size, device=device)
    traced = torch.jit.trace(model, example_inp)
    ts_path = args.output_dir / f"best_mode2_convnext_{args.architecture}.torchscript.pt"
    traced.save(str(ts_path))
    print(f"Exported TorchScript model to {ts_path}")


if __name__ == "__main__":
    main()
