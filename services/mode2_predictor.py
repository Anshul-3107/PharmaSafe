"""
Production inference engine for PharmaSafe Mode 2 v2
(Medical Skin & Wound Care â€” ConvNeXt-Tiny, 17 classes).

Features:
  - Reads pinned production config from D:/PharmaSafe/artifacts/production_models.json
  - Photo quality gate (blur, exposure, resolution, skin presence)
  - Exact evaluation preprocessing + 2-view horizontal-flip TTA + temperature scaling
  - Confidence gating (< 0.60 retake, 0.60-0.70 moderate, >= 0.70 confident)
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

from .computer_photo_check import ComputerPhotoCheck
from .integrity import IntegrityError, verified_file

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
        use_v4: bool = False,
        use_hybrid: bool = False,
        use_skin_gate: bool = False,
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

        self.computer_check = ComputerPhotoCheck(self.device)
        self.skin_gate = None
        if use_skin_gate:
            if not use_hybrid:
                raise IntegrityError("V5.2 requires hybrid validation")
            from .skin_gate import SkinGate
            self.skin_gate = SkinGate(self.device)
        self.semantic_gate = None
        if use_hybrid:
            if not use_v4 or self.computer_check.model is None:
                raise IntegrityError("Hybrid validation requires V4 and verified ImageNet weights")
            try:
                from ml.mode2.semantic_gate import SemanticGate
                self.semantic_gate = SemanticGate(self.device)
            except (ImportError, OSError, ValueError) as exc:
                raise IntegrityError("Hybrid validation assets unavailable") from exc
        self.adapter = None
        if use_v4:
            path = self.project_root / "artifacts/mode2_convnext_tiny_v4/candidate.json"
            adapter = json.load(verified_file(path))
            if adapter["base"] != cfg or self.class_names[-1] != "healthy_skin":
                raise IntegrityError("Mode 2 V4 requires the matching V3 backbone")
            self.adapter = adapter
            self.version = "v5.2" if use_skin_gate else ("v5.1" if use_hybrid else "v4")
            self.temperature_tta = adapter["temperature"]
            self.weights = torch.tensor([adapter[k]["weights"] for k in ("skin", "healthy")],
                                        dtype=torch.float64, device=self.device)
            self.offset = torch.tensor([adapter[k]["intercept"] for k in ("skin", "healthy")],
                                       dtype=torch.float64, device=self.device)

        if enable_gradcam or use_v4:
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
            if enable_gradcam:
                self._gradcam = ConvNeXtGradCAM(self.model)
        else:
            self.model = torch.jit.load(verified_file(ts_path), map_location=self.device)
            self.model.eval()

    def _encode(self, x):
        return self.model.classifier[:2](self.model.avgpool(self.model.features(x)))

    def _scores(self, features):
        return F.linear(F.normalize(features.double()), self.weights, self.offset)

    def _adapt(self, features, scores=None):
        # Same normalized features and healthy-vs-rest odds as train_v4.
        a = self.adapter
        if scores is None:
            scores = self._scores(features)
        logits = self.model.classifier[2](features)
        rest = logits[:, :-1]
        healthy = logits[:, -1]
        if a["weight"]:
            target = scores[:, 1] + torch.logsumexp(rest, dim=1)
            healthy = (healthy + a["weight"] * (target - healthy) + a["bias"]).float()
        return torch.cat((rest, healthy[:, None]), dim=1), scores[:, 0]

    def _cam_logits(self, x):
        return self._adapt(self._encode(x))[0]

    def _retake(self, quality, flags, reason, message=None):
        quality.passed = False
        quality.quality_grade = "poor"
        if message:
            quality.blocking_reasons.insert(0, message)
        triage = build_triage_recommendation(
            predicted_label="uncertain", status="retake_required",
            top1_prob=0.0, reported_red_flags=flags,
        )
        # Retain explicit symptom escalation only. No image-based recommendations.
        triage.update(
            guidance_key="retake_required", category="unassessed",
            display_name="Reported warning signs" if triage["urgency_escalated"] else "Photo not assessed",
            contagious=None, contagious_note="", first_aid_and_care=[],
            otc_guidance=[], do_not_do=[], red_flags=[],
        )
        if not triage["urgency_escalated"]:
            triage["urgency"] = "unassessed"
        return {
            "mode": "mode2", "model_version": self.version,
            "status": "retake_required", "reason": reason, "quality": quality.to_dict(),
            "predictions": [], "top3_differential": [], "top1": None,
            "triage": triage, "gradcam_overlay_png_base64": None,
        }

    @torch.inference_mode()
    def _healthy_supported(self, image, features):
        # The V4 adapter can amplify weak healthy evidence from the base head.
        base = self.model.classifier[2](features).softmax(1)[0, -1].item()
        if not base >= .75:
            return False
        # Recheck the borders omitted by the normal center crop.
        full = image.resize((self.img_size, self.img_size), Image.Resampling.BILINEAR)
        x = self.eval_tf.transforms[-1](transforms.functional.to_tensor(full)).unsqueeze(0).to(self.device)
        logits, _ = self._adapt((self._encode(x) + self._encode(x.flip(3))) / 2)
        return (logits / self.temperature_tta).softmax(1)[0, -1].item() >= self.uncertain_threshold

    def predict(
        self,
        image: Image.Image | str | Path,
        use_tta: bool | None = None,
        return_gradcam: bool = True,
        reported_red_flags: list[str] | None = None,
        skip_quality_gate: bool = False,
        reported_injury: bool = False,
    ) -> dict[str, Any]:
        if isinstance(image, (str, Path)):
            with Image.open(image) as im:
                pil_img = ImageOps.exif_transpose(im).convert("RGB")
        else:
            pil_img = ImageOps.exif_transpose(image).convert("RGB")

        quality = assess_image_quality(pil_img, mode="mode2")
        # V4 was calibrated on paired views only. Its relevance gate is mandatory.
        v4 = self.adapter is not None
        tta_enabled = v4 or (self.tta_hflip if use_tta is None else use_tta)
        temp = self.temperature_tta if tta_enabled else self.temperature_single
        if self.semantic_gate is not None and not quality.passed:
            return self._retake(quality, reported_red_flags, "image_quality")
        if self.skin_gate is not None and not self.skin_gate(pil_img):
            return self._retake(
                quality, reported_red_flags, "unsupported_photo",
                "Irrelevant image. Please upload a clear close-up skin photo with the affected area centered.",
            )
        peak = None
        if self.semantic_gate is not None:
            computer, peak = self.computer_check.inspect(pil_img)
        else:
            computer = min(pil_img.size) >= 96 and self.computer_check(pil_img)
        if computer:
            return self._retake(
                quality, reported_red_flags, "computer_photo",
                "This looks like a laptop or keyboard. Upload a close-up skin photo "
                "with the affected area centered.",
            )
        if not quality.passed and not skip_quality_gate:
            return self._retake(quality, reported_red_flags, "image_quality")

        x = self.eval_tf(pil_img).unsqueeze(0).to(self.device)
        with torch.no_grad():
            if v4:
                features = (self._encode(x) + self._encode(x.flip(3))) / 2
                scores = self._scores(features)
                relevance = scores[0, 0].item()
                if not relevance >= self.adapter["threshold"]:
                    return self._retake(
                        quality, reported_red_flags, "unsupported_photo",
                        "Could not confirm this is a skin photo. Center the affected skin "
                        "in the frame and retake the photo in indirect light.",
                    )
                if self.semantic_gate is not None:
                    from ml.mode2.hybrid_rules import HYBRID_RULE, needs_check
                    if peak is None or not 0 <= peak <= 1:
                        raise IntegrityError("Missing object relevance signal")
                    if needs_check(relevance, peak, HYBRID_RULE) and not self.semantic_gate([pil_img]).item():
                        return self._retake(
                            quality, reported_red_flags, "insufficient_skin",
                            "Irrelevant image. Upload a clear close-up of the affected skin.",
                        )
                logits, _ = self._adapt(features, scores)
            else:
                logits = self.model(x)
                if tta_enabled:
                    logits = (logits + self.model(x.flip(3))) / 2

        probs = F.softmax(logits.float() / temp, dim=1).squeeze(0).cpu()
        if not probs.max().item() >= self.uncertain_threshold:
            return self._retake(
                quality, reported_red_flags, "inconclusive",
                "No reliable visual match. Retake a close-up of the affected skin in even light. "
                "If you are concerned about symptoms, seek professional advice.",
            )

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
        if top1_label == "healthy_skin":
            if reported_injury or reported_red_flags:
                return self._retake(
                    quality, reported_red_flags, "reported_concern",
                    "The photo cannot resolve your reported concern. Seek professional review.",
                )
            if self.skin_gate is not None and not self._healthy_supported(pil_img, features):
                return self._retake(
                    quality, reported_red_flags, "inconclusive",
                    "The scan could not confirm a clear result. Center the entire area in a new photo.",
                )

        if top1_prob < self.high_conf_threshold:
            status = "moderate_confidence"
        else:
            status = "confident"

        gradcam_b64: str | None = None
        if return_gradcam and self._gradcam is not None:
            # Generate Grad-CAM for top1 predicted class on the forward-oriented image
            with torch.enable_grad():
                cam_tensor, _ = self._gradcam.generate(
                    x, class_idx=top3[0]["class_id"], forward=self._cam_logits if v4 else None
                )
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
