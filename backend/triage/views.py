"""
REST API views for PharmaSafe Mode 1, Mode 2 (+ Grad-CAM), Mode 3 (+ Grad-CAM + Routine),
and Mode 1+2 fusion.
"""

from __future__ import annotations

import warnings

import torch
from django.conf import settings
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from services import Mode1TriageEngine

from services.integrity import IntegrityError
from .inference import InferenceView, text, unavailable
from .model_registry import (
    get_active_manifest,
    loaded_status,
    run_fusion_analysis,
    run_mode1_triage,
    run_mode2_analysis,
    run_mode3_analysis,
)
from .serializers import (
    FusionAnalyzeSerializer,
    Mode1TriageSerializer,
    Mode2AnalyzeSerializer,
    Mode3AnalyzeSerializer,
    parse_optional_bool,
    parse_string_list,
)

ALLOWED_RASTER_FORMATS = {"JPEG", "PNG", "WEBP", "BMP", "MPO"}
MAX_PIXELS = int(getattr(settings, "PHARMASAFE_MAX_IMAGE_PIXELS", 25_000_000))


def _decode_uploaded_image(uploaded_file) -> Image.Image:
    uploaded_file.seek(0)
    prev_limit = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(uploaded_file) as im:
                if im.format and im.format.upper() not in ALLOWED_RASTER_FORMATS:
                    raise UnidentifiedImageError(f"Unsupported format: {im.format}")
                w, h = im.size
                if w <= 0 or h <= 0 or (w * h) > MAX_PIXELS:
                    raise Image.DecompressionBombError("Image dimensions exceed safety limit.")
                # Convert to RGB to strip EXIF/metadata and enforce deterministic 3-channel input
                return ImageOps.exif_transpose(im).convert("RGB")
    finally:
        Image.MAX_IMAGE_PIXELS = prev_limit


def _effective_skip_quality_gate(requested: bool) -> bool:
    # Only allow bypassing quality gate in local DEBUG mode; never trust client override in prod
    return bool(requested and settings.DEBUG)


@require_GET
def readiness(request):
    """No inference, model downloads, user data or diagnostic detail on probes."""
    if all(loaded_status().values()):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                if cursor.fetchone() == (1,):
                    return JsonResponse({"status": "ready"})
        except DatabaseError:
            pass
    return JsonResponse({"status": "unavailable"}, status=503)


class HealthView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        try:
            manifest = get_active_manifest()
        except IntegrityError:
            return unavailable("Model registry unavailable.", 60)
        payload = {
            "status": "ok",
            "service": "pharmasafe-api",
            "registered_versions": {
                k: v.get("version") for k, v in manifest.items() if isinstance(v, dict)
            },
        }
        if settings.DEBUG:
            payload["cuda_available"] = torch.cuda.is_available()
            payload["device"] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"
            payload["models_loaded"] = loaded_status()
        return Response(payload)


class Mode1CatalogView(APIView):

    def get(self, request):
        catalog = Mode1TriageEngine.get_chip_catalog()
        catalog["mode3_quiz_options"] = {
            "age_groups": ["14-18", "19-24", "25-36", "37-45", "45+"],
            "skin_types": ["Normal", "Dry", "Oily", "Combination"],
            "concerns": [
                "Acne",
                "Whiteheads / Blackheads",
                "Dark Spots",
                "Hyperpigmentation",
                "Dullness",
                "Sun Tan",
                "Redness",
                "Open Pores",
                "Dark Circles",
                "Wrinkles",
            ],
        }
        return Response(catalog)


