import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import joblib
import pandas as pd

from ml.mode1 import train_v2 as v2


class ExperimentTests(TestCase):
    def test_missing_inputs_preserve_labels_and_source_groups(self):
        frame = pd.DataFrame([dict(text="example", chips="itchy", body_part="trunk",
                                   group_id="a", label_id=1)])
        expanded = v2.augment(frame)
        self.assertEqual(set(expanded.group_id), {"a"})
        self.assertEqual(set(expanded.label_id), {1})
        self.assertIn(("", "itchy"), set(zip(expanded.text, expanded.chips)))
        self.assertIn(("example", ""), set(zip(expanded.text, expanded.chips)))
        self.assertFalse(((expanded.text == "") & (expanded.chips == "")).any())

    def test_reviewed_rows_cannot_copy_evaluation_data(self):
        frame = pd.DataFrame([dict(text="example phrase", group_id="held")])
        with TemporaryDirectory() as folder:
            csv = Path(folder) / "extra.csv"
            for row in ["Example PHRASE!,one,new", "new phrase,one,held", "new phrase,other,new"]:
                csv.write_text("text,label,group_id\n" + row, encoding="utf8")
                with self.assertRaises(ValueError):
                    v2.add_reviewed(frame, frame, frame, csv, ["one"])

    def test_report_round_trip_using_baseline_instead_of_training(self):
        if not v2.BASELINE.exists():
            self.skipTest("Local V1 weights required")
        baseline = joblib.load(v2.verified_file(v2.BASELINE))["pipeline"]
        for _, model in v2.candidates():
            model.get_params()["clf"]._validate_params()
        with TemporaryDirectory() as folder:
            target = Path(folder) / "experiment"
            with (patch.object(v2, "OUTPUT", target),
                  patch.object(v2, "candidates", return_value=[("replay", baseline)]),
                  patch.object(type(baseline), "fit", autospec=True, return_value=baseline),
                  patch("sys.argv", ["train_v2"]), redirect_stdout(StringIO())):
                v2.main()
            result = json.loads((target / "comparison.json").read_text())
            self.assertEqual(result["test"]["v1"], result["test"]["v2"])
            self.assertEqual(result["test"]["v2"]["original"]["samples"], 599)
            self.assertTrue((target / "test_confusion_matrix.csv").exists())
            self.assertEqual(joblib.load(target / "best_mode1_triage.joblib")["model_name"], "replay")
