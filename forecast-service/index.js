const fs = require('node:fs');
const path = require('node:path');

function readForecasts() {
  const file = process.env.FORECAST_FILE || path.join(__dirname, 'forecasts.json');
  const forecasts = JSON.parse(fs.readFileSync(file, 'utf8'));
  if (!Array.isArray(forecasts)) throw new Error('Forecast file must contain an array');
  return forecasts;
}

class ForecastService {
  static listForecasts() {
    return JSON.stringify(readForecasts());
  }

  static getForecast(symbol) {
    if (typeof symbol !== 'string' || !/^[A-Z0-9.-]{1,20}$/.test(symbol)) {
      throw new Error('A valid uppercase stock symbol is required');
    }
    const forecast = readForecasts().find((item) => item.symbol === symbol);
    if (!forecast) throw new Error(`No forecast found for ${symbol}`);
    return JSON.stringify(forecast);
  }
}

module.exports = { ForecastService };
