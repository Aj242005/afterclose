const fs = require('node:fs');
const path = require('node:path');

function readEvents() {
  const file = process.env.NEWS_EVENTS_FILE || path.join(__dirname, 'events.json');
  const days = JSON.parse(fs.readFileSync(file, 'utf8'));
  if (!Array.isArray(days)) throw new Error('News events file must contain an array');
  return days;
}

class NewsService {
  static getEvents(symbol, cutoff) {
    if (typeof symbol !== 'string' || !/^[A-Z0-9.-]{1,20}$/.test(symbol)) {
      throw new Error('A valid uppercase stock symbol is required');
    }
    if (typeof cutoff !== 'string' || !/^\d{4}-\d{2}-\d{2}T/.test(cutoff)) {
      throw new Error('An ISO cutoff is required');
    }
    const day = readEvents().find((item) => item.cutoff === cutoff);
    if (!day) throw new Error(`No news analysis for cutoff ${cutoff}`);
    return JSON.stringify({ cutoff, symbol, status: day.status, models: day.models || [],
      events: (day.events || []).filter((item) => item.symbol === symbol) });
  }
}

module.exports = { NewsService };
