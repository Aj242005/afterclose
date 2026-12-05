"""Score archived forecasts only after their target closing prices are observed."""

import argparse
import json
import random
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "forecasting"))
from baseline import load_bars, write_json


def evaluate(issued, groups):
    actual = {(symbol, bar["date"].isoformat()): bar["close"]
              for symbol, bars in groups.items() for bar in bars}
    rows = []
    excluded = 0
    for record in issued:
        symbol, target = record["symbol"], record["targetDate"]
        try:
            issued_at = datetime.fromisoformat(record["issuedAt"])
            local_issue = issued_at.astimezone(ZoneInfo("Asia/Kolkata")) if issued_at.tzinfo else None
            target_open = datetime.combine(datetime.fromisoformat(target).date(), time(9, 15),
                                           ZoneInfo("Asia/Kolkata"))
            as_of_close = datetime.combine(datetime.fromisoformat(record["asOfDate"]).date(), time(16),
                                            ZoneInfo("Asia/Kolkata"))
            if local_issue is None or not as_of_close < local_issue < target_open:
                excluded += 1
                continue
        except (KeyError, TypeError, ValueError):
            excluded += 1
            continue
        close = actual.get((symbol, target))
        if close is None:
            continue
        last = record["lastClose"]
        if record["asOfDate"] >= target or last <= 0:
            raise ValueError(f"Invalid forecast cutoff for {symbol}")
        rows.append({"symbol": symbol, "asOfDate": record["asOfDate"], "targetDate": target,
                     "actualClose": close,
                     "baselineAbsoluteErrorPct": round(100 * abs(last - close) / last, 4),
                     "priceAbsoluteErrorPct": round(100 * abs(record["priceOnlyClose"] - close) / last, 4),
                     "adjustedAbsoluteErrorPct": round(100 * abs(record["predictedClose"] - close) / last, 4),
                     "priceDirectionCorrect": (record["priceOnlyClose"] > last) == (close > last),
                     "adjustedDirectionCorrect": (record["predictedClose"] > last) == (close > last)})
    summary = {"scored": len(rows), "pending": len(issued) - len(rows) - excluded,
               "excludedNonProspective": excluded}
    if rows:
        for metric in ("baselineAbsoluteErrorPct", "priceAbsoluteErrorPct", "adjustedAbsoluteErrorPct"):
            summary["mean" + metric[0].upper() + metric[1:]] = round(sum(row[metric] for row in rows) / len(rows), 4)
        for metric in ("priceDirectionCorrect", "adjustedDirectionCorrect"):
            summary[metric + "Rate"] = round(sum(row[metric] for row in rows) / len(rows), 4)
    days = sorted({row["targetDate"] for row in rows})
    summary["scoredSessions"] = len(days)
    summary["semanticEvidence"] = "insufficient_data"
    if days:
        daily = [sum(row["priceAbsoluteErrorPct"] - row["adjustedAbsoluteErrorPct"]
                     for row in rows if row["targetDate"] == day) /
                 sum(row["targetDate"] == day for row in rows) for day in days]
        summary["meanDailyNewsImprovementPct"] = round(sum(daily) / len(daily), 4)
        if len(days) >= 30:
            generator = random.Random(7)
            estimates = sorted(sum(generator.choices(daily, k=len(daily))) / len(daily) for _ in range(2000))
            summary["newsImprovementCi95Pct"] = [round(estimates[49], 4), round(estimates[1949], 4)]
            summary["semanticEvidence"] = ("lower_error_observed" if estimates[49] > 0 else
                                           "no_reliable_improvement")
    return {"summary": summary, "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", default="data/forecast_archive")
    parser.add_argument("--prices", default="data/nse_prices_20.csv")
    parser.add_argument("--output", default="data/outcome_scorecard.json")
    args = parser.parse_args()
    issued = [row for file in sorted(Path(args.archive).glob("*.json"))
              for row in json.loads(file.read_text(encoding="utf-8"))]
    report = evaluate(issued, load_bars(args.prices))
    write_json(args.output, report)
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
