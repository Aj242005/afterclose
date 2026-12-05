"""Join price forecasts with validated news; retrospective events produce preview only."""

import argparse
import json
import math
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "forecasting"))
from baseline import write_json


IST = timezone(timedelta(hours=5, minutes=30))


def combine_one(price, days, cutoff, epsilon, gain, calibrated=False, experimental=False):
    sigma = price["recentVolatilityPct"]
    if not math.isfinite(sigma) or sigma <= 0:
        raise ValueError("A positive recent volatility is required")
    seen, weighted, weight_total, evidence = set(), 0.0, 0.0, []
    retrospective = False
    for age, day in enumerate(reversed(days)):
        if day["status"] not in ("available", "retrospective", "no_news"):
            continue
        for event in day["events"]:
            if event["symbol"] != price["symbol"] or (event["id"], event["symbol"]) in seen:
                continue
            published = datetime.fromisoformat(event["publishedAt"])
            collected = datetime.fromisoformat(event["collectedAt"])
            if published > cutoff:
                continue
            seen.add((event["id"], event["symbol"]))
            if collected > cutoff:
                retrospective = True
            weight = 0.5 ** (age / 2)
            weighted += weight * event["direction"] * event["confidence"]
            weight_total += weight
            evidence.append({"id": event["id"], "url": event["url"],
                             "evidence": event["evidence"], "direction": event["direction"]})
    score = weighted / weight_total if weight_total else 0.0
    raw_shift = gain * sigma * score
    limit = sigma * math.sqrt(2 * epsilon)
    candidate = max(-limit, min(limit, raw_shift))
    available = bool(evidence) and not retrospective and epsilon > 0 and (calibrated or experimental)
    applied = candidate if available else 0.0
    base_return = price["priceReturnPct"]
    last_close = price["lastClose"]
    return {**price, "cutoff": cutoff.isoformat(),
            "predictedClose": round(last_close * math.exp((base_return + applied) / 100), 4),
            "newsAdjustmentPct": round(applied, 6),
            "newsStatus": "retrospective_preview" if retrospective else
                          "experimental_adjusted" if available and experimental and not calibrated else
                          "applied" if available else "uncalibrated_preview" if evidence else "no_news",
            "newsScore": round(score, 6), "candidateNewsShiftPct": round(candidate, 6),
            "klProxy": round(candidate * candidate / (2 * sigma * sigma), 6),
            "epsilon": epsilon, "previewClose": round(last_close * math.exp((base_return + candidate) / 100), 4),
            "evidence": evidence[:5], "action": "hold"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", default="data/selected_price_forecasts.json")
    parser.add_argument("--events", default="data/news/events.json")
    parser.add_argument("--as-of", required=True, type=date.fromisoformat)
    parser.add_argument("--epsilon", type=float, default=0.0)
    parser.add_argument("--gain", type=float, default=0.25)
    parser.add_argument("--output", default="data/fusion_preview.json")
    args = parser.parse_args()
    if not math.isfinite(args.epsilon) or args.epsilon < 0 or not math.isfinite(args.gain) or args.gain < 0:
        parser.error("epsilon and gain must be finite and nonnegative")
    cutoff = datetime.combine(args.as_of, time(16), IST).astimezone(timezone.utc)
    prices = json.loads(Path(args.prices).read_text(encoding="utf-8"))
    days = [day for day in json.loads(Path(args.events).read_text(encoding="utf-8"))
            if datetime.fromisoformat(day["cutoff"]) <= cutoff][-5:]
    if any(price["asOfDate"] != args.as_of.isoformat() for price in prices):
        raise ValueError("Price forecast as-of date mismatch")
    output = [combine_one(price, days, cutoff, args.epsilon, args.gain) for price in prices]
    write_json(args.output, output)
    print(f"Wrote {len(output)} fusion records; {sum(row['newsAdjustmentPct'] != 0 for row in output)} applied adjustments")


if __name__ == "__main__":
    main()
