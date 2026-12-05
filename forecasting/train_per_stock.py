"""Compare stock-specific CNN-GRU and LSTM forecasts without touching the test set for selection."""

import argparse
import json
import random
from datetime import date
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from baseline import load_bars
from train_cnn_gru import CnnGru, make_samples, metrics, split_samples


def add_causal_features(inputs):
    """Append one-sided return EMA, 5-day momentum/volatility, and volume EMA."""
    enriched = np.empty((*inputs.shape[:-1], 4), dtype=np.float32)
    for row, sequence in enumerate(inputs):
        return_ema = volume_ema = 0.0
        for index, day in enumerate(sequence):
            return_ema = 0.4 * day[0] + 0.6 * return_ema
            volume_ema = 0.4 * day[3] + 0.6 * volume_ema
            trailing = sequence[max(0, index - 4):index + 1, 0]
            enriched[row, index] = [return_ema, trailing.sum(), trailing.std(), volume_ema]
    return np.concatenate((inputs, enriched), axis=-1)


class SmallLstm(nn.Module):
    def __init__(self, feature_count):
        super().__init__()
        self.lstm = nn.LSTM(feature_count, 16, batch_first=True)
        self.head = nn.Linear(16, 1)

    def forward(self, inputs):
        _, (hidden, _) = self.lstm(inputs)
        return self.head(hidden[-1]).squeeze(-1)


def prepare(samples, mean, scale, enriched):
    inputs = np.stack([sample[2] for sample in samples])
    if enriched:
        inputs = add_causal_features(inputs)
    return torch.from_numpy(np.clip((inputs - mean) / scale, -10, 10)), np.asarray(
        [sample[3] for sample in samples], dtype=np.float32)


def fit_candidate(training, validation, testing, architecture, enriched, epochs):
    raw_train = np.stack([sample[2] for sample in training])
    if enriched:
        raw_train = add_causal_features(raw_train)
    mean = raw_train.mean(axis=(0, 1))
    scale = raw_train.std(axis=(0, 1))
    scale[scale < 1e-6] = 1
    train_x, train_y = prepare(training, mean, scale, enriched)
    val_x, val_y = prepare(validation, mean, scale, enriched)
    test_x, test_y = prepare(testing, mean, scale, enriched)

    torch.manual_seed(7)
    model = CnnGru(train_x.shape[-1]) if architecture == "cnn-gru" else SmallLstm(train_x.shape[-1])
    optimizer = torch.optim.Adam(model.parameters(), lr=0.0007, weight_decay=0.001)
    loader = DataLoader(TensorDataset(train_x, torch.from_numpy(train_y)), batch_size=128, shuffle=True)
    best_loss, best_state, stale = float('inf'), None, 0
    for _ in range(epochs):
        model.train()
        for inputs, target in loader:
            optimizer.zero_grad()
            loss = nn.functional.mse_loss(model(inputs), target)
            loss.backward()
            optimizer.step()
        model.eval()
        with torch.no_grad():
            val_pred = model(val_x).numpy()
        val_loss = float(np.mean(np.abs(val_pred - val_y)))
        if val_loss < best_loss - 1e-4:
            best_loss = val_loss
            best_state = {key: value.clone() for key, value in model.state_dict().items()}
            stale = 0
        else:
            stale += 1
            if stale >= 3:
                break

    model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        val_pred = model(val_x).numpy()
        test_pred = model(test_x).numpy()
    return val_pred, val_y, test_pred, test_y, best_state, mean, scale


def choose_shrinkage(predicted, actual):
    return min((0.0, 0.25, 0.5, 1.0), key=lambda alpha: float(np.mean(np.abs(alpha * predicted - actual))))


