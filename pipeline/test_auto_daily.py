import unittest
import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from auto_daily import published, session_dates


class CalendarTests(unittest.TestCase):
    def test_friday_points_to_monday(self):
        self.assertEqual(session_dates(date(2026, 12, 4)), (date(2026, 12, 4), date(2026, 12, 7)))

    def test_weekend_and_exchange_holiday_do_not_issue(self):
        self.assertIsNone(session_dates(date(2026, 12, 5)))
        self.assertIsNone(session_dates(date(2026, 12, 25)))

    def test_publication_requires_matching_dashboard_and_reasoning(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "data").mkdir()
            row = {"symbol": "TCS", "asOfDate": "2026-12-04", "targetDate": "2026-12-07",
                   "predictedClose": 100}
            (root / "data" / "issued_forecasts.json").write_text(json.dumps([row]))
            dashboard = root / "data" / "ui_payload.json"
            dashboard.write_text(json.dumps({"stocks": [{**row, "reasoning": {"status": "model_selected"}}]}))
            self.assertTrue(published(root, date(2026, 12, 4), date(2026, 12, 7)))
            dashboard.write_text(json.dumps({"stocks": [{**row, "predictedClose": 101,
                                                           "reasoning": {"status": "model_selected"}}]}))
            self.assertFalse(published(root, date(2026, 12, 4), date(2026, 12, 7)))


if __name__ == "__main__":
    unittest.main()
