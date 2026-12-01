"""
EfficientNetV2-S multi-label architecture builder + Grad-CAM helper for Mode 3
(Skincare & Face Analysis, 9 traits).
"""

from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision.models import EfficientNet_V2_S_Weights, efficientnet_v2_s


def build_mode3_model(
    num_traits: int = 9,
    pretrained: bool = True,
    dropout: float = 0.3,
) -> nn.Module:
    weights = EfficientNet_V2_S_Weights.IMAGENET1K_V1 if pretrained else None
    model = efficientnet_v2_s(weights=weights)

    in_features = model.classifier[1].in_features  # 1280
    model.classifier = nn.Sequential(
        nn.Dropout(p=dropout),
        nn.Linear(in_features, num_traits),
    )
    return model


def set_backbone_trainable(model: nn.Module, trainable: bool) -> None:
    for param in model.features.parameters():
        param.requires_grad = trainable
    for param in model.classifier.parameters():
        param.requires_grad = True


class EfficientNetGradCAM:
    """Grad-CAM targeting `model.features[-1]` for per-trait facial heatmap overlays."""

    def __init__(self, model: nn.Module) -> None:
        self.model = model
        self.activations: torch.Tensor | None = None
        self.gradients: torch.Tensor | None = None
        target_layer = model.features[-1]
        self._fwd_handle = target_layer.register_forward_hook(self._save_activation)
        self._bwd_handle = target_layer.register_full_backward_hook(self._save_gradient)

    def _save_activation(self, _module: nn.Module, _inp: tuple, out: torch.Tensor) -> None:
        self.activations = out.detach()

    def _save_gradient(self, _module: nn.Module, _grad_inp: tuple, grad_out: tuple) -> None:
        self.gradients = grad_out[0].detach()

    def generate(self, input_tensor: torch.Tensor, trait_idx: int) -> torch.Tensor:
        self.model.eval()
        self.model.zero_grad(set_to_none=True)
        logits = self.model(input_tensor)
        score = logits[0, trait_idx]
        score.backward()

        assert self.activations is not None and self.gradients is not None
        weights = self.gradients.mean(dim=(2, 3), keepdim=True)
        cam = (weights * self.activations).sum(dim=1, keepdim=True)
        cam = F.relu(cam)
        cam = F.interpolate(cam, size=input_tensor.shape[2:], mode="bilinear", align_corners=False)
        cam = cam.squeeze(0).squeeze(0)
        cam_min, cam_max = cam.min(), cam.max()
        if (cam_max - cam_min) > 1e-8:
            cam = (cam - cam_min) / (cam_max - cam_min)
        else:
            cam = torch.zeros_like(cam)
        return cam.cpu()

    def close(self) -> None:
        self._fwd_handle.remove()
        self._bwd_handle.remove()