class Mode1TriageView(InferenceView):
    lane = text
    throttle_scope = "triage_text"
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    @staticmethod
    def analyze(payload):
        chips = parse_string_list(payload, "symptom_chips", max_items=30)
        flags = parse_string_list(payload, "reported_red_flags", max_items=20)
        data = payload.dict() if hasattr(payload, "dict") else dict(payload)
        data.update(symptom_chips=chips, reported_red_flags=flags)

        serializer = Mode1TriageSerializer(data=data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        vd = serializer.validated_data
        result = run_mode1_triage(
            symptom_text=vd.get("symptom_text", ""),
            symptom_chips=vd.get("symptom_chips", []),
            body_part=vd.get("body_part", "unspecified"),
            duration_days=vd.get("duration_days"),
            reported_red_flags=vd.get("reported_red_flags", []),
            pregnant_or_nursing=vd.get("pregnant_or_nursing", False),
        )
        http_code = (
            status.HTTP_400_BAD_REQUEST
            if result.get("status") == "insufficient_input"
            else status.HTTP_200_OK
        )
        return Response(result, status=http_code)


class Mode2AnalyzeView(InferenceView):
    throttle_scope = "vision_inference"
    parser_classes = [MultiPartParser, FormParser]

    @staticmethod
    def analyze(payload):
        serializer = Mode2AnalyzeSerializer(data=payload)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        vd = serializer.validated_data
        try:
            pil_img = _decode_uploaded_image(vd["image"])
        except (UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning, OSError):
            return Response(
                {"image": ["Invalid, unsupported, or oversized image file."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        red_flags = parse_string_list(payload, "reported_red_flags", max_items=20)
        result = run_mode2_analysis(
            pil_img,
            reported_injury=vd["reported_injury"],
            use_tta=vd.get("use_tta"),
            return_gradcam=vd.get("return_gradcam", True),
            reported_red_flags=red_flags,
            skip_quality_gate=_effective_skip_quality_gate(vd.get("skip_quality_gate", False)),
        )
        return Response(result, status=status.HTTP_200_OK)


class Mode3AnalyzeView(InferenceView):
    throttle_scope = "vision_inference"
    parser_classes = [MultiPartParser, FormParser]

    @staticmethod
    def analyze(payload):
        serializer = Mode3AnalyzeSerializer(data=payload)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        vd = serializer.validated_data
        try:
            pil_img = _decode_uploaded_image(vd["image"])
        except (UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning, OSError):
            return Response(
                {"image": ["Invalid, unsupported, or oversized image file."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        sensitive_val = vd.get("sensitive")
        if sensitive_val is None and "sensitive" in payload:
            sensitive_val = parse_optional_bool(payload.get("sensitive"))

        quiz = {
            "age_group": vd.get("age_group") or None,
            "skin_type": vd.get("skin_type") or None,
            "sensitive": sensitive_val,
            "concern": vd.get("concern") or None,
            "pregnant_or_nursing": vd.get("pregnant_or_nursing", False),
        }
        result = run_mode3_analysis(
            pil_img,
            quiz=quiz,
            return_gradcam=vd.get("return_gradcam", True),
            gradcam_trait=vd.get("gradcam_trait") or None,
            skip_quality_gate=_effective_skip_quality_gate(vd.get("skip_quality_gate", False)),
        )
        return Response(result, status=status.HTTP_200_OK)


class FusionAnalyzeView(InferenceView):
    throttle_scope = "vision_inference"
    parser_classes = [MultiPartParser, FormParser]

    @staticmethod
    def analyze(payload):
        serializer = FusionAnalyzeSerializer(data=payload)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        vd = serializer.validated_data
        try:
            pil_img = _decode_uploaded_image(vd["image"])
        except (UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning, OSError):
            return Response(
                {"image": ["Invalid, unsupported, or oversized image file."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        chips = parse_string_list(payload, "symptom_chips", max_items=30)
        red_flags = parse_string_list(payload, "reported_red_flags", max_items=20)

        result = run_fusion_analysis(
            pil_img,
            mode1_kwargs={
                "symptom_text": vd.get("symptom_text", ""),
                "symptom_chips": chips,
                "body_part": vd.get("body_part", "unspecified"),
                "duration_days": vd.get("duration_days"),
                "reported_red_flags": red_flags,
                "pregnant_or_nursing": vd.get("pregnant_or_nursing", False),
            },
            mode2_kwargs={
                "reported_injury": vd["reported_injury"],
                "use_tta": vd.get("use_tta"),
                "return_gradcam": vd.get("return_gradcam", True),
                "reported_red_flags": red_flags,
                "skip_quality_gate": _effective_skip_quality_gate(vd.get("skip_quality_gate", False)),
            },
        )
        return Response(result, status=status.HTTP_200_OK)
