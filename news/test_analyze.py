import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch

from analyze import analyze_day, select_batch, validate_events


class AnalysisTests(unittest.TestCase):
    def test_rejects_invented_evidence_and_ticker(self):
        article = {"id": "a", "title": "Reliance Industries announces a deal", "symbols": ["RELIANCE"],
                   "url": "https://example.com", "publishedAt": "2026-12-01T08:00:00+00:00",
                   "collectedAt": "2026-12-01T08:05:00+00:00"}
        good = {"id": "a", "symbol": "RELIANCE", "category": "deal", "direction": 1,
                "confidence": 0.7, "evidence": "announces a deal"}
        bad = {**good, "evidence": "profits doubled"}
        wrong = {**good, "symbol": "TCS"}
        self.assertEqual(len(validate_events({"events": [good, bad, wrong]}, [article])), 1)

    def test_batch_uses_publication_cutoff(self):
        articles = [{"id": "a", "symbols": ["RELIANCE"], "publishedAt": "2026-12-01T08:00:00+00:00"},
                    {"id": "b", "symbols": ["RELIANCE"], "publishedAt": "2026-12-01T11:00:00+00:00"}]
        batch = select_batch(articles, datetime(2026, 11, 30, tzinfo=timezone.utc),
                             datetime(2026, 12, 1, 10, 30, tzinfo=timezone.utc))
        self.assertEqual([item["id"] for item in batch], ["a"])

    def test_late_collected_news_is_retrospective(self):
        article = {"id": "a", "title": "TCS wins contract", "symbols": ["TCS"],
                   "url": "https://example.com", "publishedAt": "2026-12-04T08:00:00+00:00",
                   "collectedAt": "2026-12-05T08:00:00+00:00"}
        with patch('analyze.call_openrouter', return_value=({"events": []}, "test-model")):
            result = analyze_day(date(2026, 12, 4), date(2026, 12, 3), [article], 'unused', None)
        self.assertEqual(result['status'], 'retrospective')

    def test_large_day_is_chunked(self):
        articles = [{"id": str(index), "title": "Company wins contract", "symbols": [f"S{index}"],
                     "url": "https://example.com", "publishedAt": "2026-12-04T08:00:00+00:00",
                     "collectedAt": "2026-12-04T08:05:00+00:00"} for index in range(21)]
        with patch('analyze.call_openrouter', return_value=({"events": []}, "test-model")) as call:
            result = analyze_day(date(2026, 12, 4), date(2026, 12, 3), articles, 'unused', None)
        self.assertEqual(call.call_count, 3)
        self.assertEqual(result['models'], ['test-model'] * 3)


if __name__ == "__main__":
    unittest.main()
