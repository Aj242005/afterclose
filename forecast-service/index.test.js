const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { ForecastService } = require('./index');

test('lists explicitly labelled demo forecasts', () => {
  const forecasts = JSON.parse(ForecastService.listForecasts());
  assert.equal(forecasts.length, 2);
  assert.ok(forecasts.every((item) => item.status === 'demo'));
});

test('finds a symbol and rejects invalid or missing symbols', () => {
  assert.equal(JSON.parse(ForecastService.getForecast('ALPHA')).symbol, 'ALPHA');
  assert.throws(() => ForecastService.getForecast('../secret'), /valid uppercase/);
  assert.throws(() => ForecastService.getForecast('UNKNOWN'), /No forecast found/);
});

test('reads a newly written forecast file without restarting', () => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'forecast-'));
  const file = path.join(folder, 'forecasts.json');
  const previous = process.env.FORECAST_FILE;
  try {
    process.env.FORECAST_FILE = file;
    fs.writeFileSync(file, JSON.stringify([{ symbol: 'TEST', status: 'experimental' }]));
    assert.equal(JSON.parse(ForecastService.getForecast('TEST')).status, 'experimental');
    fs.writeFileSync(file, JSON.stringify([{ symbol: 'NEXT', status: 'experimental' }]));
    assert.equal(JSON.parse(ForecastService.listForecasts())[0].symbol, 'NEXT');
  } finally {
    if (previous === undefined) delete process.env.FORECAST_FILE;
    else process.env.FORECAST_FILE = previous;
    fs.rmSync(folder, { recursive: true, force: true });
  }
});
