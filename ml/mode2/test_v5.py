import unittest
from unittest.mock import Mock

import pandas as pd
import torch

from ml.mode2.compare_backbones import compare
from ml.mode2.evaluate_v5 import audit, summarize
from ml.mode2.semantic_gate import sufficient_coverage
from services.mode2_predictor import Mode2Predictor
from services.photo_validation import supported_photo


class ValidationTests(unittest.TestCase):
    def test_hybrid_does_not_recover_v4_rejections(self):
        from ml.mode2.hybrid_rules import decide, HYBRID_RULE
        rows = pd.DataFrame(dict(v4=[False, True, True, True, True],
                                 rel=[1., -.3, 2., .1, -.8], peak=[.1, .1, .98, .4, .1],
                                 coverage=[True, False, False, False, True]))
        checked, accepted = decide(rows, HYBRID_RULE)
        self.assertEqual(checked.tolist(), [False, True, True, False, True])
        self.assertEqual(accepted.tolist(), [False, False, False, True, True])

    def test_threshold_selection_protects_injuries_and_excludes_test_data(self):
        from ml.mode2.hybrid_rules import decide, select_rule
        frame = pd.DataFrame(dict(split=["val"] * 3, v4=[True] * 3,
                                  label_id=[2, 15, -1], rel=[.1, .1, -.4],
                                  peak=[.9, .2, .3], coverage=[False] * 3))
        _, accepted = decide(frame, select_rule(frame))
        self.assertEqual(accepted.tolist(), [True, True, False])
        with self.assertRaises(ValueError):
            select_rule(frame.assign(split="test"))

    def test_photo_gate(self):
        scores = torch.tensor([1., 1., -.1, float("nan")])
        objects = torch.tensor([[.4, .6], [.7, .3], [.5, .5], [.3, .7]])
        self.assertEqual(supported_photo(scores, objects).tolist(), [True, False, False, False])

    def test_coverage_requires_central_support(self):
        logits = torch.full((3, 16, 16), -5.)
        logits[0, :4] = 5
        logits[1, 4:12, 4:12] = 5
        logits[2, 7:9, 7:9] = 5
        self.assertEqual(sufficient_coverage(logits).tolist(), [False, True, False])

    def test_no_cross_split_subjects(self):
        frame = pd.DataFrame(dict(split=["train", "val", "test"], md5=[1, 2, 3],
                                  split_group_id=[1, 2, 3], dedup_cluster_id=[1, 2, 3],
                                  subject_id=[1, 1, 2]))
        with self.assertRaisesRegex(ValueError, "subject_id"):
            audit(frame)

    def test_each_image_uses_its_own_relevance_score(self):
        predictor = Mock(adapter={"weight": 0}, weights=torch.eye(2, dtype=torch.double),
                         offset=torch.zeros(2, dtype=torch.double))
        predictor._scores = lambda features: Mode2Predictor._scores(predictor, features)
        predictor.model.classifier = [None, None, torch.nn.Identity()]
        _, scores = Mode2Predictor._adapt(predictor, torch.eye(2))
        self.assertEqual(scores.tolist(), [1., 0.])

    def test_accepted_objects_do_not_count_as_skin(self):
        rows = pd.DataFrame(dict(label_id=[-1, 16], pred=[16, 16],
                                 v4=[True, True], v5=[False, True]))
        report = summarize(rows)
        self.assertEqual(report["v4"]["false_healthy"], 1)
        self.assertEqual(report["v5"]["correct_skin_predictions"], 1)

    def test_benchmark_checks_settings_and_paired_counts(self):
        labels = ["burns", "abrasion_bruise", "cut_laceration_wound", "healthy_skin"]
        metrics = [dict(benchmark=dict(architecture=arch, manifest_sha256="test", class_names=labels,
                                        training_settings={}, peak_gpu_mib=0),
                        macro_f1=0., accuracy=0., test_samples=2,
                        per_class_report={k: {"recall": 0.} for k in labels})
                   for arch in ("tiny", "small")]
        rows = [pd.DataFrame(dict(truth=[0, 3], prediction=pred, confidence=[.9, .9]))
                for pred in ([3, 3], [0, 3])]
        result = compare(metrics, rows)
        self.assertEqual(result["paired_top1"]["small_only_correct"], 1)
        self.assertEqual(result["tiny"]["injury_as_healthy"], 1)
        metrics[0]["benchmark"]["training_settings"]["seed"] = 3
        with self.assertRaises(ValueError):
            compare(metrics, rows)
