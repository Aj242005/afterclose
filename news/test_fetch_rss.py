import unittest
from unittest.mock import patch
from datetime import date

from fetch_rss import fetch, matching_symbols, parse_feed


class FeedTests(unittest.TestCase):
    def test_entity_and_publication_cutoff(self):
        watchlist = {"RELIANCE": ["Reliance Industries"]}
        xml = b"""<rss><channel><item><title>Reliance Industries announces plan - Publisher</title>
        <source>Publisher</source><link>https://example.com/story</link>
        <pubDate>Fri, 04 Dec 2026 09:00:00 GMT</pubDate></item></channel></rss>"""
        articles = parse_feed(xml, watchlist, date(2026, 12, 1), date(2026, 12, 5), "now")
        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0]["symbols"], ["RELIANCE"])
        self.assertEqual(parse_feed(xml, watchlist, date(2026, 12, 5), date(2026, 12, 6), "now"), [])
        self.assertEqual(matching_symbols("Unrelated company", watchlist), [])

    def test_parallel_fetch_merges_all_symbols(self):
        watchlist = {"TCS": ["TCS"], "RELIANCE": ["Reliance Industries"]}
        def fake_fetch(symbol, *_args):
            return [{"id": symbol, "publishedAt": "2026-12-04T08:00:00+00:00"}]
        with patch('fetch_rss.fetch_one', side_effect=fake_fetch):
            articles = fetch(watchlist, date(2026, 12, 4), date(2026, 12, 5))
        self.assertEqual({item["id"] for item in articles}, set(watchlist))


if __name__ == "__main__":
    unittest.main()
