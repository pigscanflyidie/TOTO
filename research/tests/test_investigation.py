import json
import unittest
from pathlib import Path


class InvestigationTests(unittest.TestCase):
    def setUp(self) -> None:
        root = Path(__file__).resolve().parents[2]
        self.study = json.loads((root / "src" / "data" / "investigation.json").read_text(encoding="utf-8"))
        self.model = json.loads((root / "src" / "data" / "model_report.json").read_text(encoding="utf-8"))

    def test_the_reserved_draws_match_the_published_test(self) -> None:
        self.assertEqual(self.study["reserved"]["fromDraw"], self.model["split"]["test"]["fromDraw"])
        self.assertEqual(self.study["reserved"]["toDraw"], self.model["split"]["test"]["toDraw"])
        self.assertFalse(self.study["comparison"]["modelsRefitOnReservedDraws"])
        self.assertEqual(self.study["advantageFound"], self.model["primary"]["beatsRandom"])
        if not self.study["advantageFound"]:
            self.assertEqual(self.study["defaultGenerator"], "uniform")

    def test_adjusted_p_values_are_not_smaller_than_the_raw_ones(self) -> None:
        for item in self.study["patterns"]["family"]:
            self.assertGreaterEqual(item["adjustedP"] + 1e-12, item["rawP"])
            self.assertEqual(item["survives"], item["adjustedP"] < 0.05)

    def test_the_leakage_check_passed(self) -> None:
        self.assertTrue(self.study["limitations"]["leakageCheckPassed"])


if __name__ == "__main__":
    unittest.main()
