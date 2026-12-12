import json
import unittest
from pathlib import Path

import numpy as np

from research.optimize import PRIMARY_METRIC, project_sum_to_six, sum_error


class OptimiseTests(unittest.TestCase):
    def test_the_primary_metric_is_log_loss(self) -> None:
        self.assertEqual(PRIMARY_METRIC, "log_loss")

    def test_projection_pulls_the_marginals_toward_a_sum_of_six(self) -> None:
        raw = np.full(49, 0.2)
        projected = project_sum_to_six(raw)
        self.assertLess(sum_error(projected), sum_error(raw))
        self.assertAlmostEqual(float(projected.sum()), 6, places=2)

    def test_rejected_models_were_not_scored_on_the_screening_window(self) -> None:
        path = Path(__file__).resolve().parents[2] / "src" / "data" / "optimisation.json"
        if not path.exists():
            self.skipTest("optimisation has not been written")
        report = json.loads(path.read_text(encoding="utf-8"))
        published = json.loads((Path(__file__).resolve().parents[2] / "src" / "data" / "model_report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["primaryMetric"], "log_loss")
        self.assertFalse(report["independentAdvantage"])
        self.assertEqual(report["defaultGenerator"], "uniform")
        self.assertEqual(report["reserved"]["fromDraw"], published["split"]["test"]["fromDraw"])
        for model in report["models"]:
            if model["status"] == "rejected":
                self.assertIsNone(model["screen"])


if __name__ == "__main__":
    unittest.main()
