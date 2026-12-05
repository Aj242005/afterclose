import unittest

from fetch_company import safe_fields


class CompanyFactsTests(unittest.TestCase):
    def test_missing_and_invalid_fields_are_unavailable(self):
        facts = safe_fields({"trailingPE": float("nan"), "dividendYield": 1.12, "sector": "  Software  "})
        self.assertIsNone(facts["trailingPE"])
        self.assertEqual(facts["dividendYield"], 1.12)
        self.assertEqual(facts["sector"], "Software")


if __name__ == "__main__":
    unittest.main()
