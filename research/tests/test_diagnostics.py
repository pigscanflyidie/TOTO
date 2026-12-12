import unittest

import numpy as np

from research.diagnostics import PAIR_COUNT, PAIR_P, TRIPLET_P, bh_adjust, fair_presence
from research.ml_features import build_feature_cube


class DiagnosticTests(unittest.TestCase):
    def test_pair_probability_matches_the_combination_count(self) -> None:
        self.assertAlmostEqual(PAIR_P, (6 * 5) / (49 * 48))
        self.assertAlmostEqual(TRIPLET_P, (6 * 5 * 4) / (49 * 48 * 47))
        self.assertEqual(PAIR_COUNT, 1176)

    def test_bh_keeps_order_and_does_not_shrink_a_p_value(self) -> None:
        adjusted = bh_adjust(np.array([0.01, 0.04, 0.2]))
        self.assertTrue(np.all(adjusted >= np.array([0.01, 0.04, 0.2]) - 1e-12))
        self.assertLessEqual(adjusted.max(), 1)

    def test_a_fair_simulation_draws_six_numbers(self) -> None:
        presence = fair_presence(np.random.default_rng(1), 20, 30)
        self.assertTrue(np.all(presence.sum(axis=2) == 6))

    def test_changing_a_later_draw_does_not_change_the_earlier_features(self) -> None:
        generator = np.random.default_rng(4)
        numbers = np.vstack([np.sort(generator.choice(np.arange(1, 50), size=6, replace=False)) for _ in range(80)])
        original, _ = build_feature_cube(numbers)
        changed = numbers.copy()
        changed[60:] = np.vstack([np.sort(generator.choice(np.arange(1, 50), size=6, replace=False)) for _ in range(20)])
        altered, _ = build_feature_cube(changed)
        np.testing.assert_allclose(original[60], altered[60])


if __name__ == "__main__":
    unittest.main()
