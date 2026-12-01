"""
Pure NumPy + PIL Grad-CAM heatmap colorization and overlay helpers (no cv2/matplotlib required).
"""

from __future__ import annotations

import base64
import io

import numpy as np
import torch
from PIL import Image, ImageOps


def _jet_colormap(norm_map: np.ndarray) -> np.ndarray:
    """
    Maps a float array in [0, 1] of shape (H, W) to uint8 RGB (H, W, 3) using a Jet-like palette.
    """
    v = np.clip(norm_map, 0.0, 1.0)
    r = np.clip(1.5 - np.abs(4.0 * v - 3.0), 0.0, 1.0)
    g = np.clip(1.5 - np.abs(4.0 * v - 2.0), 0.0, 1.0)
    b = np.clip(1.5 - np.abs(4.0 * v - 1.0), 0.0, 1.0)
    rgb = np.stack([r, g, b], axis=-1)
    return (rgb * 255.0).astype(np.uint8)


def build_gradcam_overlay(
    original_image: Image.Image,
    cam_heatmap: torch.Tensor | np.ndarray,
    img_size: int,
    alpha: float = 0.42,
    min_activation_to_tint: float = 0.15,
) -> Image.Image:
    """
    Applies the same aspect-preserving Resize + CenterCrop preview geometry used during evaluation,
    then blends the normalized Grad-CAM heatmap over the image.
    """
    im = ImageOps.exif_transpose(original_image).convert("RGB")
    eval_resize = int(round(img_size * 1.12))
    w, h = im.size
    if w < h:
        new_w = eval_resize
        new_h = int(round(h * (eval_resize / w)))
    else:
        new_h = eval_resize
        new_w = int(round(w * (eval_resize / h)))
    im = im.resize((new_w, new_h), Image.Resampling.BILINEAR)
    left = max(0, (new_w - img_size) // 2)
    top = max(0, (new_h - img_size) // 2)
    cropped = im.crop((left, top, left + img_size, top + img_size))

    if isinstance(cam_heatmap, torch.Tensor):
        cam_np = cam_heatmap.detach().cpu().numpy().astype(np.float32)
    else:
        cam_np = np.asarray(cam_heatmap, dtype=np.float32)

    if cam_np.shape != (img_size, img_size):
        cam_pil = Image.fromarray((np.clip(cam_np, 0.0, 1.0) * 255.0).astype(np.uint8)).resize(
            (img_size, img_size), Image.Resampling.BILINEAR
        )
        cam_np = np.asarray(cam_pil, dtype=np.float32) / 255.0

    heat_rgb = _jet_colormap(cam_np).astype(np.float32)
    base_rgb = np.asarray(cropped, dtype=np.float32)

    # Weight alpha smoothly by heatmap intensity so cool/inactive background stays clear
    eff_alpha = np.where(cam_np >= min_activation_to_tint, alpha * np.clip(cam_np, 0.25, 1.0), 0.0)
    eff_alpha = eff_alpha[..., None]
    blended = base_rgb * (1.0 - eff_alpha) + heat_rgb * eff_alpha
    return Image.fromarray(np.clip(blended, 0, 255).astype(np.uint8), mode="RGB")


def image_to_base64_png(image: Image.Image) -> str:
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")
