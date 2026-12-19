"""
ConvNeXt-Tiny architecture builder + Grad-CAM helper for Mode 2
(Medical Skin & Wound Care).
"""

from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision.models import ConvNeXt_Small_Weights, ConvNeXt_Tiny_Weights, convnext_small, convnext_tiny


def build_mode2_model(
    num_classes: int = 17,
    pretrained: bool = True,
    dropout: float = 0.4,
    stochastic_depth_prob: float = 0.3,
    architecture: str = "tiny",
) -> nn.Module:
    builders = {
        "tiny": (convnext_tiny, ConvNeXt_Tiny_Weights.IMAGENET1K_V1),
        "small": (convnext_small, ConvNeXt_Small_Weights.IMAGENET1K_V1),
    }
    builder, weights = builders[architecture]
    model = builder(weights=weights if pretrained else None, stochastic_depth_prob=stochastic_depth_prob)

    in_features = model.classifier[2].in_features  # 768
    model.classifier[2] = nn.Sequential(
        nn.Dropout(p=dropout),
        nn.Linear(in_features, num_classes),
    )
    return model


def set_backbone_trainable(model: nn.Module, trainable: bool) -> None:
    for param in model.features.parameters():
        param.requires_grad = trainable
    for param in model.classifier.parameters():
        param.requires_grad = True


class ConvNeXtGradCAM:
    """
    Lightweight Grad-CAM targeting `model.features[-1]` for ConvNeXt-Tiny.
    Useful for visual lesion localization overlays in the Flutter app.
    """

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

    def generate(self, input_tensor: torch.Tensor, class_idx: int | None = None, forward=None) -> tuple[torch.Tensor, int]:
        """
        input_tensor: shape (1, 3, H, W)
        Returns: (heatmap [H, W] normalized to [0, 1], predicted/target class_idx)
        """
        self.model.eval()
        self.model.zero_grad(set_to_none=True)
        logits = (forward or self.model)(input_tensor)
        if class_idx is None:
            class_idx = int(logits.argmax(dim=1).item())
        score = logits[0, class_idx]
        score.backward()

        assert self.activations is not None and self.gradients is not None
        weights = self.gradients.mean(dim=(2, 3), keepdim=True)  # [1, C, 1, 1]
        cam = (weights * self.activations).sum(dim=1, keepdim=True)  # [1, 1, h, w]
        cam = F.relu(cam)
        cam = F.interpolate(cam, size=input_tensor.shape[2:], mode="bilinear", align_corners=False)
        cam = cam.squeeze(0).squeeze(0)
        cam_min, cam_max = cam.min(), cam.max()
        if (cam_max - cam_min) > 1e-8:
            cam = (cam - cam_min) / (cam_max - cam_min)
        else:
            cam = torch.zeros_like(cam)
        return cam.cpu(), class_idx

    def close(self) -> None:
        self._fwd_handle.remove()
        self._bwd_handle.remove()
