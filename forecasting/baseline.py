"""Cutoff-aware daily baseline for research, using only Python's standard library."""

import argparse
import csv
import json
import math
import os
import re
import tempfile
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path


REQUIRED = {"symbol", "date", "open", "high", "low", "close", "volume"}


def load_bars(path):
    groups = defaultdict(list)
    with open(path, newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if not REQUIRED.issubset(reader.fieldnames or []):
            raise ValueError(f"CSV needs columns: {', '.join(sorted(REQUIRED))}")
        for line, row in enumerate(reader, 2):
            try:
                symbol = row["symbol"].strip().upper()
                traded_on = date.fromisoformat(row["date"])
                prices = {key: float(row[key]) for key in ("open", "high", "low", "close")}
                volume = float(row["volume"])
            except (TypeError, ValueError) as error:
                raise ValueError(f"Invalid bar on CSV line {line}") from error
            if not re.fullmatch(r"[A-Z0-9.-]{1,20}", symbol) or any(not math.isfinite(x) or x <= 0 for x in prices.values()):
                raise ValueError(f"Invalid symbol or price on CSV line {line}")
            if not math.isfinite(volume) or volume < 0:
                raise ValueError(f"Invalid volume on CSV line {line}")
            if prices["low"] > min(prices["open"], prices["close"]) or prices["high"] < max(prices["open"], prices["close"]):
                raise ValueError(f"Inconsistent OHLC on CSV line {line}")
            groups[symbol].append({"date": traded_on, **prices, "volume": volume})
    if not groups:
        raise ValueError("CSV has no price bars")
    for symbol, bars in groups.items():
        bars.sort(key=lambda bar: bar["date"])
        if len({bar["date"] for bar in bars}) != len(bars):
            raise ValueError(f"Duplicate trading date for {symbol}")
    return groups


def quantile(values, probability):
    ordered = sorted(values)
    position = probability * (len(ordered) - 1)
    lower = math.floor(position)
    fraction = position - lower
    return ordered[lower] * (1 - fraction) + ordered[min(lower + 1, len(ordered) - 1)] * fraction


def estimate(bars, window):
    if len(bars) < window + 1:
        raise ValueError(f"Need at least {window + 1} bars")
    recent = bars[-(window + 1):]
    returns = [recent[i]["close"] / recent[i - 1]["close"] - 1 for i in range(1, len(recent))]
    last_close = recent[-1]["close"]
    lower_return = min(0, quantile(returns, 0.05))
    upper_return = max(0, quantile(returns, 0.95))
    return {
        "lastClose": round(last_close, 4),
        "predictedClose": round(last_close, 4),
        "low": round(last_close * (1 + lower_return), 4),
        "high": round(last_close * (1 + upper_return), 4),
        "upProbability": round((sum(value > 0 for value in returns) + 1) / (window + 2), 4),
    }


def backtest(bars, window):
    if len(bars) < window + 21:
        raise ValueError(f"Need at least {window + 21} bars for 20 test predictions")
    outcomes = []
    for index in range(window, len(bars) - 1):
        prediction = estimate(bars[:index + 1], window)
        actual = bars[index + 1]["close"]
        outcomes.append({
            "absolute_error": abs(prediction["predictedClose"] - actual),
            "absolute_return_error": abs(prediction["predictedClose"] / bars[index]["close"] - actual / bars[index]["close"]),
            "brier": (prediction["upProbability"] - float(actual > bars[index]["close"])) ** 2,
            "covered": prediction["low"] <= actual <= prediction["high"],
        })
    count = len(outcomes)
    return {
        "predictions": count,
        "meanAbsolutePriceError": round(sum(item["absolute_error"] for item in outcomes) / count, 4),
        "meanAbsoluteReturnError": round(sum(item["absolute_return_error"] for item in outcomes) / count, 6),
        "brierScore": round(sum(item["brier"] for item in outcomes) / count, 4),
        "intervalCoverage": round(sum(item["covered"] for item in outcomes) / count, 4),
    }


def build(groups, exchange, as_of, target_date, source, window):
    cutoff = datetime.fromisoformat(as_of)
    if cutoff.tzinfo is None:
        raise ValueError("as-of time must include a UTC offset")
    target = date.fromisoformat(target_date)
    if target <= cutoff.date():
        raise ValueError("target date must follow the as-of date")
    forecasts, scores = [], {}
    for symbol, bars in sorted(groups.items()):
        if bars[-1]["date"] != cutoff.date():
            raise ValueError(f"Latest bar for {symbol} is not the as-of date")
        prediction = estimate(bars, window)
        scores[symbol] = backtest(bars, window)
        forecasts.append({
            "exchange": exchange,
            "symbol": symbol,
            "asOf": as_of,
            "targetDate": target_date,
            **prediction,
            "action": "hold",
            "modelVersion": "persistence-1",
            "priceOnlyClose": prediction["predictedClose"],
            "newsAdjustment": 0,
            "evidence": [],
            "status": "experimental",
            "priceSource": source,
            "intervalMeaning": "90% empirical interval for next closing price",
        })
    return forecasts, scores


def write_json(path, payload):
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=destination.parent, suffix=".tmp", encoding="utf-8", delete=False) as temp:
        json.dump(payload, temp, indent=2)
        temporary_path = temp.name
    os.replace(temporary_path, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True, help="Adjusted daily OHLCV CSV with symbol and date columns")
    parser.add_argument("--exchange", required=True)
    parser.add_argument("--source", required=True, help="Name of the permitted data source")
    parser.add_argument("--as-of", required=True, help="ISO timestamp with exchange UTC offset")
    parser.add_argument("--target-date", required=True, help="Next actual trading date, YYYY-MM-DD")
    parser.add_argument("--output", required=True, help="Forecast JSON path, e.g. forecast-service/forecasts.json")
    parser.add_argument("--scorecard", required=True, help="Backtest report JSON path")
    parser.add_argument("--window", type=int, default=60)
    args = parser.parse_args()
    if args.window < 20:
        parser.error("window must be at least 20 bars")
    forecasts, scores = build(load_bars(args.csv), args.exchange, args.as_of, args.target_date, args.source, args.window)
    write_json(args.output, forecasts)
    write_json(args.scorecard, scores)
    print(f"Wrote {len(forecasts)} experimental forecasts and a walk-forward scorecard")


if __name__ == "__main__":
    main()
