import unittest
from datetime import date

from build_data import build


class DashboardDataTests(unittest.TestCase):
    def test_history_ends_at_forecast_cutoff(self):
        bars = [{"date": date(2026, 12, 3), "open": 99, "high": 101, "low": 98, "close": 100, "volume": 1000},
                {"date": date(2026, 12, 4), "open": 100, "high": 103, "low": 99, "close": 102, "volume": 1100},
                {"date": date(2026, 12, 7), "open": 102, "high": 106, "low": 101, "close": 105, "volume": 1200}]
        forecasts = [{"symbol": "TCS", "asOfDate": "2026-12-04", "predictedClose": 103,
                      "evidence": [{"id": "news-1", "evidence": "contract"}]}]
        articles = [{"id": "news-1", "title": "TCS wins a contract", "source": "Example News",
                     "publishedAt": "2026-12-04T08:00:00+00:00"}]
        reasoning = {"rows": [{"symbol": "TCS", "asOfDate": "2026-12-04",
                               "targetDate": "2026-12-07", "predictedClose": 103,
                               "drivers": [{"id": "price", "text": "Grounded"}]}]}
        forecasts[0]["targetDate"] = "2026-12-07"
        evaluation = {"rows": [{"symbol": "TCS", "asOfDate": "2026-12-04",
                                "targetDate": "2026-12-07", "actualClose": 105,
                                "priceAbsoluteErrorPct": 1.9, "adjustedAbsoluteErrorPct": 1.8}]}
        result = build(forecasts, {"TCS": bars}, articles=articles, reasoning=reasoning,
                       evaluation=evaluation)
        self.assertEqual([row["close"] for row in result["stocks"][0]["history"]], [100, 102])
        self.assertEqual(result["stocks"][0]["history"][-1]["high"], 103)
        self.assertEqual(result["stocks"][0]["evidence"][0]["title"], "TCS wins a contract")
        self.assertEqual(result["stocks"][0]["statistics"]["direction"], "buy")
        self.assertEqual(result["stocks"][0]["fundamentals"], {})
        self.assertEqual(result["stocks"][0]["reasoning"]["drivers"][0]["text"], "Grounded")
        self.assertEqual(result["stocks"][0]["outcome"]["actualClose"], 105)
        self.assertEqual(result["stocks"][0]["recentOutcome"]["targetDate"], "2026-12-07")
        forecasts[0]["predictedClose"] = 104
        stale = build(forecasts, {"TCS": bars}, articles=articles, reasoning=reasoning,
                      evaluation=evaluation)
        self.assertIsNone(stale["stocks"][0]["reasoning"])

        forecasts[0]["targetDate"] = "2026-12-08"
        next_issue = build(forecasts, {"TCS": bars}, articles=articles, evaluation=evaluation)
        self.assertIsNone(next_issue["stocks"][0]["outcome"])
        self.assertEqual(next_issue["stocks"][0]["recentOutcome"]["actualClose"], 105)


if __name__ == "__main__":
    unittest.main()
