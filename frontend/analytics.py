"""Causal, descriptive indicators for the research dashboard."""

import math
from statistics import mean, stdev


def _ema(values, period):
    if len(values) < period:
        return None
    value = mean(values[:period])
    weight = 2 / (period + 1)
    for item in values[period:]:
        value += weight * (item - value)
    return round(value, 2)


def _rsi(closes, period=14):
    if len(closes) <= period:
        return None
    changes = [b - a for a, b in zip(closes, closes[1:])]
    gains = [max(change, 0) for change in changes]
    losses = [max(-change, 0) for change in changes]
    average_gain, average_loss = mean(gains[:period]), mean(losses[:period])
    for gain, loss in zip(gains[period:], losses[period:]):
        average_gain = (average_gain * (period - 1) + gain) / period
        average_loss = (average_loss * (period - 1) + loss) / period
    return round((50 if average_gain == 0 else 100) if average_loss == 0
                 else 100 - 100 / (1 + average_gain / average_loss), 1)


def _quantile(values, probability):
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    low = int(position)
    return ordered[low] + (ordered[min(low + 1, len(ordered) - 1)] - ordered[low]) * (position - low)


def describe(bars, forecast):
    """Summarize observed bars; the direction label only describes the forecast sign."""
    closes = [bar["close"] for bar in bars]
    latest = closes[-1]
    trailing = bars[-252:]
    recent20 = closes[-21:]
    changes = [math.log(b / a) for a, b in zip(recent20, recent20[1:])]
    estimate = forecast["predictedClose"]
    recent_closes = closes[-61:]
    return_history = [math.log(b / a) for a, b in zip(recent_closes, recent_closes[1:])]
    center = mean(return_history) if return_history else 0
    return {
        "direction": "buy" if estimate > latest else "sell" if estimate < latest else "hold",
        "expectedChangePct": round(100 * (estimate / latest - 1), 3),
        "mean20": round(mean(closes[-20:]), 2) if len(closes) >= 20 else None,
        "sma50": round(mean(closes[-50:]), 2) if len(closes) >= 50 else None,
        "ema20": _ema(closes, 20),
        "rsi14": _rsi(closes),
        "high52w": round(max(bar["high"] for bar in trailing), 2),
        "low52w": round(min(bar["low"] for bar in trailing), 2),
        "averageVolume20": round(mean(bar["volume"] for bar in bars[-20:])),
        "change1mPct": round(100 * (latest / closes[-22] - 1), 2) if len(closes) >= 22 else None,
        "realizedVolatility20Pct": round(100 * stdev(changes), 2) if len(changes) >= 2 else None,
        "nextCloseEnvelope": {
            "low": round(estimate * math.exp(_quantile(return_history, 0.05) - center), 2),
            "high": round(estimate * math.exp(_quantile(return_history, 0.95) - center), 2),
            "method": "Recent 60-session return quantiles, centered on forecast; not calibrated",
        } if len(return_history) >= 20 else None,
    }
