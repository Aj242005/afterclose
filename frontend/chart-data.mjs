export function chartSeries(stock, range) {
  const history = range ? stock.history.slice(-range) : stock.history;
  if (history.length < 2) throw new Error('At least two observed sessions are required');
  if (history.some((bar) => ![bar.open, bar.high, bar.low, bar.close].every(Number.isFinite))) {
    throw new Error('Chart history needs valid OHLC prices');
  }
  const last = history.at(-1);
  if (stock.targetDate <= last.date) throw new Error('Forecast date must follow observed history');
  const averages = (period) => stock.history.map((bar, index) => index + 1 < period ? null :
    { time: bar.date, value: stock.history.slice(index + 1 - period, index + 1)
      .reduce((sum, item) => sum + item.close, 0) / period }).filter(Boolean)
    .filter((point) => point.time >= history[0].date);
  const visible = (points) => points.filter((point) => point.time >= history[0].date);
  const ema20 = [];
  const rsi14 = [];
  let ema = null;
  let gain = 0;
  let loss = 0;
  stock.history.forEach((bar, index) => {
    if (index === 19) ema = stock.history.slice(0, 20).reduce((sum, item) => sum + item.close, 0) / 20;
    else if (index > 19) ema += (2 / 21) * (bar.close - ema);
    if (ema !== null) ema20.push({ time: bar.date, value: ema });
    if (index === 0) return;
    const change = bar.close - stock.history[index - 1].close;
    if (index <= 14) {
      gain += Math.max(change, 0);
      loss += Math.max(-change, 0);
      if (index === 14) { gain /= 14; loss /= 14; }
    } else {
      gain = (gain * 13 + Math.max(change, 0)) / 14;
      loss = (loss * 13 + Math.max(-change, 0)) / 14;
    }
    if (index >= 14) rsi14.push({ time: bar.date, value: loss === 0 ? (gain === 0 ? 50 : 100) : 100 - 100 / (1 + gain / loss) });
  });
  return {
    candles: history.map(({ date, open, high, low, close }) => ({ time: date, open, high, low, close })),
    closes: history.map(({ date, close }) => ({ time: date, value: close })),
    model: [{ time: last.date, value: last.close }, { time: stock.targetDate, value: stock.priceOnlyClose }],
    adjusted: [{ time: last.date, value: last.close }, { time: stock.targetDate, value: stock.predictedClose }],
    sma20: averages(20),
    sma50: averages(50),
    ema20: visible(ema20),
    rsi14: visible(rsi14),
  };
}
