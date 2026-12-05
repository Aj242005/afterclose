import unittest
from datetime import datetime, timezone

from build import combine_one


class FusionTests(unittest.TestCase):
    def test_retrospective_event_cannot_change_served_price(self):
        price = {"symbol": "TCS", "lastClose": 100, "priceOnlyClose": 100,
                 "priceReturnPct": 0, "recentVolatilityPct": 2}
        cutoff = datetime(2026, 12, 4, 10, 30, tzinfo=timezone.utc)
        event = {"id": "a", "symbol": "TCS", "publishedAt": "2026-12-04T08:00:00+00:00",
                 "collectedAt": "2026-12-05T08:00:00+00:00", "direction": 1, "confidence": 1,
                 "url": "https://example.com", "evidence": "deal"}
        day = {"status": "retrospective", "events": [event]}
        result = combine_one(price, [day], cutoff, 0.01, 1)
        self.assertEqual(result["predictedClose"], 100)
        self.assertEqual(result["newsAdjustmentPct"], 0)
        self.assertEqual(result["newsStatus"], "retrospective_preview")
        self.assertLessEqual(result["klProxy"], 0.01)

    def test_timely_event_obeys_kl_cap(self):
        price = {"symbol": "TCS", "lastClose": 100, "priceOnlyClose": 100,
                 "priceReturnPct": 0, "recentVolatilityPct": 2}
        cutoff = datetime(2026, 12, 4, 10, 30, tzinfo=timezone.utc)
        event = {"id": "a", "symbol": "TCS", "publishedAt": "2026-12-04T08:00:00+00:00",
                 "collectedAt": "2026-12-04T08:05:00+00:00", "direction": 1, "confidence": 1,
                 "url": "https://example.com", "evidence": "deal"}
        preview = combine_one(price, [{"status": "available", "events": [event]}], cutoff, 0.01, 1)
        self.assertEqual(preview["newsStatus"], "uncalibrated_preview")
        self.assertEqual(preview["predictedClose"], 100)
        result = combine_one(price, [{"status": "available", "events": [event]}], cutoff, 0.01, 1, calibrated=True)
        self.assertGreater(result["predictedClose"], 100)
        self.assertLessEqual(result["klProxy"], 0.01)
        experimental = combine_one(price, [{"status": "available", "events": [event]}],
                                   cutoff, 0.01, 1, experimental=True)
        self.assertEqual(experimental["newsStatus"], "experimental_adjusted")
        self.assertGreater(experimental["predictedClose"], 100)


if __name__ == "__main__":
    unittest.main()
