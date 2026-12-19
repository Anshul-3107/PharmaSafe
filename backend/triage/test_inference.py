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
    def isolated_predictor(self):
        """Exercise the real decision logic without requiring private weights in CI."""
        from services.mode2_predictor import Mode2Predictor
        from torchvision import transforms
        p = Mode2Predictor.__new__(Mode2Predictor)
        p.version = "v5.2"
        p.device = "cpu"
        p.img_size = 32
        p.eval_tf = transforms.Compose([transforms.ToTensor(), torch.nn.Identity()])
        p.tta_hflip = True
        p.temperature_tta = p.temperature_single = 1.
        p.uncertain_threshold = .6
        p.high_conf_threshold = .7
        p.class_names = [str(i) for i in range(16)] + ["healthy_skin"]
        p.num_classes = len(p.class_names)
        p.model = Mock()
        p.adapter = {}
        p.skin_gate = p.semantic_gate = None
        p.computer_check = Mock()
        return p

    def test_healthy_requires_base_and_full_frame_support(self):
        from PIL import Image
        predictor = self.isolated_predictor()
        image = Image.new("RGB", (400, 300))
        features = torch.ones((1, 2))
        positive = torch.tensor([[0.] * 16 + [40.]])
        negative = torch.zeros_like(positive)
        base = Mock()
        base.classifier = [None, None, Mock(return_value=negative)]
        with patch.object(predictor, "model", base), \
                patch.object(predictor, "_encode", return_value=features) as encode, \
                patch.object(predictor, "_adapt", return_value=(negative, None)) as adapt:
            self.assertFalse(predictor._healthy_supported(image, features))
            encode.assert_not_called()
            base.classifier[2].return_value = positive
            self.assertFalse(predictor._healthy_supported(image, features))
            adapt.return_value = (positive, None)
            self.assertTrue(predictor._healthy_supported(image, features))

    def test_face_framing(self):
        import numpy as np
        from services.face_gate import framing_issue
        face = np.array([[20, 10, 60, 80, 35, 35, 65, 35, 50, 50, 40, 70, 60, 70, .98]])
        self.assertIsNone(framing_issue(face, 100))
        self.assertIsNotNone(framing_issue(None, 100))
        self.assertIsNotNone(framing_issue(np.vstack([face, face]), 100))
        self.assertIsNotNone(framing_issue(face, 300))
        face[0, 8] = 75
        self.assertIsNotNone(framing_issue(face, 100))

    def test_reported_injury_prevents_healthy_result(self):
        from PIL import Image
        predictor = self.isolated_predictor()
        logits = torch.tensor([[0.] * 16 + [20.]])
        with patch.object(predictor, "skin_gate", None), \
                patch.object(predictor, "computer_check", return_value=False), \
                patch.object(predictor, "semantic_gate", None), \
                patch.object(predictor, "adapter", None), \
                patch.object(predictor, "model", return_value=logits):
            for kwargs in (dict(reported_injury=True), dict(reported_red_flags=["high_fever"])):
                result = predictor.predict(Image.new("RGB", (320, 320)), skip_quality_gate=True, **kwargs)
                self.assertEqual(result["reason"], "reported_concern")
                self.assertIsNone(result["top1"])
                self.assertFalse(result["top3_differential"])
                self.assertFalse(result["triage"]["otc_guidance"])
                self.assertIsNone(result["gradcam_overlay_png_base64"])
                self.assertEqual(result["triage"]["urgency_escalated"], "reported_red_flags" in kwargs)

    def test_face_gate_cannot_be_bypassed(self):
        from PIL import Image
        from services.mode3_predictor import Mode3Predictor
        predictor = Mode3Predictor.__new__(Mode3Predictor)
        predictor.version = "test"
        predictor.frame = Mock()
        predictor.face_gate = Mock(return_value="No face")
        predictor.to_tensor = Mock()
        result = predictor.predict(Image.new("RGB", (320, 320)), quiz={}, skip_quality_gate=True)
        self.assertEqual(result["reason"], "face_required")
        predictor.to_tensor.assert_not_called()

    @override_settings(ENVIRONMENT="development", MODE2_VERSION="v5.2")
    def test_skin_gate_blocks_before_medical_inference(self):
        from PIL import Image
        from services.image_quality import assess_image_quality

        self.assertEqual(model_registry.get_active_manifest()["mode2"]["version"], "v5.2")
        predictor = self.isolated_predictor()
        image = Image.new("RGB", (320, 320))
        quality = assess_image_quality(image)
        quality.passed = True
        with patch("services.mode2_predictor.assess_image_quality", return_value=quality), \
                patch.object(predictor, "skin_gate", return_value=False) as gate, \
                patch.object(predictor, "_encode") as encode, \
                patch.object(predictor, "eval_tf") as transform:
            result = predictor.predict(image, skip_quality_gate=True, reported_red_flags=["high_fever"])
        gate.assert_called_once()
        transform.assert_not_called()
        encode.assert_not_called()
        self.assertEqual(result["reason"], "unsupported_photo")
        self.assertIsNone(result["top1"])
        self.assertFalse(result["top3_differential"])
        self.assertIsNone(result["gradcam_overlay_png_base64"])
        self.assertTrue(result["triage"]["urgency_escalated"])
        self.assertFalse(result["triage"]["otc_guidance"])

    @override_settings(ENVIRONMENT="production", MODE2_VERSION="v3")
    def test_mode2_production_rollback(self):
        self.assertFalse(model_registry.use_mode2_v4())
        self.assertEqual(model_registry.get_active_manifest()["mode2"]["version"], "v3")

    @override_settings(ENVIRONMENT="development", MODE2_VERSION="v3")
    def test_mode2_explicit_rollback(self):
        self.assertFalse(model_registry.use_mode2_v4())

    def test_computer_blocks_scan_even_with_quality_bypass(self):
        from PIL import Image
        predictor = self.isolated_predictor()
        with patch.object(predictor, "skin_gate", None), patch.object(predictor, "semantic_gate", None), \
                patch.object(predictor, "computer_check", return_value=True) as check:
            check.inspect.return_value = (True, .99)
            result = predictor.predict(
                Image.new("RGB", (320, 320)), skip_quality_gate=True,
                reported_red_flags=["high_fever"],
            )
        self.assertEqual(result["reason"], "computer_photo")
        self.assertIn("laptop", result["quality"]["blocking_reasons"][0])
        self.assertTrue(result["triage"]["urgency_escalated"])
        self.assertIsNone(result["gradcam_overlay_png_base64"])
        self.assertFalse(result["triage"]["otc_guidance"])
        self.assertFalse(result["top3_differential"])

    def test_uncertain_photo_has_no_diagnosis_or_treatment(self):
        from PIL import Image
        predictor = self.isolated_predictor()
        probs = torch.tensor([[.193, .176, .161] + [.47 / 14] * 14])
        with patch.object(predictor, "skin_gate", None), patch.object(predictor, "computer_check", return_value=False), \
                patch.object(predictor, "semantic_gate", None), \
                patch.object(predictor, "adapter", None), \
                patch.object(predictor, "model", return_value=probs.log()):
            result = predictor.predict(Image.new("RGB", (320, 320)), skip_quality_gate=True)
        self.assertEqual(result["status"], "retake_required")
        self.assertEqual(result["reason"], "inconclusive")
        self.assertIsNone(result["top1"])
        self.assertFalse(result["top3_differential"])
        self.assertIsNone(result["gradcam_overlay_png_base64"])
        self.assertFalse(result["triage"]["first_aid_and_care"])
        self.assertFalse(result["triage"]["otc_guidance"])
        self.assertFalse(result["triage"]["contagious_note"])

    @override_settings(ENVIRONMENT="production", MODE2_VERSION="v5.2")
    def test_production_uses_skin_gate(self):
        self.assertEqual(model_registry.get_active_manifest()["mode2"]["version"], "v5.2")
        with patch.object(model_registry, "_mode2_predictor", None), patch.object(model_registry, "Mode2Predictor") as ctor:
            model_registry.get_mode2_predictor()
            self.assertTrue(ctor.call_args.kwargs["use_skin_gate"])
            self.assertTrue(ctor.call_args.kwargs["use_hybrid"])

    @override_settings(ENVIRONMENT="development", MODE2_VERSION="v5.1")
    def test_hybrid_rejection_precedes_disease_head(self):
        from PIL import Image
        from services.image_quality import assess_image_quality

        self.assertEqual(model_registry.get_active_manifest()["mode2"]["version"], "v5.1")
        predictor = self.isolated_predictor()
        image = Image.new("RGB", (320, 320))
        quality = assess_image_quality(image)
        quality.passed = True
        quality.blocking_reasons.clear()
        with patch("services.mode2_predictor.assess_image_quality", return_value=quality), \
                patch.object(predictor, "skin_gate", None), \
                patch.object(predictor, "adapter", {"threshold": -1.0}), \
                patch.object(predictor, "semantic_gate", return_value=torch.tensor([False])) as gate, \
                patch.object(predictor.computer_check, "inspect", return_value=(False, .91)), \
                patch.object(predictor, "_encode", return_value=torch.ones(1, 2)), \
                patch.object(predictor, "_scores", return_value=torch.tensor([[1., 0.]])), \
                patch.object(predictor, "_adapt") as classify:
            result = predictor.predict(image, reported_red_flags=["high_fever"])
        gate.assert_called_once()
        classify.assert_not_called()
        self.assertEqual(result["reason"], "insufficient_skin")
        self.assertTrue(result["triage"]["urgency_escalated"])
        self.assertFalse(result["triage"]["otc_guidance"])
        self.assertIsNone(result["top1"])
        self.assertIsNone(result["gradcam_overlay_png_base64"])

    def test_bright_background_still_requires_retake(self):
        from PIL import Image
        from services.image_quality import assess_image_quality

        photo = Image.new("RGB", (256, 256), "white")
        photo.paste((192, 134, 110), (60, 60, 196, 196))
        quality = assess_image_quality(photo)
        self.assertFalse(quality.passed)
        self.assertIn("bright background", " ".join(quality.blocking_reasons))

    @override_settings(ENVIRONMENT="production", MODE1_VERSION="v4")
    def test_production_uses_text_v4(self):
        self.assertEqual(model_registry.get_active_manifest()["mode1"]["version"], "v4")

    @override_settings(ENVIRONMENT="production", MODE1_VERSION="v1")
    def test_production_text_rollback(self):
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
