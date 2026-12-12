import json
import unittest
from pathlib import Path


class ReportTests(unittest.TestCase):
    def setUp(self) -> None:
        path = Path(__file__).resolve().parents[2] / "src" / "data" / "model_report.json"
        self.report = json.loads(path.read_text(encoding="utf-8"))

    def test_the_flag_matches_the_test_numbers(self) -> None:
        primary = self.report["primary"]
        expected = self.report["baseline"]["expectedMatches"]
        beats = primary["meanMatches"] > expected and primary["pBetterThanRandom"] < 0.05
        self.assertEqual(primary["beatsRandom"], beats)
        if beats:
            self.assertIn("beat random guessing", primary["sentence"])
        else:
            self.assertIn("does not beat random guessing", primary["sentence"])

    def test_the_test_draws_come_after_validation(self) -> None:
        split = self.report["split"]
        self.assertGreater(split["validation"]["fromDraw"], split["train"]["toDraw"])
        self.assertGreater(split["test"]["fromDraw"], split["validation"]["toDraw"])
        self.assertEqual(len(self.report["records"]), split["test"]["draws"])

    def test_the_six_are_the_highest_ensemble_scores(self) -> None:
        scores = sorted(self.report["next"]["scores"], key=lambda row: (-row["ensemble"], row["number"]))
        self.assertEqual(self.report["next"]["numbers"], [row["number"] for row in scores[:6]])
        self.assertEqual(len(set(self.report["next"]["numbers"])), 6)
        weight = self.report["chosen"]["randomForestWeight"] + self.report["chosen"]["xgboostWeight"]
        self.assertAlmostEqual(weight, 1.0)


if __name__ == "__main__":
    unittest.main()
