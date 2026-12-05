"""Create research price forecasts from validation-selected per-stock checkpoints."""

import argparse
import json
import math
import sys
from datetime import date, datetime
from pathlib import Path

import numpy as np
import torch

from baseline import load_bars, write_json
from train_cnn_gru import CnnGru, raw_features
from train_per_stock import SmallLstm, add_causal_features

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fusion"))
from build import combine_one


def predict_one(symbol, bars, checkpoint_path):
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    if checkpoint["symbol"] != symbol:
        raise ValueError(f"Checkpoint symbol mismatch for {symbol}")
    lookback = checkpoint["lookback"]
    if len(bars) < max(lookback + 1, 61):
        raise ValueError(f"Insufficient price history for {symbol}")
    features = raw_features(bars[-(lookback + 1):])[None, :, :]
    if checkpoint["enriched"]:
        features = add_causal_features(features)
    mean = checkpoint["featureMean"].numpy()
    scale = checkpoint["featureScale"].numpy()
    inputs = torch.from_numpy(np.clip((features - mean) / scale, -10, 10).astype(np.float32))
    model = CnnGru(inputs.shape[-1]) if checkpoint["architecture"] == "cnn-gru" else SmallLstm(inputs.shape[-1])
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    with torch.no_grad():
        predicted_return_pct = float(model(inputs).item()) * checkpoint["shrinkage"]
    recent = bars[-61:]
    historical_returns = [100 * math.log(recent[i]["close"] / recent[i - 1]["close"])
                          for i in range(1, len(recent))]
    last_close = bars[-1]["close"]
    return {"symbol": symbol, "asOfDate": bars[-1]["date"].isoformat(),
            "lastClose": round(last_close, 4), "priceReturnPct": round(predicted_return_pct, 6),
            "priceOnlyClose": round(last_close * math.exp(predicted_return_pct / 100), 4),
            "recentVolatilityPct": round(float(np.std(historical_returns, ddof=1)), 6),
            "architecture": checkpoint["architecture"], "shrinkage": checkpoint["shrinkage"],
            "status": "experimental"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default="data/nse_prices_20.csv")
    parser.add_argument("--watchlist", default="news/watchlist.json")
    parser.add_argument("--models", default="data/per_stock_models")
    parser.add_argument("--output", default="data/selected_price_forecasts.json")
    parser.add_argument("--as-of", required=True, type=date.fromisoformat)
    parser.add_argument("--target-date", required=True, type=date.fromisoformat)
    parser.add_argument("--events", help="Validated OpenRouter event JSON")
    parser.add_argument("--issued-at", type=datetime.fromisoformat, help="Timestamp when this forecast is issued")
    parser.add_argument("--epsilon", type=float, default=0.0)
    parser.add_argument("--gain", type=float, default=0.25)
    parser.add_argument("--apply-news", action="store_true", help="Apply an explicitly experimental bounded news shift")
    parser.add_argument("--cnn-gru-only", action="store_true", help="Use the saved CNN-GRU candidate for every stock")
    args = parser.parse_args()
    if args.target_date <= args.as_of:
        parser.error("target date must follow as-of date")
    if args.apply_news and (not args.events or not args.issued_at or args.issued_at.tzinfo is None):
        parser.error("--apply-news requires --events and timezone-aware --issued-at")
    if not math.isfinite(args.epsilon) or args.epsilon < 0 or not math.isfinite(args.gain) or args.gain < 0:
        parser.error("epsilon and gain must be finite and nonnegative")
    if args.issued_at and (args.issued_at.tzinfo is None or not args.as_of <= args.issued_at.date() < args.target_date):
        parser.error("issued-at must be timezone-aware, on or after as-of, and before target date")
    groups = load_bars(args.csv)
    symbols = json.loads(Path(args.watchlist).read_text(encoding="utf-8"))
    days = []
    if args.events:
        if not args.issued_at:
            parser.error("--events requires --issued-at")
        days = [day for day in json.loads(Path(args.events).read_text(encoding="utf-8"))
                if datetime.fromisoformat(day["cutoff"]) <= args.issued_at][-5:]
    forecasts = []
    for symbol in sorted(symbols):
        bars = [bar for bar in groups[symbol] if bar["date"] <= args.as_of]
        if not bars or bars[-1]["date"] != args.as_of:
            raise ValueError(f"Missing as-of bar for {symbol}")
        suffix = "_cnn_gru.pt" if args.cnn_gru_only else ".pt"
        forecast = predict_one(symbol, bars, Path(args.models) / f"{symbol}{suffix}")
        forecast["targetDate"] = args.target_date.isoformat()
        if args.events:
            forecast = combine_one(forecast, days, args.issued_at, args.epsilon, args.gain,
                                   experimental=args.apply_news)
            forecast["issuedAt"] = args.issued_at.isoformat()
        forecasts.append(forecast)
    write_json(args.output, forecasts)
    print(f"Wrote {len(forecasts)} experimental price forecasts")


if __name__ == "__main__":
    main()
