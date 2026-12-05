"""Collect dated company headlines for local research; store metadata, not article bodies."""

import argparse
import hashlib
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path


def matching_symbols(title, watchlist):
    return sorted(symbol for symbol, aliases in watchlist.items()
                  if any(re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", title, re.I) for alias in aliases))


def parse_feed(xml_bytes, watchlist, start, end, collected_at):
    root = ET.fromstring(xml_bytes)
    found = []
    for item in root.findall("./channel/item"):
        source = item.findtext("source") or "Unknown"
        title = (item.findtext("title") or "").strip()
        if title.endswith(" - " + source):
            title = title[:-(len(source) + 3)]
        published = parsedate_to_datetime(item.findtext("pubDate"))
        if not (start <= published.date() < end):
            continue
        symbols = matching_symbols(title, watchlist)
        if not symbols:
            continue
        url = item.findtext("link") or ""
        if not url.startswith("https://"):
            continue
        identifier = hashlib.sha256((re.sub(r"\W+", " ", title.lower()).strip() + published.date().isoformat()).encode()).hexdigest()[:20]
        found.append({"id": identifier, "title": title, "url": url, "source": source,
                      "publishedAt": published.astimezone(timezone.utc).isoformat(),
                      "collectedAt": collected_at, "symbols": symbols})
    return found


def fetch_one(symbol, aliases, watchlist, start, end, collected_at):
    query = f'"{aliases[0]}" after:{start.isoformat()} before:{end.isoformat()}'
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return parse_feed(response.read(), watchlist, start, end, collected_at)


def fetch(watchlist, start, end):
    collected_at = datetime.now(timezone.utc).isoformat()
    articles = {}
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {executor.submit(fetch_one, symbol, aliases, watchlist, start, end, collected_at): symbol
                   for symbol, aliases in watchlist.items()}
        for future in as_completed(futures):
            symbol = futures[future]
            parsed = future.result()
            for article in parsed:
                articles.setdefault(article["id"], article)
            print(f"{symbol}: {len(parsed)} matched headlines", flush=True)
    return sorted(articles.values(), key=lambda article: (article["publishedAt"], article["id"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True, help="Exclusive date")
    parser.add_argument("--watchlist", default="news/watchlist.json")
    parser.add_argument("--output", default="data/news/articles.json")
    args = parser.parse_args()
    if args.start >= args.end:
        parser.error("start must precede end")
    watchlist = json.loads(Path(args.watchlist).read_text(encoding="utf-8"))
    articles = fetch(watchlist, args.start, args.end)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(articles, indent=2), encoding="utf-8")
    print(f"Wrote {len(articles)} unique headlines to {output}")


if __name__ == "__main__":
    main()
