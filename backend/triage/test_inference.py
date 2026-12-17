from threading import Event
from unittest.mock import Mock, patch

import torch
from django.test import SimpleTestCase
from rest_framework.test import APIClient

from services.integrity import IntegrityError, ROOT, verified_file
from .inference import Busy, DeadlineExceeded, InferenceLane, text, vision
from .views import FusionAnalyzeView, Mode1TriageView, Mode2AnalyzeView, Mode3AnalyzeView


class InferenceTests(SimpleTestCase):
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
