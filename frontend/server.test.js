const test = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createHandler } = require('./server');

test('serves dashboard data and rejects unknown paths', async () => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'dashboard-'));
  const file = path.join(folder, 'data.json');
  const oldFile = process.env.UI_DATA_FILE;
  process.env.UI_DATA_FILE = file;
  fs.writeFileSync(file, JSON.stringify({ market: 'NSE India', source: 'fixture', stocks: [
    { symbol: 'TCS', name: 'Tata Consultancy Services', asOfDate: '2026-12-04',
      targetDate: '2026-12-07', history: [{ date: '2026-12-04', open: 99, high: 102, low: 98, close: 100 }],
      evidence: [{ id: 'news-1', title: 'TCS wins a contract', source: 'Example News' }],
      reasoning: { status: 'model_selected', drivers: [{ id: 'price', text: 'Grounded' }] }, predictedClose: 101 }
  ], evaluation: { scored: 0, pending: 1, semanticEvidence: 'insufficient_data' } }));
  const server = http.createServer(createHandler(async () => {
    return [{ symbol: 'TCS', asOfDate: '2026-12-04', targetDate: '2026-12-07',
      evidence: [{ id: 'news-1', evidence: 'contract' }], predictedClose: 101 }];
  })).listen(0);
  try {
    const base = `http://localhost:${server.address().port}`;
    const data = await fetch(`${base}/api/data`);
    assert.equal(data.status, 200);
    const payload = await data.json();
    assert.equal(payload.stocks.length, 1);
    assert.equal(payload.stocks[0].predictedClose, 101);
    assert.equal(payload.stocks[0].history[0].close, 100);
    assert.equal(payload.stocks[0].history[0].high, 102);
    assert.equal(payload.stocks[0].evidence[0].title, 'TCS wins a contract');
    assert.equal(payload.stocks[0].reasoning.drivers[0].text, 'Grounded');
    assert.equal(payload.evaluation.semanticEvidence, 'insufficient_data');
    assert.equal((await fetch(`${base}/../secret`)).status, 404);
    const stale = JSON.parse(fs.readFileSync(file));
    stale.stocks[0].predictedClose = 102;
    fs.writeFileSync(file, JSON.stringify(stale));
    assert.equal((await fetch(`${base}/api/data`)).status, 503);
  } finally {
    server.close();
    if (oldFile === undefined) delete process.env.UI_DATA_FILE;
    else process.env.UI_DATA_FILE = oldFile;
    fs.rmSync(folder, { recursive: true, force: true });
  }
});
