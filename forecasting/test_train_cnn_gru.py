import unittest
from datetime import date, timedelta

from train_cnn_gru import make_samples, split_samples


class TrainingDataTests(unittest.TestCase):
    def test_target_is_the_session_after_the_input_window(self):
        start = date(2025, 1, 1)
        bars = [{"date": start + timedelta(days=i), "open": 100 + i, "high": 101 + i,
                 "low": 99 + i, "close": 100 + i, "volume": 1000 + i} for i in range(12)]
        samples = make_samples({"TEST": bars}, 3)
        self.assertEqual(samples[0][0], bars[4]["date"])
        self.assertEqual(samples[0][2].shape, (3, 4))
        self.assertEqual(samples[-1][0], bars[-1]["date"])

    def test_chronological_split_rejects_empty_partitions(self):
        with self.assertRaisesRegex(ValueError, "at least 100"):
            split_samples([], date(2026, 1, 1), date(2026, 7, 1))


if __name__ == "__main__":
    unittest.main()
