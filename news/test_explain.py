import unittest

from explain import build, factors, select


STOCK = {"symbol": "TCS", "architecture": "cnn-gru", "asOfDate": "2026-12-04",
         "targetDate": "2026-12-07", "lastClose": 100, "priceOnlyClose": 101,
         "predictedClose": 100.5, "statistics": {"mean20": 99, "rsi14": 55},
         "evidence": [{"id": "story-1", "title": "TCS wins a contract", "source": "Example",
                       "evidence": "wins a contract", "direction": 1}]}


class ExplanationTests(unittest.TestCase):
    def test_model_can_select_only_existing_factors(self):
        ids = ["price", "event:story-1", "mean20"]
        self.assertEqual(select({"selections": [{"symbol": "TCS", "ids": ids}]}, [STOCK]), {"TCS": ids})
        with self.assertRaises(ValueError):
            select({"selections": [{"symbol": "TCS", "ids": ["price", "event:invented", "mean20"]}]}, [STOCK])

    def test_display_sentences_come_from_supplied_facts(self):
        result = build([STOCK], {"TCS": ["price", "event:story-1", "rsi14"]}, "free-test")
        row = result["rows"][0]
        self.assertEqual(row["status"], "model_selected")
        self.assertEqual(row["drivers"][1]["evidenceId"], "story-1")
        self.assertIn("TCS wins a contract", row["drivers"][1]["text"])
        self.assertEqual(row["drivers"][2]["text"], factors(STOCK)["rsi14"]["text"])


if __name__ == "__main__":
    unittest.main()
