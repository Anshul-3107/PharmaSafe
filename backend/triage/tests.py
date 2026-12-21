"""
End-to-end DRF API integration & security tests for PharmaSafe backend.
Run via:
  python D:/PharmaSafe/backend/manage.py test triage
"""

from __future__ import annotations

import io
import secrets
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from .models import MobileSession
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
    def setUp(self):
        self.client.force_authenticate(user=get_user_model().objects.create_user("tester"))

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
        self.assertEqual(body["model_version"], settings.MODE1_VERSION)
        if settings.MODE1_VERSION == "v4":
            self.assertEqual(body["model_architecture"], "minilm_x1")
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

    def test_mode2_v4_object_rejection_preserves_red_flags(self):
        sample = PROJECT_ROOT / "datasets/mode2_ood/imagenette2-320/val/n03425413/ILSVRC2012_val_00000732.JPEG"
        if settings.MODE2_VERSION not in {"v4", "v5.1", "v5.2"} or not sample.exists():
            self.skipTest("Requires local V4 and Imagenette")
        response = self.client.post("/api/v1/mode2/analyze/", data={
            "image": _upload_image_bytes(str(sample)),
            "use_tta": "false",
            "reported_red_flags": json.dumps(["high_fever"]),
        }, format="multipart")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["model_version"], settings.MODE2_VERSION)
        self.assertEqual(body["status"], "retake_required")
        self.assertIn("skin photo", " ".join(body["quality"]["blocking_reasons"]))
        self.assertIsNone(body["top1"])
        self.assertEqual(body["top3_differential"], [])
        self.assertIsNone(body["gradcam_overlay_png_base64"])
        self.assertTrue(body["triage"]["urgency_escalated"])

    def test_mode3_analyze_real_image(self):
        m3_df = pd.read_csv(PROJECT_ROOT / "data" / "processed" / "mode3_manifest.csv")
        sample_path = m3_df[(m3_df["split"] == "test") & (m3_df.source == "oily_dry_normal")].iloc[0]["image_path"]

        res = self.client.post(
            "/api/v1/mode3/analyze/",
            data={
                "image": _upload_image_bytes(sample_path),
                "age_group": "25-36",
                "skin_type": "Oily",
                "concern": "Sun Tan, Dullness",
                "sensitive": "false",
                "return_gradcam": "true",
            },
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        body = res.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(len(body["traits"]), 9)
        self.assertEqual(
            [rule["concern"] for rule in body["routine"]["matched_reference_rules"]],
            ["Sun Tan", "Dullness"],
        )
        self.assertIn("am_routine", body["routine"])
        self.assertIn("pm_routine", body["routine"])
        self.assertTrue(len(body["gradcam_overlay_png_base64"]) > 100)

    def test_mode3_rejects_missing_face_before_routine(self):
        frame = pd.read_csv(PROJECT_ROOT / "data/processed/mode3_manifest.csv")
        path = frame[frame.split == "test"].iloc[0].image_path
        res = self.client.post("/api/v1/mode3/analyze/", data={
            "image": _upload_image_bytes(path), "return_gradcam": "true",
        }, format="multipart")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["reason"], "face_required")
        self.assertEqual(body["traits"], [])
        self.assertIsNone(body["routine"])
        self.assertIsNone(body["gradcam_overlay_png_base64"])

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
        self.assertEqual(body["mode1"]["model_version"], settings.MODE1_VERSION)
        self.assertIsNotNone(body["fusion"])
        self.assertEqual(len(body["fusion"]["fused_top3"]), 3)


@override_settings(ALLOWED_HOSTS=["*"])
class PharmaSafeSecurityTests(APITestCase):
    def setUp(self):
        self.client.force_authenticate(user=get_user_model().objects.create_user("tester"))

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


class AccountTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.credentials = {"username": "tester", "password": secrets.token_urlsafe(24)}

    def account(self, action):
        return self.client.post(f"/api/v1/auth/{action}/", self.credentials, format="json")

    def test_change_password(self):
        registered = self.account("register").json()
        url = "/api/v1/auth/change-password/"
        old = self.credentials["password"]
        new = secrets.token_urlsafe(24)

        def change(current, replacement):
            return self.client.post(url, {"password": current, "new_password": replacement}, format="json")

        self.assertEqual(change(old, new).status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + registered["token"])
        for current, replacement in [("wrong", new), (old, old), (old, "weak")]:
            self.assertEqual(change(current, replacement).status_code, 400)
        self.assertEqual(change(old, new).json(), {"changed": True})
        self.assertEqual(self.client.get("/api/v1/mode1/catalog/").status_code, 401)
        self.client.credentials()
        self.assertEqual(self.account("login").status_code, 400)
        self.credentials["password"] = new
        self.assertEqual(self.account("login").json()["account_id"], registered["account_id"])

    def test_delete_account(self):
        registered = self.account("register").json()
        url = "/api/v1/auth/delete/"
        self.assertEqual(self.client.post(url, self.credentials, format="json").status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + registered["token"])
        other = get_user_model().objects.create_user(username="other")
        self.assertEqual(self.client.post(url, {"password": "bad"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(url, {"username": "other", "password": self.credentials["password"]},
                                          format="json").status_code, 200)
        self.assertTrue(get_user_model().objects.filter(pk=other.pk).exists())
        self.assertFalse(get_user_model().objects.filter(username="tester").exists())
        self.assertFalse(MobileSession.objects.exists())
        self.assertEqual(self.client.get("/api/v1/mode1/catalog/").status_code, 401)
        self.assertEqual(self.account("login").status_code, 400)
        self.assertNotEqual(self.account("register").json()["account_id"], registered["account_id"])

    def test_diagnostics_allowlist(self):
        url = "/api/v1/diagnostics/"
        self.assertEqual(self.client.post(url, {"kind": "async"}, format="json").status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + self.account("register").json()["token"])
        with self.assertLogs("pharmasafe.alerts") as logs:
            for data in ({"kind": "private"}, {"kind": "async", "details": "private"}):
                self.assertEqual(self.client.post(url, data, format="json").status_code, 400)
            self.assertEqual(self.client.post(url, {"kind": "async"}, format="json").status_code, 200)
        self.assertEqual(len(logs.output), 1)
        self.assertNotIn("private", logs.output[0])

    def test_access(self):
        for path in ("mode1/triage", "mode2/analyze", "mode3/analyze", "fusion/analyze"):
            self.assertEqual(self.client.post(f"/api/v1/{path}/").status_code, 401)
        self.assertEqual(self.client.get("/api/v1/mode1/catalog/").status_code, 401)
        self.assertEqual(self.client.get("/api/v1/health/").status_code, 200)

    def test_session_lifecycle(self):
        catalog = "/api/v1/mode1/catalog/"
        registered = self.account("register")
        self.assertEqual(registered.status_code, 201)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + registered.json()["token"])
        self.assertEqual(self.client.get(catalog).status_code, 200)
        self.assertEqual(self.client.post("/api/v1/mode1/triage/", {"symptom_chips": ["itchy"]*31},
                                          format="json").status_code, 400)
        login = self.account("login").json()
        self.assertEqual(login["account_id"], registered.json()["account_id"])
        self.assertEqual(self.client.get(catalog).status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + login["token"])
        self.assertEqual(self.client.post("/api/v1/auth/logout/").status_code, 204)
        self.assertEqual(self.client.get(catalog).status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + self.account("login").json()["token"])
        MobileSession.objects.update(expires_at=timezone.now())
        self.assertEqual(self.client.get(catalog).status_code, 401)

    def test_password_and_login_limit(self):
        self.credentials["password"] = "1234"
        self.assertEqual(self.account("register").status_code, 400)
        for _ in range(10):
            self.assertEqual(self.account("login").status_code, 400)
        self.assertEqual(self.account("login").status_code, 429)

    def test_independent_user_quotas(self):
        from rest_framework.throttling import ScopedRateThrottle
        from unittest.mock import patch

        first = get_user_model().objects.create_user("first")
        second = get_user_model().objects.create_user("second")
        with patch.dict(ScopedRateThrottle.THROTTLE_RATES, {"vision_inference": "1/min"}):
            self.client.force_authenticate(first)
            self.assertEqual(self.client.post("/api/v1/mode2/analyze/").status_code, 400)
            self.assertEqual(self.client.post("/api/v1/fusion/analyze/").status_code, 429)
            self.client.force_authenticate(second)
            self.assertEqual(self.client.post("/api/v1/mode2/analyze/").status_code, 400)
