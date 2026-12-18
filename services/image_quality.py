"""
OpenCV-free photo quality and skin-presence gate (NumPy + PIL + SciPy).
Checks resolution, focus/blur (Laplacian variance), exposure/clipping,
and skin-tone chrominance coverage (calibrated across Fitzpatrick FST I-VI).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import laplace


@dataclass
class ImageQualityResult:
    passed: bool
    quality_grade: str  # "good" | "fair" | "poor"
    width: int
    height: int
    blur_score: float
    mean_brightness: float
    dark_clip_ratio: float
    bright_clip_ratio: float
    skin_pixel_ratio: float
    warnings: list[str]
    blocking_reasons: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _compute_skin_mask_ycbcr(rgb_small: np.ndarray) -> np.ndarray:
    """
    Inclusive YCbCr chrominance skin detector designed to avoid penalizing
    darker skin tones (Fitzpatrick V-VI) while catching non-skin/blank frames.
    rgb_small: float32 array of shape (H, W, 3) in [0, 255].
    """
    r = rgb_small[..., 0]
    g = rgb_small[..., 1]
    b = rgb_small[..., 2]

    y = 0.299 * r + 0.587 * g + 0.114 * b
    cb = 128.0 - 0.168736 * r - 0.331264 * g + 0.5 * b
    cr = 128.0 + 0.5 * r - 0.418688 * g - 0.081312 * b

    # Broad clinical skin gamut (covers light, olive, brown, and deep skin tones)
    standard_skin = (y > 25.0) & (cb >= 72.0) & (cb <= 135.0) & (cr >= 130.0) & (cr <= 185.0)
    # Warm/erythematous or deep-shadow skin tones (redness, wounds, FST V-VI)
    warm_or_deep = (y > 18.0) & (r >= g) & (cb >= 68.0) & (cb <= 138.0) & (cr >= 126.0) & (cr <= 192.0)
    return standard_skin | warm_or_deep


def assess_image_quality(
    image: Image.Image,
    mode: str = "mode2",
    min_side_hard: int = 96,
    min_side_warn: int = 224,
    blur_block_threshold: float = 18.0,
    blur_warn_threshold: float = 45.0,
) -> ImageQualityResult:
    """
    Evaluates photo quality before running Mode 2 or Mode 3 inference.
    `mode`: "mode2" (skin/wound closeup) or "mode3" (face selfie).
    """
    im = ImageOps.exif_transpose(image).convert("RGB")
    w, h = im.size
    min_side = min(w, h)

    # Downscale to max 256px for consistent Laplacian variance across camera resolutions
    scale = 256.0 / float(max(w, h))
    small_w = max(32, int(round(w * scale)))
    small_h = max(32, int(round(h * scale)))
    small_im = im.resize((small_w, small_h), Image.Resampling.BILINEAR)
    rgb = np.asarray(small_im, dtype=np.float32)

    gray = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    lap = laplace(gray)
    blur_score = float(np.var(lap))

    mean_brightness = float(gray.mean())
    dark_clip_ratio = float((gray < 15.0).mean())
    bright_clip_ratio = float((gray > 245.0).mean())

    skin_mask = _compute_skin_mask_ycbcr(rgb)
    skin_ratio = float(skin_mask.mean())

    warnings: list[str] = []
    blocking: list[str] = []

    if min_side < min_side_hard:
        blocking.append(f"Image resolution ({w}x{h}) is too small; please upload a clearer photo (at least {min_side_warn}px).")
    elif min_side < min_side_warn:
        warnings.append(f"Low image resolution ({w}x{h}); accuracy improves at >= {min_side_warn}px.")

    if blur_score < blur_block_threshold:
        blocking.append("Photo appears too blurry/out of focus. Hold the camera steady and tap to focus on the skin.")
    elif blur_score < blur_warn_threshold:
        warnings.append("Photo is slightly soft/blurry; sharper lighting and focus can improve accuracy.")

    if mean_brightness < 30.0 or dark_clip_ratio > 0.70:
        blocking.append("Photo is too dark. Move to bright indirect lighting (avoid flash glare).")
    elif mean_brightness < 55.0:
        warnings.append("Lighting is dim; brighter indirect daylight is recommended.")

    if mean_brightness > 235.0 or bright_clip_ratio > 0.55:
        # A white background can dominate the frame even with a well-lit subject.
        center = gray[small_h // 4:3 * small_h // 4, small_w // 4:3 * small_w // 4]
        if mode == "mode2" and bright_clip_ratio > 0.55 and (center > 245).mean() < 0.30:
            blocking.append(
                "A bright background fills much of the photo. Move closer or crop the "
                "background so the affected skin fills the frame."
            )
        else:
            blocking.append("Photo is severely overexposed/washed out. Avoid direct harsh flash or glare.")
    elif mean_brightness > 210.0 or bright_clip_ratio > 0.30:
        warnings.append("Highlights are bright; avoid direct flash reflection on skin.")

    min_skin_warn = 0.12 if mode == "mode3" else 0.08
    if skin_ratio < 0.02:
        blocking.append("No clear skin area detected in the photo. Frame the affected skin or face clearly.")
    elif skin_ratio < min_skin_warn:
        warnings.append("Skin fills only a small part of the frame; moving slightly closer may help.")

    passed = len(blocking) == 0
    if not passed:
        grade = "poor"
    elif len(warnings) > 0:
        grade = "fair"
    else:
        grade = "good"

    return ImageQualityResult(
        passed=passed,
        quality_grade=grade,
        width=w,
        height=h,
        blur_score=round(blur_score, 2),
        mean_brightness=round(mean_brightness, 2),
        dark_clip_ratio=round(dark_clip_ratio, 4),
        bright_clip_ratio=round(bright_clip_ratio, 4),
        skin_pixel_ratio=round(skin_ratio, 4),
        warnings=warnings,
        blocking_reasons=blocking,
    )
