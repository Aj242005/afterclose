"""Fetch optional company facts for local personal research; unavailable fields stay null."""

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path


FIELDS = ("sector", "industry", "website", "trailingPE", "forwardPE", "priceToBook",
          "marketCap", "dividendYield", "totalRevenue", "fullTimeEmployees", "longBusinessSummary")


def safe_fields(info):
    result = {}
    for field in FIELDS:
        value = info.get(field)
        if isinstance(value, (int, float)) and (not math.isfinite(value) or value < 0):
            value = None
        if isinstance(value, str):
            value = value.strip() or None
        result[field] = value if isinstance(value, (int, float, str)) else None
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watchlist", default="news/watchlist.json")
    parser.add_argument("--output", default="data/company_facts.json")
    args = parser.parse_args()
    import yfinance as yf

    symbols = json.loads(Path(args.watchlist).read_text(encoding="utf-8"))
    facts = {}
    for symbol in symbols:
        try:
            facts[symbol] = safe_fields(yf.Ticker(f"{symbol}.NS").info)
            print(f"{symbol}: {sum(value is not None for value in facts[symbol].values())} fields", flush=True)
        except Exception as error:
            print(f"{symbol}: unavailable ({type(error).__name__})", flush=True)
            facts[symbol] = safe_fields({})
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"source": "Yahoo Finance local research", "collectedAt": datetime.now(timezone.utc).isoformat(),
                                  "stocks": facts}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
