import test from 'node:test';
import assert from 'node:assert/strict';
import { chartSeries } from './chart-data.mjs';

const stock = {
  targetDate: '2026-12-07', priceOnlyClose: 102, predictedClose: 103,
  history: Array.from({ length: 90 }, (_, index) => {
    const date = new Date(Date.UTC(2026, 7, 1 + index)).toISOString().slice(0, 10);
    return { date, open: 99, high: 103, low: 98, close: 100 };
  }),
};
stock.history.at(-1).date = '2026-12-04';

test('forecast occupies one session after observed candles in every range', () => {
  for (const range of [22, 66, 90, 0]) {
    const series = chartSeries(stock, range);
    assert.equal(series.candles.length, range || stock.history.length);
    assert.equal(series.adjusted.length, 2);
    assert.equal(series.adjusted[0].time, series.candles.at(-1).time);
    assert.equal(series.adjusted[1].time, stock.targetDate);
    assert.equal(series.sma20.at(-1).value, 100);
    assert.equal(series.ema20.at(-1).value, 100);
    assert.equal(series.rsi14.at(-1).value, 50);
  }
});
