import json
import unittest
from pathlib import Path

import numpy as np

from research.experiments import bayes_probs, markov_probs, presence_of


class ExperimentTests(unittest.TestCase):
    def test_a_later_draw_does_not_change_an_earlier_bayes_or_markov_score(self) -> None:
        generator = np.random.default_rng(5)
        numbers = np.vstack([np.sort(generator.choice(np.arange(1, 50), size=6, replace=False)) for _ in range(40)])
        presence = presence_of(numbers)
        changed = presence.copy()
        changed[-1] = 0
        changed[-1, :6] = 1
        self.assertTrue(np.allclose(bayes_probs(presence)[:-1], bayes_probs(changed)[:-1]))
        self.assertTrue(np.allclose(markov_probs(presence)[:-1], markov_probs(changed)[:-1]))

    def test_the_bayes_prior_is_the_fair_rate(self) -> None:
        presence = np.zeros((3, 49))
        self.assertAlmostEqual(float(bayes_probs(presence)[0, 0]), 6 / 49)

    def test_the_leaderboard_leaves_the_reserved_draws_blank(self) -> None:
        root = Path(__file__).resolve().parents[2]
        path = root / "src" / "data" / "leaderboard.json"
        if not path.exists():
            self.skipTest("leaderboard has not been written")
        board = json.loads(path.read_text(encoding="utf-8"))
        published = json.loads((root / "src" / "data" / "model_report.json").read_text(encoding="utf-8"))
        self.assertEqual(board["reserved"]["fromDraw"], published["split"]["test"]["fromDraw"])
        experiments = [row for row in board["rows"] if row["role"] == "experiment"]
        self.assertEqual(len(experiments), 10)
        for row in experiments:
            self.assertIsNone(row["lockedTest"])
        if not board["anySurvives"]:
            self.assertEqual(board["defaultGenerator"], "uniform")
        forest = next(row for row in board["rows"] if row["name"] == "Random Forest")
        self.assertAlmostEqual(forest["lockedTest"], published["holdout"]["test"]["randomForest"]["meanMatches"])


if __name__ == "__main__":
    unittest.main()
