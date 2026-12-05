"""Calendar-aware local research runner, intended for a daily 17:00 IST task."""

import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas_market_calendars as mcal


def session_dates(today):
    calendar = mcal.get_calendar("NSE")
    sessions = [item.date() for item in calendar.valid_days(today, today + timedelta(days=7))]
    if today not in sessions:
        return None
    return today, next((item for item in sessions if item > today), None)


def published(root, as_of, target):
    latest = root / "data" / "issued_forecasts.json"
    dashboard = root / "data" / "ui_payload.json"
    if not latest.exists() or not dashboard.exists():
        return False
    try:
        issued = json.loads(latest.read_text(encoding="utf-8"))
        stocks = json.loads(dashboard.read_text(encoding="utf-8"))["stocks"]
        return bool(issued) and len(issued) == len(stocks) and all(
            row["asOfDate"] == as_of.isoformat() and row["targetDate"] == target.isoformat()
            and any(stock["symbol"] == row["symbol"]
                    and stock.get("asOfDate") == row["asOfDate"]
                    and stock.get("targetDate") == row["targetDate"]
                    and stock.get("predictedClose") == row["predictedClose"]
                    and stock.get("reasoning") for stock in stocks)
            for row in issued)
    except (ValueError, KeyError, TypeError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    if now.hour < 17:
        print("Waiting for the 17:00 IST research cutoff")
        return
    dates = session_dates(now.date())
    if dates is None:
        print("No regular NSE equity session today")
        return
    if dates[1] is None:
        raise ValueError("NSE calendar has no next session within seven days")
    root = Path(__file__).resolve().parents[1]
    archive = root / "data" / "forecast_archive" / f"{dates[0]}_{dates[1]}.json"
    if published(root, *dates):
        print(f"Forecast already published for {dates[1]}")
        return
    command = [sys.executable, str(Path(__file__).with_name("run_daily.py")),
               "--as-of", dates[0].isoformat(), "--target-date", dates[1].isoformat(),
               "--resume" if archive.exists() else "--refresh"]
    print(" ".join(command))
    if not args.dry_run:
        subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