def train_one(symbol, bars, lookback, validation_start, test_start, epochs, output):
    training, validation, testing = split_samples(
        make_samples({symbol: bars}, lookback), validation_start, test_start
    )
    best = None
    best_cnn = None
    for architecture in ("cnn-gru", "lstm"):
        for enriched in (False, True):
            result = fit_candidate(training, validation, testing, architecture, enriched, epochs)
            val_pred, val_y, test_pred, test_y, state, mean, scale = result
            alpha = choose_shrinkage(val_pred, val_y)
            val_mae = float(np.mean(np.abs(alpha * val_pred - val_y)))
            candidate = (val_mae, architecture, enriched, alpha, test_pred, test_y, state, mean, scale)
            if best is None or val_mae < best[0]:
                best = candidate
            if architecture == "cnn-gru" and (best_cnn is None or val_mae < best_cnn[0]):
                best_cnn = candidate
    val_mae, architecture, enriched, alpha, test_pred, test_y, state, mean, scale = best
    baseline = metrics(np.zeros_like(test_y), test_y)
    selected = metrics(alpha * test_pred, test_y)
    if alpha == 0:
        selected["directionAccuracy"] = None
    majority_up = sum(sample[3] > 0 for sample in training) > len(training) / 2
    majority_direction_accuracy = round(float(np.mean((test_y > 0) == majority_up)), 4)
    output.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": state, "featureMean": torch.from_numpy(mean.copy()),
                "featureScale": torch.from_numpy(scale.copy()), "lookback": lookback,
                "architecture": architecture, "enriched": enriched, "shrinkage": alpha,
                "symbol": symbol}, output / f"{symbol}.pt")
    _, _, cnn_enriched, cnn_alpha, cnn_pred, _, cnn_state, cnn_mean, cnn_scale = best_cnn
    torch.save({"state_dict": cnn_state, "featureMean": torch.from_numpy(cnn_mean.copy()),
                "featureScale": torch.from_numpy(cnn_scale.copy()), "lookback": lookback,
                "architecture": "cnn-gru", "enriched": cnn_enriched, "shrinkage": cnn_alpha,
                "symbol": symbol}, output / f"{symbol}_cnn_gru.pt")
    return {
        "architecture": architecture,
        "causalFeatures": enriched,
        "shrinkage": alpha,
        "validationMaePct": round(val_mae, 4),
        "samples": {"train": len(training), "validation": len(validation), "test": len(testing)},
        "selectedTest": selected,
        "cnnGruTest": metrics(cnn_alpha * cnn_pred, test_y),
        "cnnGruCausalFeatures": cnn_enriched,
        "cnnGruShrinkage": cnn_alpha,
        "zeroReturnTest": baseline,
        "trainingMajorityDirectionAccuracy": majority_direction_accuracy,
        "beatsBaselineOnTest": selected["meanAbsoluteReturnErrorPct"] < baseline["meanAbsoluteReturnErrorPct"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True)
    parser.add_argument("--output", default="data/per_stock_models")
    parser.add_argument("--lookback", type=int, default=30)
    parser.add_argument("--validation-start", type=date.fromisoformat, default=date(2026, 1, 1))
    parser.add_argument("--test-start", type=date.fromisoformat, default=date(2026, 7, 1))
    parser.add_argument("--epochs", type=int, default=15)
    args = parser.parse_args()
    if args.lookback < 5 or args.epochs < 1:
        parser.error("lookback must be at least 5 and epochs at least 1")
    random.seed(7)
    np.random.seed(7)
    torch.set_num_threads(min(4, torch.get_num_threads()))
    output = Path(args.output)
    results = {}
    for symbol, bars in sorted(load_bars(args.csv).items()):
        results[symbol] = train_one(symbol, bars, args.lookback, args.validation_start,
                                    args.test_start, args.epochs, output)
        print(f"{symbol}: {results[symbol]['architecture']} enriched={results[symbol]['causalFeatures']} "
              f"shrink={results[symbol]['shrinkage']} test MAE={results[symbol]['selectedTest']['meanAbsoluteReturnErrorPct']}% "
              f"baseline={results[symbol]['zeroReturnTest']['meanAbsoluteReturnErrorPct']}%", flush=True)
    active_scores = [row["selectedTest"]["directionAccuracy"] for row in results.values() if row["shrinkage"] > 0]
    summary = {
        "stocks": len(results),
        "beatBaseline": sum(row["beatsBaselineOnTest"] for row in results.values()),
        "meanSelectedMaePct": round(float(np.mean([row["selectedTest"]["meanAbsoluteReturnErrorPct"] for row in results.values()])), 4),
        "meanBaselineMaePct": round(float(np.mean([row["zeroReturnTest"]["meanAbsoluteReturnErrorPct"] for row in results.values()])), 4),
        "activeDirectionalModels": len(active_scores),
        "meanActiveDirectionAccuracy": round(float(np.mean(active_scores)), 4) if active_scores else None,
        "meanMajorityDirectionAccuracy": round(float(np.mean([row["trainingMajorityDirectionAccuracy"] for row in results.values()])), 4),
    }
    (output / "report.json").write_text(json.dumps({"summary": summary, "stocks": results}, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
