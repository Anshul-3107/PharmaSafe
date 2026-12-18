from threading import Event
from unittest.mock import Mock, patch

import torch
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient

from services.integrity import IntegrityError, ROOT, verified_file
from .inference import Busy, DeadlineExceeded, InferenceLane, text, vision
from . import model_registry
from .views import FusionAnalyzeView, Mode1TriageView, Mode2AnalyzeView, Mode3AnalyzeView


class InferenceTests(SimpleTestCase):
    @override_settings(ENVIRONMENT="production", MODE2_VERSION="v4")
    def test_mode2_production_stays_on_v3(self):
        self.assertFalse(model_registry.use_mode2_v4())
        self.assertEqual(model_registry.get_active_manifest()["mode2"]["version"], "v3")

    @override_settings(ENVIRONMENT="development", MODE2_VERSION="v3")
    def test_mode2_explicit_rollback(self):
        self.assertFalse(model_registry.use_mode2_v4())

    def test_bright_background_still_requires_retake(self):
        from PIL import Image
        from services.image_quality import assess_image_quality

        photo = Image.new("RGB", (256, 256), "white")
        photo.paste((192, 134, 110), (60, 60, 196, 196))
        quality = assess_image_quality(photo)
        self.assertFalse(quality.passed)
        self.assertIn("bright background", " ".join(quality.blocking_reasons))

    @override_settings(ENVIRONMENT="production", MODE1_VERSION="v4")
    def test_production_ignores_development_selection(self):
        self.assertEqual(model_registry.get_active_manifest()["mode1"]["version"], "v1")
        with patch.object(model_registry, "Mode1TriageEngine") as engine:
            model_registry._build_mode1()
            engine.assert_called_once_with()

    @override_settings(ENVIRONMENT="development", MODE1_VERSION="v4")
    def test_invalid_candidate_never_deserialized(self):
        self.assertEqual(model_registry.get_active_manifest()["mode1"]["version"], "v4")
        with patch("pathlib.Path.read_bytes", return_value=b"invalid"), patch("joblib.load") as load:
            with self.assertLogs("services.integrity", level="ERROR"):
                with self.assertRaises(IntegrityError):
                    model_registry._build_mode1()
            load.assert_not_called()

    def test_queue_rejection_is_final_even_if_clock_is_before_deadline(self):
        lane = InferenceLane("early-wakeup", waiting=1, queue_seconds=.01, total_seconds=1)
        release = Event()
        skipped = Mock()
        try:
            lane.executor.submit(release.wait, 5)
            # Let the real timed wait expire while the worker still sees time left.
            with patch("triage.inference.monotonic", return_value=1):
                with self.assertRaises(Busy):
                    lane.run(lambda: skipped)
                release.set()
                lane.executor.submit(lambda: None).result(timeout=2)
            skipped.assert_not_called()
            self.assertEqual(lane.run(lambda: lambda: 42), 42)
        finally:
            release.set()
            lane.executor.shutdown()

    def test_timeout_does_not_free_running_slot_or_run_expired_jobs(self):
        lane = InferenceLane("test", waiting=1, queue_seconds=.1, total_seconds=.2)
        release = Event()
        skipped = Mock()
        prepare = Mock()
        try:
            with self.assertRaises(DeadlineExceeded):
                lane.run(lambda: lambda: release.wait(5))
            with self.assertRaises(Busy):
                lane.run(lambda: skipped)
            with self.assertRaises(Busy):
                lane.run(prepare)
            prepare.assert_not_called()
            release.set()
            lane.executor.submit(lambda: None).result(timeout=2)
            skipped.assert_not_called()
            self.assertEqual(lane.run(lambda: lambda: 42), 42)
        finally:
            release.set()
            lane.executor.shutdown()

    def test_shared_vision_capacity(self):
        for view in (Mode2AnalyzeView, Mode3AnalyzeView, FusionAnalyzeView):
            self.assertIs(view.lane, vision)
        self.assertIs(Mode1TriageView.lane, text)
        self.assertIsNot(text, vision)

    def test_modified_asset_rejected_before_loading(self):
        path = ROOT / "artifacts/production_models.json"
        with patch("pathlib.Path.read_bytes", return_value=b"changed"):
            with self.assertLogs("services.integrity", level="ERROR"):
                with self.assertRaises(IntegrityError):
                    verified_file(path)

    def test_worker_errors_and_recovery(self):
        client = APIClient()
        client.force_authenticate(user=Mock(pk=2345, is_authenticated=True))
        for error, code in [(Busy(), 503), (DeadlineExceeded(), 504),
                            (torch.cuda.OutOfMemoryError(), 503), (IntegrityError(), 503)]:
            with patch.object(Mode2AnalyzeView, "analyze", side_effect=error):
                response = client.post("/api/v1/mode2/analyze/")
                self.assertEqual(response.status_code, code)
                if code == 503:
                    self.assertIn("Retry-After", response)
        self.assertEqual(client.post("/api/v1/mode2/analyze/").status_code, 400)
