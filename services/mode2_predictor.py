"""
Production inference engine for PharmaSafe Mode 2 v2
(Medical Skin & Wound Care — ConvNeXt-Tiny, 17 classes).

Features:
  - Reads pinned production config from D:/PharmaSafe/artifacts/production_models.json
  - Photo quality gate (blur, exposure, resolution, skin presence)
  - Exact evaluation preprocessing + 2-view horizontal-flip TTA + temperature scaling
  - Confidence gating (< 0.60 "uncertain", 0.60-0.70 moderate, >= 0.70 confident)
  - Optional ConvNeXtGradCAM overlay (returned as base64 PNG and/or PIL Image)
  - Clinical triage, contagiousness, OTC safety, and red-flag escalation
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F
from PIL import Image, ImageOps
from torchvision import transforms

from .integrity import verified_file

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.mode2.model import ConvNeXtGradCAM, build_mode2_model  # noqa: E402

from .gradcam_utils import build_gradcam_overlay, image_to_base64_png
from .image_quality import assess_image_quality
from .mode2_safety_rules import build_triage_recommendation

DEFAULT_REGISTRY = PROJECT_ROOT / "artifacts" / "production_models.json"


class Mode2Predictor:
    def __init__(
        self,
        registry_path: Path = DEFAULT_REGISTRY,
        device: str | torch.device | None = None,
        enable_gradcam: bool = True,
    ) -> None:
        with verified_file(registry_path) as f:
            registry = json.load(f)
        cfg = registry["mode2"]

        self.project_root = registry_path.parent.parent
        self.version = str(cfg["version"])
        self.img_size = int(cfg["img_size"])
        self.num_classes = int(cfg["num_classes"])
        self.tta_hflip = bool(cfg.get("tta_hflip", True))
        self.temperature_tta = float(cfg["temperature"])
        self.temperature_single = float(cfg.get("temperature_single_view", cfg["temperature"]))
        self.uncertain_threshold = float(cfg.get("uncertain_threshold", 0.60))
        self.high_conf_threshold = float(cfg.get("high_confidence_threshold", 0.70))

        norm = cfg["normalization"]
        eval_resize = int(round(self.img_size * 1.12))
        self.eval_tf = transforms.Compose(
            [
                transforms.Resize(eval_resize),
                transforms.CenterCrop(self.img_size),
                transforms.ToTensor(),
                transforms.Normalize(mean=tuple(norm["mean"]), std=tuple(norm["std"])),
            ]
        )

        label_map_path = self.project_root / cfg["label_map_path"]
        with verified_file(label_map_path) as f:
            label_map = json.load(f)
        self.class_names = [label_map["id_to_label"][str(i)] for i in range(self.num_classes)]

        if device is None:
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        else:
            self.device = torch.device(device)

        ckpt_path = self.project_root / cfg["checkpoint_path"]
        ts_path = self.project_root / cfg["torchscript_path"]
        self.enable_gradcam = enable_gradcam
        self._gradcam: ConvNeXtGradCAM | None = None

        if enable_gradcam:
            ckpt = torch.load(verified_file(ckpt_path), map_location=self.device, weights_only=False)
            dropout = float(ckpt.get("dropout", 0.4))
            stoch_depth = float(ckpt.get("stochastic_depth_prob", 0.3))
            model = build_mode2_model(
                num_classes=self.num_classes,
                pretrained=False,
                dropout=dropout,
                stochastic_depth_prob=stoch_depth,
            )
            model.load_state_dict(ckpt["model_state_dict"])
            model.to(self.device).eval()
            self.model = model
            self._gradcam = ConvNeXtGradCAM(self.model)
        else:
            self.model = torch.jit.load(verified_file(ts_path), map_location=self.device)
            self.model.eval()

    def predict(
        self,
        image: Image.Image | str | Path,
        use_tta: bool | None = None,
        return_gradcam: bool = True,
        reported_red_flags: list[str] | None = None,
        skip_quality_gate: bool = False,
    ) -> dict[str, Any]:
        if isinstance(image, (str, Path)):
            with Image.open(image) as im:
                pil_img = ImageOps.exif_transpose(im).convert("RGB")
        else:
            pil_img = ImageOps.exif_transpose(image).convert("RGB")

        quality = assess_image_quality(pil_img, mode="mode2")
        if not quality.passed and not skip_quality_gate:
            return {
                "mode": "mode2",
                "model_version": self.version,
                "status": "retake_required",
                "quality": quality.to_dict(),
                "predictions": [],
                "top1": None,
                "triage": build_triage_recommendation(
                    predicted_label="uncertain",
                    status="uncertain",
                    top1_prob=0.0,
                    reported_red_flags=reported_red_flags,
                ),
                "gradcam_overlay_png_base64": None,
            }

        tta_enabled = self.tta_hflip if use_tta is None else bool(use_tta)
        temp = self.temperature_tta if tta_enabled else self.temperature_single

        x = self.eval_tf(pil_img).unsqueeze(0).to(self.device)
        with torch.no_grad():
            logits = self.model(x)
            if tta_enabled:
                logits_flip = self.model(torch.flip(x, dims=[3]))
                logits = 0.5 * (logits + logits_flip)
            probs = F.softmax(logits.float() / temp, dim=1).squeeze(0).cpu()

        top_probs, top_indices = torch.topk(probs, k=min(3, self.num_classes))
        top3 = [
            {
                "class_id": int(idx.item()),
                "label": self.class_names[int(idx.item())],
                "probability": round(float(p.item()), 4),
            }
            for p, idx in zip(top_probs, top_indices)
        ]

        top1_label = top3[0]["label"]
        top1_prob = top3[0]["probability"]

        if top1_prob < self.uncertain_threshold:
            status = "uncertain"
        elif top1_prob < self.high_conf_threshold:
            status = "moderate_confidence"
        else:
            status = "confident"

        gradcam_b64: str | None = None
        if return_gradcam and self._gradcam is not None:
            # Generate Grad-CAM for top1 predicted class on the forward-oriented image
            with torch.enable_grad():
                cam_tensor, _ = self._gradcam.generate(x, class_idx=top3[0]["class_id"])
            overlay_im = build_gradcam_overlay(pil_img, cam_tensor, img_size=self.img_size)
            gradcam_b64 = image_to_base64_png(overlay_im)

        triage = build_triage_recommendation(
            predicted_label=top1_label,
            status=status,
            top1_prob=top1_prob,
            reported_red_flags=reported_red_flags,
        )

        return {
            "mode": "mode2",
            "model_version": self.version,
            "status": status,
            "tta_used": tta_enabled,
            "temperature": temp,
            "quality": quality.to_dict(),
            "top1": top3[0],
            "top3_differential": top3,
            "triage": triage,
            "gradcam_overlay_png_base64": gradcam_b64,
        }

    def close(self) -> None:
        if self._gradcam is not None:
            self._gradcam.close()
            self._gradcam = None
