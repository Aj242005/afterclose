import unittest
from datetime import date, timedelta

from analytics import describe


class AnalyticsTests(unittest.TestCase):
    def test_indicators_use_only_observed_history(self):
        bars = [{"date": date(2026, 1, 1) + timedelta(days=index), "open": index + 1,
                 "high": index + 2, "low": index + 0.5, "close": index + 1,
                 "volume": 100 + index} for index in range(60)]
        result = describe(bars, {"predictedClose": 100})
        self.assertEqual(result["direction"], "buy")
        self.assertEqual(result["mean20"], 50.5)
        self.assertEqual(result["sma50"], 35.5)
        self.assertEqual(result["rsi14"], 100)
        self.assertEqual(result["high52w"], 61)
        self.assertLess(result["nextCloseEnvelope"]["low"], 100)
        self.assertGreater(result["nextCloseEnvelope"]["high"], 100)


if __name__ == "__main__":
    unittest.main()
