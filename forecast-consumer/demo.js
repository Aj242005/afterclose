const { ForecastService, GraftConfig } = require('@graft/npm-stock-forecast-service');

GraftConfig.host = process.env.GRAFT_HOST || 'ws://localhost:8080/ws';

async function main() {
  const forecasts = JSON.parse(await ForecastService.listForecasts());
  if (!Array.isArray(forecasts) || forecasts.length === 0) {
    throw new Error('Unexpected forecast response from Graftcode');
  }
  const first = JSON.parse(await ForecastService.getForecast(forecasts[0].symbol));
  if (first.symbol !== forecasts[0].symbol) throw new Error('Forecast lookup disagrees with list');
  console.log(JSON.stringify({ count: forecasts.length, firstSymbol: first.symbol, status: first.status, targetDate: first.targetDate }, null, 2));
  process.exit(0); // The Graft keeps its WebSocket open after this one-shot smoke test.
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
