"""
Production inference engine for PharmaSafe Mode 3
(Skincare & Face Analysis — EfficientNetV2-S, 9 multi-label traits).

Features:
  - Reads pinned production config from D:/PharmaSafe/artifacts/production_models.json
  - Photo quality & lighting/skin gate before inference
  - Exact evaluation preprocessing + calibrated per-trait optimal thresholds
  - Optional EfficientNetGradCAM heatmap overlay for the top detected facial trait
  - Integrated AM/PM Skincare Routine & Active-Conflict Engine
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import torch
from PIL import Image, ImageOps
from torchvision import transforms

from .integrity import verified_file

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.mode3.model import EfficientNetGradCAM, build_mode3_model  # noqa: E402

from .gradcam_utils import build_gradcam_overlay, image_to_base64_png
from .image_quality import assess_image_quality
from .face_gate import FaceGate
from .mode3_routine_engine import TRAIT_DISPLAY_NAMES, SkincareRoutineEngine

DEFAULT_REGISTRY = PROJECT_ROOT / "artifacts" / "production_models.json"


class Mode3Predictor:
    def __init__(
        self,
        registry_path: Path = DEFAULT_REGISTRY,
        device: str | torch.device | None = None,
        enable_gradcam: bool = True,
    ) -> None:
        with verified_file(registry_path) as f:
            registry = json.load(f)
        cfg = registry["mode3"]

        self.project_root = registry_path.parent.parent
        self.version = str(cfg["version"])
        self.img_size = int(cfg["img_size"])
        self.num_traits = int(cfg["num_traits"])
        self.optimal_thresholds: dict[str, float] = {
            k: float(v) for k, v in cfg["optimal_thresholds"].items()
        }

        norm = cfg["normalization"]
        eval_resize = int(round(self.img_size * 1.12))
        self.frame = transforms.Compose([transforms.Resize(eval_resize), transforms.CenterCrop(self.img_size)])
        self.to_tensor = transforms.Compose(
            [
                transforms.ToTensor(),
                transforms.Normalize(mean=tuple(norm["mean"]), std=tuple(norm["std"])),
            ]
        )

        label_map_path = self.project_root / cfg["label_map_path"]
        with verified_file(label_map_path) as f:
            label_map = json.load(f)
        self.traits = list(label_map["traits"])

        rules_path = self.project_root / cfg["skincare_rules_path"]
        self.routine_engine = SkincareRoutineEngine(rules_path=rules_path)
        self.face_gate = FaceGate()

        if device is None:
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        else:
            self.device = torch.device(device)

        ckpt_path = self.project_root / cfg["checkpoint_path"]
        ts_path = self.project_root / cfg["torchscript_path"]
        self.enable_gradcam = enable_gradcam
        self._gradcam: EfficientNetGradCAM | None = None

        if enable_gradcam:
            ckpt = torch.load(verified_file(ckpt_path), map_location=self.device, weights_only=False)
            dropout = float(ckpt.get("dropout", 0.3))
            model = build_mode3_model(num_traits=self.num_traits, pretrained=False, dropout=dropout)
            model.load_state_dict(ckpt["model_state_dict"])
            model.to(self.device).eval()
            self.model = model
            self._gradcam = EfficientNetGradCAM(self.model)
        else:
            self.model = torch.jit.load(verified_file(ts_path), map_location=self.device)
            self.model.eval()

    def predict(
        self,
        image: Image.Image | str | Path,
        quiz: dict[str, Any] | None = None,
        return_gradcam: bool = True,
        gradcam_trait: str | None = None,
        skip_quality_gate: bool = False,
    ) -> dict[str, Any]:
        if isinstance(image, (str, Path)):
            with Image.open(image) as im:
                pil_img = ImageOps.exif_transpose(im).convert("RGB")
        else:
            pil_img = ImageOps.exif_transpose(image).convert("RGB")

        quality = assess_image_quality(pil_img, mode="mode3")
        issue = None
        if quality.passed or skip_quality_gate:
            crop = self.frame(pil_img)
            issue = self.face_gate(crop, pil_img)
            if issue:
                quality.passed = False
                quality.quality_grade = "poor"
                quality.blocking_reasons.insert(0, issue)
        if issue or (not quality.passed and not skip_quality_gate):
            return {
                "mode": "mode3",
                "model_version": self.version,
                "status": "retake_required",
                "reason": "face_required" if issue else "image_quality",
                "quality": quality.to_dict(),
                "traits": [],
                "detected_traits": [],
                "routine": None,
                "gradcam_trait": None,
                "gradcam_overlay_png_base64": None,
            }

        x = self.to_tensor(crop).unsqueeze(0).to(self.device)
        with torch.no_grad():
            logits = self.model(x).float().squeeze(0)
            probs = torch.sigmoid(logits).cpu()

        trait_results: list[dict[str, Any]] = []
        for idx, trait in enumerate(self.traits):
            p = float(probs[idx].item())
            thr = float(self.optimal_thresholds.get(trait, 0.50))
            trait_results.append(
                {
                    "trait_id": idx,
                    "trait": trait,
                    "display_name": TRAIT_DISPLAY_NAMES.get(trait, trait),
                    "probability": round(p, 4),
                    "threshold": thr,
                    "detected": bool(p >= thr),
                }
            )

        detected_sorted = sorted(
            [t for t in trait_results if t["detected"]],
            key=lambda t: t["probability"],
            reverse=True,
        )

        # Pick trait to visualize with Grad-CAM (user-requested trait, else highest detected non-normal trait)
        cam_target: dict[str, Any] | None = None
        if gradcam_trait and gradcam_trait in self.traits:
            cam_target = next(t for t in trait_results if t["trait"] == gradcam_trait)
        else:
            non_normal = [t for t in detected_sorted if t["trait"] != "normal_clear"]
            if non_normal:
                cam_target = non_normal[0]
            elif detected_sorted:
                cam_target = detected_sorted[0]
            else:
                cam_target = max(trait_results, key=lambda t: t["probability"])

        gradcam_b64: str | None = None
        if return_gradcam and self._gradcam is not None and cam_target is not None:
            with torch.enable_grad():
                cam_tensor = self._gradcam.generate(x, trait_idx=cam_target["trait_id"])
            overlay_im = build_gradcam_overlay(pil_img, cam_tensor, img_size=self.img_size)
            gradcam_b64 = image_to_base64_png(overlay_im)

        routine = self.routine_engine.build_routine(trait_results, quiz=quiz)

        return {
            "mode": "mode3",
            "model_version": self.version,
            "status": "ok",
            "quality": quality.to_dict(),
            "traits": trait_results,
            "detected_traits": [t["trait"] for t in detected_sorted],
            "routine": routine,
            "gradcam_trait": cam_target["trait"] if (gradcam_b64 and cam_target) else None,
            "gradcam_overlay_png_base64": gradcam_b64,
        }

    def close(self) -> None:
        if self._gradcam is not None:
            self._gradcam.close()
            self._gradcam = None
