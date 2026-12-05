import csv
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from baseline import backtest, build, estimate, load_bars


def bars(count=85):
    start = date(2026, 1, 1)
    return [
        {"date": start + timedelta(days=index), "open": 100 + index, "high": 101 + index,
         "low": 99 + index, "close": 100 + index, "volume": 1000}
        for index in range(count)
    ]


class BaselineTests(unittest.TestCase):
    def test_forecast_uses_only_history_and_backtest_has_future_outcomes(self):
        history = bars()
        prediction = estimate(history[:-1], 60)
        self.assertEqual(prediction["predictedClose"], history[-2]["close"])
        changed_future = history[:-1] + [{**history[-1], "close": history[-1]["close"] + 0.5}]
        self.assertEqual(prediction, estimate(changed_future[:-1], 60))
        self.assertEqual(backtest(history, 60)["predictions"], 24)
        forecasts, scores = build(
            {"TEST": history}, "DEMO", history[-1]["date"].isoformat() + "T16:00:00+05:30",
            (history[-1]["date"] + timedelta(days=1)).isoformat(), "test-fixture", 60,
        )
        self.assertEqual(forecasts[0]["status"], "experimental")
        self.assertEqual(scores["TEST"]["predictions"], 24)

    def test_rejects_duplicate_dates(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bars.csv"
            with path.open("w", newline="") as output:
                writer = csv.DictWriter(output, fieldnames=["symbol", "date", "open", "high", "low", "close", "volume"])
                writer.writeheader()
                for _ in range(2):
                    writer.writerow({"symbol": "TEST", "date": "2026-01-01", "open": 10, "high": 11, "low": 9, "close": 10, "volume": 100})
            with self.assertRaisesRegex(ValueError, "Duplicate trading date"):
                load_bars(path)


if __name__ == "__main__":
    unittest.main()
