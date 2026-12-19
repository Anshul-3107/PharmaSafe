"""
DRF request serializers and multipart/JSON parsing helpers for PharmaSafe API.
"""

from __future__ import annotations

import json
from typing import Any

from rest_framework import serializers

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def parse_string_list(raw_data: Any, field_name: str, max_items: int = 30) -> list[str]:
    """
    Accepts list[str] (JSON), repeated form fields (QueryDict.getlist),
    a JSON-encoded array string, or a comma-separated string.
    """
    if not hasattr(raw_data, "get"):
        raise serializers.ValidationError("Expected an object.")
    items = raw_data.getlist(field_name) if hasattr(raw_data, "getlist") else []
    val = items if len(items) > 1 else raw_data.get(field_name)
    if val is None or val == "":
        return []
    if isinstance(val, str):
        try:
            val = json.loads(val) if val.strip().startswith("[") else val.split(",")
        except json.JSONDecodeError:
            raise serializers.ValidationError({field_name: "Invalid list."})
    if not isinstance(val, list) or len(val) > max_items or any(
        not isinstance(item, str) or not item.strip() or len(item) > 64 for item in val
    ):
        raise serializers.ValidationError({field_name: "Invalid or oversized list."})
    return [item.strip() for item in val]


def parse_optional_bool(raw_val: Any) -> bool | None:
    if raw_val is None or raw_val == "":
        return None
    if isinstance(raw_val, bool):
        return raw_val
    s = str(raw_val).strip().lower()
    if s in {"true", "1", "yes", "y"}:
        return True
    if s in {"false", "0", "no", "n"}:
        return False
    return None


class Mode1TriageSerializer(serializers.Serializer):
    symptom_text = serializers.CharField(required=False, allow_blank=True, max_length=2000, default="")
    symptom_chips = serializers.ListField(
        child=serializers.CharField(max_length=64),
        required=False,
        max_length=30,
        default=list,
    )
    body_part = serializers.CharField(required=False, allow_blank=True, max_length=256, default="unspecified")
    duration_days = serializers.FloatField(required=False, allow_null=True, min_value=0.0, max_value=3650.0)
    reported_red_flags = serializers.ListField(
        child=serializers.CharField(max_length=64),
        required=False,
        max_length=20,
        default=list,
    )
    pregnant_or_nursing = serializers.BooleanField(required=False, default=False)


class BaseImageUploadSerializer(serializers.Serializer):
    image = serializers.ImageField(required=True)

    def validate_image(self, img):
        max_bytes = 12 * 1024 * 1024  # 12 MB
        if img.size > max_bytes:
            raise serializers.ValidationError("Image exceeds maximum allowed size of 12 MB.")
        name = (getattr(img, "name", "") or "").lower()
        if "." in name:
            ext = "." + name.rsplit(".", 1)[-1]
            if ext not in ALLOWED_IMAGE_EXTENSIONS:
                raise serializers.ValidationError("Unsupported image extension; upload JPEG, PNG, WEBP, or BMP.")
        return img


class Mode2AnalyzeSerializer(BaseImageUploadSerializer):
    reported_injury = serializers.BooleanField(required=False, default=False)
    use_tta = serializers.BooleanField(required=False, allow_null=True, default=None)
    return_gradcam = serializers.BooleanField(required=False, default=True)
    skip_quality_gate = serializers.BooleanField(required=False, default=False)


class Mode3AnalyzeSerializer(BaseImageUploadSerializer):
    age_group = serializers.CharField(required=False, allow_blank=True, max_length=32, default="")
    skin_type = serializers.CharField(required=False, allow_blank=True, max_length=32, default="")
    sensitive = serializers.BooleanField(required=False, allow_null=True, default=None)
    concern = serializers.CharField(required=False, allow_blank=True, max_length=256, default="")
    pregnant_or_nursing = serializers.BooleanField(required=False, default=False)
    return_gradcam = serializers.BooleanField(required=False, default=True)
    gradcam_trait = serializers.CharField(required=False, allow_blank=True, max_length=64, default="")
    skip_quality_gate = serializers.BooleanField(required=False, default=False)


class FusionAnalyzeSerializer(BaseImageUploadSerializer):
    reported_injury = serializers.BooleanField(required=False, default=False)
    symptom_text = serializers.CharField(required=False, allow_blank=True, max_length=2000, default="")
    body_part = serializers.CharField(required=False, allow_blank=True, max_length=256, default="unspecified")
    duration_days = serializers.FloatField(required=False, allow_null=True, min_value=0.0, max_value=3650.0)
    pregnant_or_nursing = serializers.BooleanField(required=False, default=False)
    use_tta = serializers.BooleanField(required=False, allow_null=True, default=None)
    return_gradcam = serializers.BooleanField(required=False, default=True)
    skip_quality_gate = serializers.BooleanField(required=False, default=False)
