from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd

from ml.mode1 import train_v4 as v4


class V4Tests(TestCase):
    def test_test_only_labels_and_overlap_filter(self):
        rows = pd.DataFrame({"label": [2, 3, 4, 2, 3, 2, 2],
                             "text": ["first", "second", "third", "flu", "old", "same", "Same!"]})
        filtered = v4.external_cases(rows, pd.DataFrame({"text": ["Old!"]}),
                                     ["measles", "respiratory_viral_flu"])
        self.assertEqual(filtered.text.tolist(), ["first", "second"])
        self.assertEqual(filtered.label_id.tolist(), [1, 0])

    def test_embeddings_deduplicate_and_cache_is_not_serialized(self):
        frame = pd.DataFrame({"text": ["sample", "", "sample"]})
        encoder = v4.SentenceFeatures("minilm", "fake")
        encoder._cache = {}
        with patch("ml.mode1.semantic.encode", return_value=np.ones((1, 384))) as encode:
            matrix = encoder.transform(frame)
            np.testing.assert_array_equal(matrix, encoder.transform(frame))
            encode.assert_called_once_with("minilm", "fake", ["sample"])
        self.assertFalse(matrix[1].any())
        self.assertNotIn("_cache", encoder.__getstate__())
        self.assertEqual(matrix.shape, (3, 384))

    def test_comparison_replay(self):
        if not (v4.v3.OUTPUT / "best_mode1_triage.joblib").exists():
            self.skipTest("Local V3 artifacts required")
        manifest = {name: {"hash": "fake"} for name in v4.ENCODERS}
        for _, candidate in v4.candidates(manifest):
            candidate._validate_steps()
        original = joblib.load(v4.v2.verified_file(v4.v2.BASELINE))["pipeline"]
        with TemporaryDirectory() as directory:
            target = Path(directory) / "replay"
            with (patch.object(v4, "OUTPUT", target),
                  patch.object(v4, "candidates", return_value=[("replay", original)]),
                  patch.object(type(original), "fit", autospec=True, return_value=original),
                  patch.object(v4.v3, "calibration", return_value=v4.v3.ScaledClassifier(original, 1.)),
                  redirect_stdout(StringIO())):
                v4.run(manifest, False)
            result = json.loads((target / "comparison.json").read_text())
            self.assertEqual(result["test"]["v3"]["high_confidence"]["wrong"], 58)
            self.assertEqual(result["test"]["v1"]["original"], result["test"]["v4"]["original"])
