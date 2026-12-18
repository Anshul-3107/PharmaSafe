import unittest

import numpy as np

from ml.mode2.train_v4 import HEALTHY, adjust, gate_threshold, metrics, select_blend


class CandidateTests(unittest.TestCase):
    def test_gate_protects_injuries(self):
        scores = np.arange(300.)
        labels = np.zeros(300, int)
        labels[1] = 15
        self.assertEqual(gate_threshold(scores, labels), 1)
        labels[1] = 0
        labels[99] = 2
        self.assertEqual(gate_threshold(scores, labels), 3)

    def test_rejections_never_count_as_healthy(self):
        logits = np.zeros((3, 17))
        logits[:, HEALTHY] = 5
        result = metrics(logits, np.array([HEALTHY, 2, 15]), np.array([False, False, True]))
        self.assertEqual(result["healthy_correct"], 0)
        self.assertEqual(result["injury_rejected"], 1)
        self.assertEqual(result["false_healthy"], 1)

    def test_no_new_injury_as_healthy_even_if_other_errors_improve(self):
        logits = np.zeros((4, 17))
        logits[:3, 2] = 2
        logits[3, HEALTHY] = 2
        y = np.array([HEALTHY, HEALTHY, 2, 0])
        score = np.array([10., 10., 10., -10.])
        blend = select_blend(logits, score, y, np.ones(4, bool))
        self.assertEqual(adjust(logits, score, *blend).argmax(1)[2], 2)
        score[2] = -10
        blend = select_blend(logits, score, y, np.ones(4, bool))
        np.testing.assert_array_equal(adjust(logits, score, *blend).argmax(1), y)
