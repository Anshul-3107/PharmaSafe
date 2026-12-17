from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import joblib
import numpy as np

from ml.mode1 import train_v3 as v3
from ml.mode1.v3_data import SOURCE


class V3Tests(TestCase):
    def test_temperature_keeps_order(self):
        raw = np.array([[.02, .8, .18], [.7, .2, .1]])
        scaled = v3.scale(raw, 1.5)
        np.testing.assert_allclose(scaled.sum(axis=1), 1)
        np.testing.assert_array_equal(raw.argsort(axis=1), scaled.argsort(axis=1))
        self.assertTrue((scaled.max(axis=1) < raw.max(axis=1)).all())
        self.assertEqual(v3.confidence([0, 0], raw)["wrong"], 1)

    def test_replay_without_fitting(self):
        if not (SOURCE / "train.jsonl").exists() or not v3.v2.BASELINE.exists() or not (
            v3.v2.OUTPUT / "best_mode1_triage.joblib"
        ).exists():
            self.skipTest("Needs local Gretel and comparison artifacts")
        baseline = joblib.load(v3.v2.verified_file(v3.v2.BASELINE))["pipeline"]
        for _, candidate in v3.candidates():
            candidate._validate_steps()
        with TemporaryDirectory() as directory:
            folder = Path(directory) / "result"
            with (patch.object(v3, "OUTPUT", folder),
                  patch.object(v3, "candidates", return_value=[("replay", baseline)]),
                  patch.object(type(baseline), "fit", autospec=True, return_value=baseline),
                  patch.object(v3, "calibration", return_value=v3.ScaledClassifier(baseline, 1.)),
                  patch("sys.argv", ["train_v3"]), redirect_stdout(StringIO())):
                v3.main()
            result = json.loads((folder / "comparison.json").read_text())
            self.assertEqual(result["test"]["v3"]["original"], result["test"]["v1"]["original"])
            self.assertEqual(result["test"]["v3"]["gretel_five_classes"]["samples"], 50)
            self.assertEqual(result["test"]["v2"]["high_confidence"]["wrong"], 86)
            self.assertEqual(joblib.load(folder / "best_mode1_triage.joblib")["model_name"], "replay")
