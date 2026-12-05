import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import torch

from predict_per_stock import predict_one
from train_cnn_gru import CnnGru


class InferenceTests(unittest.TestCase):
    def test_predicts_with_saved_normalization_and_rejects_wrong_symbol(self):
        start = date(2026, 1, 1)
        bars = [{"date": start + timedelta(days=i), "open": 100 + i,
                 "high": 101 + i, "low": 99 + i, "close": 100 + i,
                 "volume": 1000 + i} for i in range(61)]
        model = CnnGru(4)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "TEST.pt"
            torch.save({"symbol": "TEST", "state_dict": model.state_dict(),
                        "featureMean": torch.zeros(4), "featureScale": torch.ones(4),
                        "lookback": 30, "enriched": False, "architecture": "cnn-gru", "shrinkage": 0}, path)
            result = predict_one("TEST", bars, path)
            self.assertEqual(result["priceOnlyClose"], bars[-1]["close"])
            with self.assertRaisesRegex(ValueError, "symbol mismatch"):
                predict_one("WRONG", bars, path)


if __name__ == "__main__":
    unittest.main()
