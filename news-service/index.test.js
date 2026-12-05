const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { NewsService } = require('./index');

test('returns only validated events for the requested symbol and cutoff', () => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'news-'));
  const file = path.join(folder, 'events.json');
  const previous = process.env.NEWS_EVENTS_FILE;
  const cutoff = '2026-12-04T10:30:00+00:00';
  try {
    process.env.NEWS_EVENTS_FILE = file;
    fs.writeFileSync(file, JSON.stringify([{ cutoff, status: 'retrospective', events: [
      { symbol: 'TCS', evidence: 'deal' }, { symbol: 'RELIANCE', evidence: 'earnings' }
    ] }]));
    const result = JSON.parse(NewsService.getEvents('TCS', cutoff));
    assert.equal(result.status, 'retrospective');
    assert.deepEqual(result.events, [{ symbol: 'TCS', evidence: 'deal' }]);
    assert.throws(() => NewsService.getEvents('../file', cutoff), /valid uppercase/);
    assert.throws(() => NewsService.getEvents('TCS', 'bad'), /ISO cutoff/);
  } finally {
    if (previous === undefined) delete process.env.NEWS_EVENTS_FILE;
    else process.env.NEWS_EVENTS_FILE = previous;
    fs.rmSync(folder, { recursive: true, force: true });
  }
});
