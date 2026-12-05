const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { createRequire } = require('node:module');

const routes = {
  '/': ['index.html', 'text/html; charset=utf-8'],
  '/styles.css': ['styles.css', 'text/css; charset=utf-8'],
  '/app.js': ['dist/app.js', 'text/javascript; charset=utf-8'],
};
let cachedForecasts;
let cachedAt = 0;

async function graftForecasts() {
  if (cachedForecasts && Date.now() - cachedAt < 30_000) return cachedForecasts;
  const consumerRequire = createRequire(path.join(__dirname, '..', 'forecast-consumer', 'demo.js'));
  const { ForecastService, GraftConfig } = consumerRequire('@graft/npm-stock-forecast-service');
  GraftConfig.host = process.env.GRAFT_HOST || 'ws://localhost:8082/ws';
  cachedForecasts = JSON.parse(await ForecastService.listForecasts());
  cachedAt = Date.now();
  return cachedForecasts;
}

function createHandler(readForecasts = graftForecasts) {
  return async function handler(request, response) {
  if (request.method !== 'GET') {
    response.writeHead(405).end();
    return;
  }
  const url = new URL(request.url, 'http://localhost');
  const font = /^\/assets\/fonts\/([a-z0-9.-]+\.woff2)$/.exec(url.pathname);
  if (url.pathname === '/api/data') {
    try {
      const file = process.env.UI_DATA_FILE || path.join(__dirname, '..', 'data', 'ui_payload.json');
      const local = JSON.parse(await fs.promises.readFile(file, 'utf8'));
      const remote = await readForecasts();
      if (!Array.isArray(remote) || !Array.isArray(local.stocks)) throw new Error('Invalid forecast data');
      const bySymbol = new Map(remote.map((item) => [item.symbol, item]));
      const stocks = local.stocks.map((item) => {
        const forecast = bySymbol.get(item.symbol);
        if (!forecast || forecast.asOfDate !== item.asOfDate || forecast.targetDate !== item.targetDate
            || forecast.predictedClose !== item.predictedClose) {
          throw new Error(`Forecast mismatch for ${item.symbol}`);
        }
        return { ...item, ...forecast, evidence: item.evidence };
      });
      response.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
      response.end(JSON.stringify({ market: local.market, source: local.source, evaluation: local.evaluation, stocks }));
    } catch (error) {
      console.error('Dashboard data unavailable:', error.message);
      response.writeHead(503).end('Dashboard data unavailable');
    }
    return;
  }
  const route = font ? [path.join(__dirname, 'assets', 'fonts', font[1]), 'font/woff2']
    : routes[url.pathname] && [path.join(__dirname, routes[url.pathname][0]), routes[url.pathname][1]];
  if (!route) {
    response.writeHead(404).end('Not found');
    return;
  }
  fs.readFile(route[0], (error, content) => {
    if (error) {
      response.writeHead(error.code === 'ENOENT' ? 503 : 500).end('Dashboard data unavailable');
      return;
    }
    response.writeHead(200, { 'Content-Type': route[1], 'Cache-Control': 'no-store' }).end(content);
  });
  };
}

const handler = createHandler();

if (require.main === module) {
  http.createServer(handler).listen(process.env.PORT || 3000, () => {
    console.log(`Dashboard running at http://localhost:${process.env.PORT || 3000}`);
  });
}

module.exports = { handler, createHandler };
