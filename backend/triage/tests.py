"""
End-to-end DRF API integration & security tests for PharmaSafe backend.
Run via:
  python D:/PharmaSafe/backend/manage.py test triage
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import pandas as pd
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def _upload_image_bytes(img_path: str, name: str = "sample.jpg") -> SimpleUploadedFile:
    with open(img_path, "rb") as f:
        raw = f.read()
    return SimpleUploadedFile(name=name, content=raw, content_type="image/jpeg")


def _blank_image_upload() -> SimpleUploadedFile:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (5, 5, 5)).save(buf, format="JPEG")
    return SimpleUploadedFile(name="dark.jpg", content=buf.getvalue(), content_type="image/jpeg")


@override_settings(ALLOWED_HOSTS=["*"])
class PharmaSafeAPITests(APITestCase):
    def test_health_and_catalog(self):
        res_h = self.client.get("/api/v1/health/")
        self.assertEqual(res_h.status_code, status.HTTP_200_OK)
        self.assertEqual(res_h.json()["status"], "ok")
        self.assertIn("mode1", res_h.json()["registered_versions"])
        self.assertIn("mode2", res_h.json()["registered_versions"])
        self.assertIn("mode3", res_h.json()["registered_versions"])

        res_c = self.client.get("/api/v1/mode1/catalog/")
        self.assertEqual(res_c.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(res_c.json()["symptom_chips"]), 25)
        self.assertIn("mode3_quiz_options", res_c.json())

    def test_mode1_triage_and_emergency_override(self):
        res = self.client.post(
            "/api/v1/mode1/triage/",
            data={
                "symptom_text": "itchy circular scaly rash on my inner thigh",
                "symptom_chips": ["itchy", "ring_border"],
                "body_part": "groin_folds",
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        body = res.json()
        self.assertEqual(body["top1"]["label"], "fungal_ringworm")
        self.assertEqual(body["recommended_next_mode"], "mode2_photo_scan")

        res_emerg = self.client.post(
            "/api/v1/mode1/triage/",
            data={
                "symptom_text": "sudden hives",
                "symptom_chips": ["hives_welts"],
                "reported_red_flags": ["difficulty_breathing_or_swallowing"],
            },
            format="json",
        )
        self.assertEqual(res_emerg.status_code, status.HTTP_200_OK)
        self.assertEqual(res_emerg.json()["status"], "emergency_override")
        self.assertEqual(res_emerg.json()["recommended_next_mode"], "emergency_911")

    def test_mode2_analyze_real_image_and_quality_reject(self):
        res_bad = self.client.post(
            "/api/v1/mode2/analyze/",
            data={"image": _blank_image_upload()},
            format="multipart",
        )
        self.assertEqual(res_bad.status_code, status.HTTP_200_OK)
        self.assertEqual(res_bad.json()["status"], "retake_required")

        m2_df = pd.read_csv(PROJECT_ROOT / "data" / "processed" / "mode2_manifest.csv")
        sample_path = m2_df[m2_df["split"] == "test"].iloc[0]["image_path"]

        res_ok = self.client.post(
            "/api/v1/mode2/analyze/",
            data={
                "image": _upload_image_bytes(sample_path),
                "return_gradcam": "true",
                "reported_red_flags": json.dumps(["high_fever"]),
            },
            format="multipart",
        )
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
        body = res_ok.json()
        self.assertIn(body["status"], ("confident", "moderate_confidence", "uncertain"))
        self.assertEqual(len(body["top3_differential"]), 3)
        self.assertTrue(body["triage"]["urgency_escalated"])
        self.assertTrue(len(body["gradcam_overlay_png_base64"]) > 100)

    def test_mode3_analyze_real_image(self):
        m3_df = pd.read_csv(PROJECT_ROOT / "data" / "processed" / "mode3_manifest.csv")
        sample_path = m3_df[m3_df["split"] == "test"].iloc[0]["image_path"]

        res = self.client.post(
            "/api/v1/mode3/analyze/",
            data={
                "image": _upload_image_bytes(sample_path),
                "age_group": "25-36",
                "skin_type": "Oily",
                "sensitive": "false",
                "return_gradcam": "true",
            },
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        body = res.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(len(body["traits"]), 9)
        self.assertIn("am_routine", body["routine"])
        self.assertIn("pm_routine", body["routine"])
        self.assertTrue(len(body["gradcam_overlay_png_base64"]) > 100)

    def test_fusion_mode1_and_mode2(self):
        m2_df = pd.read_csv(PROJECT_ROOT / "data" / "processed" / "mode2_manifest.csv")
        sample_path = m2_df[m2_df["split"] == "test"].iloc[0]["image_path"]

        res = self.client.post(
            "/api/v1/fusion/analyze/",
            data={
                "image": _upload_image_bytes(sample_path),
                "symptom_text": "itchy scaly ring-shaped rash",
                "symptom_chips": json.dumps(["itchy", "ring_border"]),
                "body_part": "arms_legs",
                "return_gradcam": "false",
            },
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        body = res.json()
        self.assertEqual(body["mode"], "fusion_mode1_mode2")
        self.assertIsNotNone(body["fusion"])
        self.assertEqual(len(body["fusion"]["fused_top3"]), 3)


@override_settings(ALLOWED_HOSTS=["*"])
class PharmaSafeSecurityTests(APITestCase):
    def test_api_key_enforcement_when_configured(self):
        with override_settings(PHARMASAFE_API_KEY="test-secret-api-key-123"):
            res_no_key = self.client.get("/api/v1/mode1/catalog/")
            self.assertEqual(res_no_key.status_code, status.HTTP_403_FORBIDDEN)

            res_bad_key = self.client.get("/api/v1/mode1/catalog/", HTTP_X_API_KEY="wrong-key")
            self.assertEqual(res_bad_key.status_code, status.HTTP_403_FORBIDDEN)

            res_ok = self.client.get("/api/v1/mode1/catalog/", HTTP_X_API_KEY="test-secret-api-key-123")
            self.assertEqual(res_ok.status_code, status.HTTP_200_OK)

    def test_health_hides_hardware_details_in_prod(self):
        with override_settings(DEBUG=False):
            res = self.client.get("/api/v1/health/")
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            body = res.json()
            self.assertNotIn("device", body)
            self.assertNotIn("cuda_available", body)
            self.assertNotIn("models_loaded", body)

    def test_input_caps_and_invalid_upload_rejected(self):
        res_long = self.client.post(
            "/api/v1/mode1/triage/",
            data={"symptom_text": "a" * 2005},
            format="json",
        )
        self.assertEqual(res_long.status_code, status.HTTP_400_BAD_REQUEST)

        fake_svg = SimpleUploadedFile(
            name="payload.svg",
            content=b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
            content_type="image/svg+xml",
        )
        res_svg = self.client.post("/api/v1/mode2/analyze/", data={"image": fake_svg}, format="multipart")
        self.assertEqual(res_svg.status_code, status.HTTP_400_BAD_REQUEST)

        # In DEBUG=False, skip_quality_gate cannot bypass the quality gate on a dark tiny photo
        with override_settings(DEBUG=False):
            res_skip = self.client.post(
                "/api/v1/mode2/analyze/",
                data={"image": _blank_image_upload(), "skip_quality_gate": "true"},
                format="multipart",
            )
            self.assertEqual(res_skip.status_code, status.HTTP_200_OK)
            self.assertEqual(res_skip.json()["status"], "retake_required")
