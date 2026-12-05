"""Package local research prices and issued forecasts for the dashboard."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "forecasting"))
from baseline import load_bars, write_json
from analytics import describe


def build(forecasts, groups, sessions=None, names=None, articles=None, company=None, report=None,
          reasoning=None, evaluation=None):
    stocks = []
    by_article = {item["id"]: item for item in articles or []}
    by_reasoning = {item["symbol"]: item for item in (reasoning or {}).get("rows", [])}
    by_outcome = {(item["symbol"], item["asOfDate"], item["targetDate"]): item
                  for item in (evaluation or {}).get("rows", [])}
    latest_outcome = {}
    for item in (evaluation or {}).get("rows", []):
        if item["symbol"] not in latest_outcome or item["targetDate"] > latest_outcome[item["symbol"]]["targetDate"]:
            latest_outcome[item["symbol"]] = item
    for forecast in forecasts:
        symbol = forecast["symbol"]
        bars = [bar for bar in groups[symbol] if bar["date"].isoformat() <= forecast["asOfDate"]]
        if not bars or bars[-1]["date"].isoformat() != forecast["asOfDate"]:
            raise ValueError(f"Missing price bar for {symbol} on its as-of date")
        evidence = []
        for event in forecast.get("evidence", []):
            article = by_article.get(event["id"], {})
            evidence.append({**event, "title": article.get("title", event["evidence"]),
                             "source": article.get("source", "Source unavailable"),
                             "publishedAt": article.get("publishedAt")})
        facts = (company or {}).get("stocks", {}).get(symbol, {})
        diagnostics = (report or {}).get("stocks", {}).get(symbol, {})
        explanation = by_reasoning.get(symbol)
        if explanation and (explanation["asOfDate"] != forecast["asOfDate"]
                            or explanation["targetDate"] != forecast["targetDate"]
                            or explanation["predictedClose"] != forecast["predictedClose"]):
            explanation = None
        stocks.append({**forecast, "name": (names or {}).get(symbol, symbol), "evidence": evidence,
                       "reasoning": explanation,
                       "outcome": by_outcome.get((symbol, forecast["asOfDate"], forecast["targetDate"])),
                       "recentOutcome": latest_outcome.get(symbol),
                       "statistics": describe(bars, forecast), "fundamentals": facts,
                       "fundamentalsCollectedAt": (company or {}).get("collectedAt"),
                       "modelDiagnostics": {key: diagnostics.get(key) for key in
                                            ("validationMaePct", "selectedTest", "zeroReturnTest", "samples")},
                       "history": [
                           {"date": bar["date"].isoformat(),
                            **{key: round(bar[key], 4) for key in ("open", "high", "low", "close")},
                            "volume": round(bar["volume"])}
                           for bar in (bars[-sessions:] if sessions else bars)]})
    return {"market": "NSE India", "source": "Yahoo local research feed",
            "evaluation": (evaluation or {}).get("summary", {"scored": 0, "pending": len(forecasts),
                                                        "scoredSessions": 0, "semanticEvidence": "insufficient_data"}),
            "stocks": stocks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--forecasts", default="data/issued_forecasts.json")
    parser.add_argument("--prices", default="data/nse_prices_20.csv")
    parser.add_argument("--watchlist", default="news/watchlist.json")
    parser.add_argument("--articles", default="data/news/articles.json")
    parser.add_argument("--output", default="data/ui_payload.json")
    parser.add_argument("--company", default="data/company_facts.json")
    parser.add_argument("--report", default="data/per_stock_models/report.json")
    parser.add_argument("--reasoning", default="data/reasoning.json")
    parser.add_argument("--scorecard", default="data/outcome_scorecard.json")
    args = parser.parse_args()
    forecasts = json.loads(Path(args.forecasts).read_text(encoding="utf-8"))
    watchlist = json.loads(Path(args.watchlist).read_text(encoding="utf-8"))
    articles = json.loads(Path(args.articles).read_text(encoding="utf-8"))
    company = json.loads(Path(args.company).read_text(encoding="utf-8")) if Path(args.company).exists() else None
    report = json.loads(Path(args.report).read_text(encoding="utf-8")) if Path(args.report).exists() else None
    reasoning = json.loads(Path(args.reasoning).read_text(encoding="utf-8")) if Path(args.reasoning).exists() else None
    evaluation = json.loads(Path(args.scorecard).read_text(encoding="utf-8")) if Path(args.scorecard).exists() else None
    payload = build(forecasts, load_bars(args.prices), names={key: value[0] for key, value in watchlist.items()},
                    articles=articles, company=company, report=report, reasoning=reasoning, evaluation=evaluation)
    write_json(args.output, payload)
    print(f"Wrote dashboard data for {len(payload['stocks'])} stocks")


if __name__ == "__main__":
    main()
