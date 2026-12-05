"""Run one explicit NSE research issuance; preserve each published forecast forever."""

import argparse
import json
import os
import subprocess
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    subprocess.run([sys.executable, *map(str, args)], cwd=ROOT, check=True)


def explanation_matches(records):
    path = ROOT / "data" / "reasoning.json"
    if not path.exists():
        return False
    try:
        rows = {row["symbol"]: row for row in json.loads(path.read_text(encoding="utf-8"))["rows"]}
        return all(rows.get(record["symbol"], {}).get("predictedClose") == record["predictedClose"]
                   and rows[record["symbol"]]["asOfDate"] == record["asOfDate"]
                   and rows[record["symbol"]]["targetDate"] == record["targetDate"] for record in records)
    except (ValueError, KeyError, TypeError):
        return False


def publish(archive):
    records = json.loads(archive.read_text(encoding="utf-8"))
    if not records:
        raise ValueError("Archived forecast is empty")
    latest = ROOT / "data" / "issued_forecasts.json"
    if latest.exists():
        previous = json.loads(latest.read_text(encoding="utf-8"))
        if previous and previous[0]["targetDate"] > records[0]["targetDate"]:
            raise ValueError("Cannot replace a newer published forecast with an older archive")
    run("pipeline/evaluate.py")
    run("frontend/build_data.py", "--forecasts", archive)
    if not explanation_matches(records):
        run("news/explain.py")
        run("frontend/build_data.py", "--forecasts", archive)
    temporary = latest.with_suffix(".json.tmp")
    temporary.write_bytes(archive.read_bytes())
    os.replace(temporary, latest)
    print(f"Published {len(records)} archived forecasts from {archive}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, type=date.fromisoformat,
                        help="Latest completed NSE trading session")
    parser.add_argument("--target-date", required=True, type=date.fromisoformat,
                        help="Verified next NSE trading session; check exchange holidays")
    parser.add_argument("--refresh", action="store_true", help="Refresh local Yahoo research prices, RSS and company facts")
    parser.add_argument("--resume", action="store_true", help="Finish publication from an existing immutable archive")
    parser.add_argument("--epsilon", type=float, default=0.01)
    parser.add_argument("--gain", type=float, default=0.25)
    args = parser.parse_args()
    if args.target_date <= args.as_of or args.target_date > args.as_of + timedelta(days=7):
        parser.error("target-date must be the verified next trading session, within seven calendar days")
    archive = ROOT / "data" / "forecast_archive" / f"{args.as_of}_{args.target_date}.json"
    if args.resume:
        if not archive.exists():
            parser.error(f"No archived forecast to resume: {archive}")
        publish(archive)
        return
    if archive.exists():
        parser.error(f"Forecast already issued: {archive}; use --resume to finish publication")
    now = datetime.now(timezone.utc)
    nse_close = datetime.combine(args.as_of, time(16), timezone(timedelta(hours=5, minutes=30)))
    if now <= nse_close or now.date() >= args.target_date:
        parser.error("Run after the as-of close and before the target session")
    symbols = json.loads((ROOT / "news" / "watchlist.json").read_text(encoding="utf-8"))
    if args.refresh:
        run("forecasting/fetch_yahoo.py", *symbols, "--start", "2023-01-01", "--output", "data/nse_prices_20.csv")
        if (ROOT / "data" / "issued_forecasts.json").exists():
            run("pipeline/evaluate.py")
            run("frontend/build_data.py")
        run("news/fetch_rss.py", "--start", args.as_of - timedelta(days=7),
            "--end", args.as_of + timedelta(days=1))
        run("forecasting/fetch_company.py")
    run("news/analyze.py", "--start", args.as_of, "--end", args.as_of, "--resume")
    issued_at = datetime.now(timezone.utc)
    temporary = ROOT / "data" / "pending_issuance.json"
    run("forecasting/predict_per_stock.py", "--as-of", args.as_of, "--target-date", args.target_date,
        "--events", "data/news/events.json", "--issued-at", issued_at.isoformat(),
        "--epsilon", args.epsilon, "--gain", args.gain, "--apply-news", "--output", temporary)
    records = json.loads(temporary.read_text(encoding="utf-8"))
    if len(records) != len(symbols) or any(row["asOfDate"] != args.as_of.isoformat() for row in records):
        raise ValueError("Incomplete or stale issuance; nothing published")
    archive.parent.mkdir(parents=True, exist_ok=True)
    staging = archive.with_suffix(".json.tmp")
    staging.write_bytes(temporary.read_bytes())
    try:
        os.link(staging, archive)
    finally:
        staging.unlink(missing_ok=True)
    publish(archive)
    temporary.unlink()
    print(f"Archived {len(records)} immutable forecasts at {archive}")


if __name__ == "__main__":
    main()
