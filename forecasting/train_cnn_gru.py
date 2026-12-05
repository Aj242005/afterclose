"""Train a pooled next-day return CNN-GRU for private research."""

import argparse
import json
import math
import random
from datetime import date
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from baseline import load_bars


def raw_features(bars):
    features = []
    for index in range(1, len(bars)):
        current, previous = bars[index], bars[index - 1]
        features.append([
                math.log(current["close"] / previous["close"]),
                math.log(current["high"] / current["low"]),
                math.log(current["close"] / current["open"]),
                math.log1p(current["volume"]) - math.log1p(previous["volume"]),
        ])
    return np.asarray(features, dtype=np.float32)


def make_samples(groups, lookback):
    samples = []
    for symbol, bars in sorted(groups.items()):
        features = raw_features(bars)
        for end in range(lookback - 1, len(features) - 1):
            target_index = end + 2
            samples.append((
                bars[target_index]["date"],
                symbol,
                features[end - lookback + 1:end + 1],
                100 * math.log(bars[target_index]["close"] / bars[target_index - 1]["close"]),
            ))
    return samples


class CnnGru(nn.Module):
    def __init__(self, feature_count):
        super().__init__()
        self.conv = nn.Conv1d(feature_count, 16, kernel_size=3, padding=1)
        self.gru = nn.GRU(16, 16, batch_first=True)
        self.head = nn.Linear(16, 1)

    def forward(self, inputs):
        sequence = torch.relu(self.conv(inputs.transpose(1, 2))).transpose(1, 2)
        _, hidden = self.gru(sequence)
        return self.head(hidden[-1]).squeeze(-1)


def split_samples(samples, validation_start, test_start):
    if validation_start >= test_start:
        raise ValueError("Validation start must precede test start")
    train = [sample for sample in samples if sample[0] < validation_start]
    validation = [sample for sample in samples if validation_start <= sample[0] < test_start]
    test = [sample for sample in samples if sample[0] >= test_start]
    if min(map(len, (train, validation, test))) < 100:
        raise ValueError("Each chronological split needs at least 100 samples")
    return train, validation, test


def arrays(samples, mean, scale):
    inputs = np.stack([sample[2] for sample in samples])
    targets = np.asarray([sample[3] for sample in samples], dtype=np.float32)
    inputs = np.clip((inputs - mean) / scale, -10, 10)
    return torch.from_numpy(inputs), torch.from_numpy(targets)


def metrics(predicted, actual):
    return {
        "meanAbsoluteReturnErrorPct": round(float(np.mean(np.abs(predicted - actual))), 4),
        "directionAccuracy": round(float(np.mean((predicted > 0) == (actual > 0))), 4),
    }


def train(groups, lookback, validation_start, test_start, epochs, output):
    random.seed(7)
    np.random.seed(7)
    torch.manual_seed(7)
    torch.set_num_threads(min(4, torch.get_num_threads()))
    training, validation, testing = split_samples(make_samples(groups, lookback), validation_start, test_start)
    raw_train = np.stack([sample[2] for sample in training])
    mean = raw_train.mean(axis=(0, 1))
    scale = raw_train.std(axis=(0, 1))
    scale[scale < 1e-6] = 1
    train_x, train_y = arrays(training, mean, scale)
    val_x, val_y = arrays(validation, mean, scale)
    test_x, test_y = arrays(testing, mean, scale)

    model = CnnGru(train_x.shape[-1])
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    loader = DataLoader(TensorDataset(train_x, train_y), batch_size=256, shuffle=True)
    best_loss, best_state, best_epoch, stale = float('inf'), None, 0, 0
    for epoch in range(1, epochs + 1):
        model.train()
        for inputs, targets in loader:
            optimizer.zero_grad()
            loss = nn.functional.mse_loss(model(inputs), targets)
            loss.backward()
            optimizer.step()
        model.eval()
        with torch.no_grad():
            validation_loss = nn.functional.mse_loss(model(val_x), val_y).item()
        print(f"epoch {epoch}: validation MSE {validation_loss:.4f}", flush=True)
        if validation_loss < best_loss - 1e-4:
            best_loss = validation_loss
            best_state = {key: value.cpu().clone() for key, value in model.state_dict().items()}
            best_epoch, stale = epoch, 0
        else:
            stale += 1
            if stale >= 3:
                break

    model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        predicted = model(test_x).numpy()
    actual = test_y.numpy()
    mean_train_return = float(train_y.mean())
    report = {
        "source": "local research CSV",
        "symbols": len(groups),
        "samples": {"train": len(training), "validation": len(validation), "test": len(testing)},
        "splitDates": {"validationStart": str(validation_start), "testStart": str(test_start)},
        "lookbackSessions": lookback,
        "selectedEpoch": best_epoch,
        "cnnGru": metrics(predicted, actual),
        "zeroReturnBaseline": metrics(np.zeros_like(actual), actual),
        "trainingMeanBaseline": metrics(np.full_like(actual, mean_train_return), actual),
    }
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": best_state, "featureMean": torch.from_numpy(mean.copy()),
                "featureScale": torch.from_numpy(scale.copy()),
                "lookback": lookback, "symbols": sorted(groups)}, output / "cnn_gru.pt")
    (output / "training_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True)
    parser.add_argument("--output", default="data/model")
    parser.add_argument("--lookback", type=int, default=30)
    parser.add_argument("--validation-start", type=date.fromisoformat, default=date(2026, 1, 1))
    parser.add_argument("--test-start", type=date.fromisoformat, default=date(2026, 7, 1))
    parser.add_argument("--epochs", type=int, default=12)
    args = parser.parse_args()
    if args.lookback < 3 or args.epochs < 1:
        parser.error("lookback must be at least 3 and epochs at least 1")
    print(json.dumps(train(load_bars(args.csv), args.lookback, args.validation_start,
                           args.test_start, args.epochs, args.output), indent=2))


if __name__ == "__main__":
    main()
