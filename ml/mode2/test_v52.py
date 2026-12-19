import unittest

import numpy as np
import pandas as pd

from ml.mode2.prepare_v52 import dedup
from ml.mode2.train_v52 import threshold, report


class TestGate(unittest.TestCase):
    def test_priority_and_conflicts(self):
        frame = pd.DataFrame(dict(split=["train","test","train","test","val"],
                                  label_id=[2,-1,-1,-1,-1], source=["skin"]+["object"]*4))
        hashes = [dict(md5=k, phash=0) for k in "aabb"] + [None]
        result = dedup(frame, hashes)
        self.assertEqual(result.split.tolist(), ["train", "test"])
        self.assertEqual(result.md5.tolist(), ["a", "b"])

    def test_near_copy(self):
        frame = pd.DataFrame(dict(split=["train","val"], label_id=[-1,-1], source=["a","b"]))
        hashes = [dict(md5="x", phash=65535), dict(md5="y", phash=65534)]
        self.assertEqual(dedup(frame, hashes).split.tolist(), ["val"])

    def test_injury_bound_and_ties(self):
        frame = pd.DataFrame(dict(label_id=[2]+[16]*99+[-1,-1], source="example", label="x"))
        scores = np.array([.4]+[.95]*99+[.39,.4])
        cutoff = threshold(frame, scores)
        self.assertEqual(cutoff, .4)
        result = report(frame, scores, cutoff)
        self.assertEqual(result["objects"], dict(accepted=1, total=2))
        self.assertEqual(result["injury"]["accepted"], 1)

    def test_missing_injury(self):
        with self.assertRaises(ValueError):
            threshold(pd.DataFrame(dict(label_id=[16])), np.array([.8]))
