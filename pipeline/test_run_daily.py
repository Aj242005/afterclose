import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import run_daily


class PublicationTests(unittest.TestCase):
    def test_resume_reuses_archived_forecast_and_current_explanation(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "data").mkdir()
            records = [{"symbol": "TCS", "asOfDate": "2026-12-04",
                        "targetDate": "2026-12-07", "predictedClose": 101}]
            archive = root / "data" / "archive.json"
            archive.write_text(json.dumps(records))
            reasoning = root / "data" / "reasoning.json"
            reasoning.write_text(json.dumps({"rows": records}))
            with patch.object(run_daily, "ROOT", root), patch.object(run_daily, "run") as execute:
                run_daily.publish(archive)
                self.assertEqual(execute.call_count, 2)
                self.assertEqual(json.loads((root / "data" / "issued_forecasts.json").read_text()), records)
                self.assertEqual(json.loads(archive.read_text()), records)
                reasoning.write_text(json.dumps({"rows": [{**records[0], "asOfDate": "2026-12-03"}]}))
                run_daily.publish(archive)
                self.assertEqual(execute.call_count, 6)
                execute.assert_any_call("news/explain.py")

    def test_old_archive_cannot_replace_newer_publication(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "data").mkdir()
            archive = root / "data" / "archive.json"
            archive.write_text(json.dumps([{"targetDate": "2026-12-07"}]))
            latest = root / "data" / "issued_forecasts.json"
            latest.write_text(json.dumps([{"targetDate": "2026-12-08"}]))
            with patch.object(run_daily, "ROOT", root), patch.object(run_daily, "run") as execute:
                with self.assertRaisesRegex(ValueError, "newer published"):
                    run_daily.publish(archive)
                execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
