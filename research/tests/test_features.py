import unittest

import numpy as np

from research.ml_features import WARMUP, build_feature_cube


class FeatureTests(unittest.TestCase):
    def test_future_draws_do_not_change_an_earlier_score(self) -> None:
        generator = np.random.default_rng(3)
        numbers = np.vstack([np.sort(generator.choice(np.arange(1, 50), size=6, replace=False)) for _ in range(180)])
        original, _ = build_feature_cube(numbers)
        changed = numbers.copy()
        changed[150:] = np.vstack([np.sort(generator.choice(np.arange(1, 50), size=6, replace=False)) for _ in range(30)])
        altered, _ = build_feature_cube(changed)
        np.testing.assert_allclose(original[150], altered[150])
        self.assertFalse(np.allclose(original[160], altered[160]))

    def test_warmup_gap_uses_only_earlier_hits(self) -> None:
        numbers = np.array(
            [
                [1, 2, 3, 4, 5, 6],
                [7, 8, 9, 10, 11, 12],
                [1, 13, 14, 15, 16, 17],
            ]
            + [[18, 19, 20, 21, 22, 23]] * 100
        )
        features, target = build_feature_cube(numbers)
        self.assertEqual(target.shape[0], len(numbers))
        self.assertGreaterEqual(WARMUP, 100)
        # At the third draw, number 1 was seen two draws earlier, so its gap is 2.
        gap = features[2, 0, -1]
        self.assertAlmostEqual(gap, 2 / 50)


if __name__ == "__main__":
    unittest.main()
