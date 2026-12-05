import unittest

import numpy as np

from train_per_stock import add_causal_features, choose_shrinkage


class StockTrainingTests(unittest.TestCase):
    def test_features_do_not_change_when_only_future_input_changes(self):
        raw = np.ones((1, 8, 4), dtype=np.float32)
        changed = raw.copy()
        changed[0, -1, 0] = 100
        np.testing.assert_array_equal(add_causal_features(raw)[0, :-1], add_causal_features(changed)[0, :-1])

    def test_validation_can_reject_an_unhelpful_adjustment(self):
        self.assertEqual(choose_shrinkage(np.array([5., -5.]), np.array([0., 0.])), 0.0)


if __name__ == "__main__":
    unittest.main()
