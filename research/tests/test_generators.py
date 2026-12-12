import json
import unittest
from pathlib import Path


class GeneratorTests(unittest.TestCase):
    def setUp(self) -> None:
        root = Path(__file__).resolve().parents[2]
        self.report = json.loads((root / "src" / "data" / "generators.json").read_text(encoding="utf-8"))

    def test_experimental_sixes_come_from_the_trained_models(self) -> None:
        self.assertFalse(self.report["reserved"]["scored"])
        self.assertEqual(self.report["reserved"]["fromDraw"], 4013)
        options = self.report["options"]
        uniform = next(option for option in options if option["id"] == "uniform")
        self.assertEqual(uniform["kind"], "validated")
        self.assertEqual(uniform["source"], "shuffle")
        self.assertIsNone(uniform["numbers"])
        experimental = [option for option in options if option["kind"] == "experimental"]
        self.assertEqual(len(experimental), 6)
        for option in experimental:
            self.assertEqual(option["source"], "trained-model")
            self.assertEqual(len(option["numbers"]), 6)
            self.assertEqual(len(set(option["numbers"])), 6)
            self.assertTrue(all(1 <= number <= 49 for number in option["numbers"]))
        marked = [option for option in options if option["highestScreeningMatch"]]
        self.assertEqual([option["id"] for option in marked], ["hmm-original"])
        optimised = next(option for option in options if option["id"] == "ensemble-optimised")
        self.assertEqual(optimised["numbers"], [1, 2, 3, 4, 5, 6])
        self.assertIn("tie-break", optimised["status"])
        self.assertNotIn("shuffle", optimised["source"])


if __name__ == "__main__":
    unittest.main()
