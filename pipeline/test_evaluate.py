import unittest
from datetime import date

from evaluate import evaluate


class OutcomeTests(unittest.TestCase):
    def test_scores_only_observed_targets(self):
        issued = [{"symbol": "TCS", "asOfDate": "2026-12-04", "targetDate": "2026-12-07",
                   "issuedAt": "2026-12-04T12:00:00+00:00",
                   "lastClose": 100, "priceOnlyClose": 101, "predictedClose": 102},
                  {"symbol": "TCS", "asOfDate": "2026-12-07", "targetDate": "2026-12-08",
                   "issuedAt": "2026-12-07T12:00:00+00:00",
                   "lastClose": 103, "priceOnlyClose": 104, "predictedClose": 105}]
        groups = {"TCS": [{"date": date(2026, 12, 7), "close": 103}]}
        report = evaluate(issued, groups)
        self.assertEqual(report["summary"]["scored"], 1)
        self.assertEqual(report["summary"]["pending"], 1)
        self.assertEqual(report["rows"][0]["adjustedAbsoluteErrorPct"], 1.0)
        self.assertEqual(report["summary"]["scoredSessions"], 1)
        self.assertEqual(report["summary"]["semanticEvidence"], "insufficient_data")

    def test_retrospective_issue_is_excluded(self):
        issued = [{"symbol": "TCS", "asOfDate": "2026-12-04", "targetDate": "2026-12-07",
                   "issuedAt": "2026-12-07T05:00:00+00:00", "lastClose": 100,
                   "priceOnlyClose": 101, "predictedClose": 102}]
        report = evaluate(issued, {"TCS": [{"date": date(2026, 12, 7), "close": 103}]})
        self.assertEqual(report["summary"], {"scored": 0, "pending": 0,
                                              "excludedNonProspective": 1,
                                              "scoredSessions": 0,
                                              "semanticEvidence": "insufficient_data"})

    def test_repeated_daily_gain_passes_research_gate(self):
        from datetime import timedelta
        first = date(2026, 1, 1)
        issued = [{"symbol": "TCS", "asOfDate": (first + timedelta(days=index)).isoformat(),
                   "targetDate": (first + timedelta(days=index + 1)).isoformat(),
                   "issuedAt": f"{(first + timedelta(days=index)).isoformat()}T12:00:00+00:00",
                   "lastClose": 100, "priceOnlyClose": 100, "predictedClose": 101}
                  for index in range(30)]
        groups = {"TCS": [{"date": first + timedelta(days=index + 1), "close": 101}
                          for index in range(30)]}
        report = evaluate(issued, groups)
        self.assertEqual(report["summary"]["semanticEvidence"], "lower_error_observed")
        self.assertEqual(report["summary"]["newsImprovementCi95Pct"], [1.0, 1.0])


if __name__ == "__main__":
    unittest.main()
