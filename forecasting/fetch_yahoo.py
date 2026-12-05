"""Download NSE daily bars for local research; do not redistribute Yahoo data."""

import argparse
import csv
import math
from datetime import date
from pathlib import Path


def fetch(symbols, start, output):
    try:
        import yfinance as yf
    except ImportError as error:
        raise SystemExit("Install forecasting/requirements.txt first") from error

    rows = []
    for symbol in symbols:
        ticker = symbol.upper().removesuffix(".NS")
        if not ticker or not all(char.isalnum() or char in ".-" for char in ticker):
            raise ValueError(f"Invalid NSE symbol: {symbol}")
        history = yf.Ticker(f"{ticker}.NS").history(start=start, end=None, interval="1d", auto_adjust=True, actions=False)
        if history.empty:
            raise ValueError(f"No daily prices returned for {ticker}")
        for timestamp, bar in history.iterrows():
            if any(not math.isfinite(float(bar[field])) or float(bar[field]) <= 0 for field in ("Open", "High", "Low", "Close")):
                raise ValueError(f"Missing or invalid price for {ticker} on {timestamp.date()}")
            rows.append({
                "symbol": ticker,
                "date": timestamp.date().isoformat(),
                "open": float(bar["Open"]),
                "high": float(bar["High"]),
                "low": float(bar["Low"]),
                "close": float(bar["Close"]),
                "volume": float(bar["Volume"]),
            })
        print(f"{ticker}: {len(history)} daily bars, latest {history.index[-1].date()}")

    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=["symbol", "date", "open", "high", "low", "close", "volume"])
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda row: (row["symbol"], row["date"])))
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("symbols", nargs="+", help="NSE symbols without .NS, e.g. RELIANCE TCS")
    parser.add_argument("--start", default="2023-01-01", type=date.fromisoformat)
    parser.add_argument("--output", default="data/nse_prices.csv")
    args = parser.parse_args()
    print(f"Wrote {fetch(args.symbols, args.start.isoformat(), args.output)} bars to {args.output}")


if __name__ == "__main__":
    main()
