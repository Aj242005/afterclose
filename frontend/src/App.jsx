import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import MarketChart from './MarketChart.jsx';

const money = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 });
const signed = (value, digits = 2) => `${value > 0 ? '+' : ''}${value.toFixed(digits)}`;
const valueOrDash = (value, format = (number) => number.toLocaleString('en-IN')) =>
  typeof value === 'number' && Number.isFinite(value) ? format(value) : 'Unavailable';
const compact = new Intl.NumberFormat('en-IN', { notation: 'compact', maximumFractionDigits: 2 });
const marketCap = (value) => `₹${(value / 1e12).toFixed(2)} lakh cr`;
const prettyDate = (value) => new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' }).format(new Date(value.length === 10 ? `${value}T12:00:00Z` : value));

function ArrowIcon() {
  return <svg viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M3 15.5 9 9.5l3.3 3.3L17 4.5M12.5 4.5H17V9" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>;
}

function ExternalIcon() {
  return <svg viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M7 4h9v9M16 4 8.5 11.5M14 12.5V16H4V6h3.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>;
}

function Evidence({ stock }) {
  const events = stock.evidence || [];
  return <aside className="evidence-panel" id="evidence" aria-labelledby="evidence-heading">
    <div className="section-heading"><div><h2 id="evidence-heading">News behind the move</h2><p>Source headlines used for the semantic adjustment</p></div><span className="count-badge">{events.length} sources</span></div>
    <div className="evidence-scroll">
      {events.length ? events.map((event, index) => {
        const direction = event.direction > 0 ? 'Positive' : event.direction < 0 ? 'Negative' : 'Neutral';
        return <article className="news-item" key={`${event.id}-${index}`}>
          <div className="news-meta"><span className={`sentiment ${direction.toLowerCase()}`}>{direction}</span><span>{event.source || 'Source unavailable'}</span></div>
          <h3>{event.title || event.evidence}</h3>
          <div className="news-bottom"><time dateTime={event.publishedAt || undefined}>{event.publishedAt ? prettyDate(event.publishedAt) : 'Date unavailable'}</time>
            {event.url?.startsWith('https://') && <a href={event.url} target="_blank" rel="noopener noreferrer" aria-label={`Open source: ${event.title || event.evidence}`}>Read source <ExternalIcon /></a>}</div>
        </article>;
      }) : <p className="no-news">No verified news was linked to this forecast.</p>}
    </div>
    <p className="evidence-foot">Headlines were classified by a hosted model. Their direction is a research input, not a buy or sell signal.</p>
  </aside>;
}

function Reasoning({ stock, evaluation }) {
  const [expanded, setExpanded] = useState(false);
  const explanation = stock.reasoning;
  const direction = stock.statistics?.direction || 'hold';
  const drivers = explanation?.drivers || [];
  const move = ((stock.predictedClose / stock.lastClose) - 1) * 100;
  const newsMove = stock.predictedClose - stock.priceOnlyClose;
  return <section className={`reasoning-panel ${expanded ? 'expanded' : ''}`} aria-labelledby="reasoning-heading">
    <div className="reasoning-intro"><div className="reasoning-title"><h2 id="reasoning-heading">Why it leans {direction}</h2><span>{explanation?.status === 'model_selected' ? 'AI-selected factors' : 'Rule summary'}</span></div>
      <p>The price model points to {money.format(stock.priceOnlyClose)}. {newsMove ? `Cited news shifts it ${signed(newsMove)} INR to ` : 'With no news shift, the estimate remains '}<strong>{money.format(stock.predictedClose)}</strong>, {Math.abs(move).toFixed(2)}% {move >= 0 ? 'above' : 'below'} the last close.</p>
      <small>{explanation?.status === 'model_selected' ? `Selected by ${explanation.model}` : 'Hosted explanation unavailable; verified factors shown in a fixed order.'}</small>
      <small className="outcome-status">Outcomes: {evaluation?.scored || 0} scored across {evaluation?.scoredSessions || 0} sessions · {evaluation?.semanticEvidence === 'lower_error_observed' ? 'lower error observed' : evaluation?.semanticEvidence === 'no_reliable_improvement' ? 'no reliable news gain' : 'news impact pending'}</small></div>
    <div className="reasoning-drivers">{drivers.length ? drivers.map((driver) => <div className="reasoning-driver" key={driver.id}><span>{driver.kind === 'model' ? 'Price model' : driver.kind === 'news' ? 'News evidence' : 'Technical context'}</span><p>{driver.text}</p>{driver.evidenceId && <a href="#evidence">See headline <ArrowIcon /></a>}</div>) : <p className="reasoning-empty">No explanation has been generated for this issue. Run the grounded explanation step to add cited factors.</p>}</div>
    {drivers.length > 2 && <button type="button" className="reasoning-expand" aria-expanded={expanded} onClick={() => setExpanded((value) => !value)}>{expanded ? 'Show fewer factors' : `Show ${drivers.length - 2} more factors`}</button>}
    <p className="reasoning-caveat">The hosted model selects supplied factors only. The displayed facts come from the forecast, observed prices, and cited headlines; this is research context, not a calibrated trade signal.</p>
  </section>;
}

function App() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [symbol, setSymbol] = useState(location.hash.slice(1).toUpperCase());
  const [query, setQuery] = useState('');
  const [directionFilter, setDirectionFilter] = useState('all');
  const [range, setRange] = useState(() => {
    const search = new URLSearchParams(location.search);
    const requested = search.has('range') ? Number(search.get('range')) : 66;
    return [0, 22, 66, 252].includes(requested) ? requested : 66;
  });
  const [mode, setMode] = useState('candles');
  const [overlays, setOverlays] = useState({ sma20: false, sma50: false, ema20: false,
    rsi14: new URLSearchParams(location.search).get('rsi') === '1' });

  useEffect(() => {
    fetch('/api/data').then(async (response) => {
      if (!response.ok) throw new Error('Forecast data is unavailable. Rebuild the local dashboard data and check the Graft Gateway.');
      const payload = await response.json();
      if (!payload.stocks?.length) throw new Error('No stock forecasts were found. Rebuild the local dashboard data.');
      setData(payload);
      if (!payload.stocks.some((item) => item.symbol === symbol)) setSymbol(payload.stocks[0].symbol);
    }).catch((cause) => setError(cause.message));
  }, []);

  const stock = data?.stocks.find((item) => item.symbol === symbol) || data?.stocks[0];
  const visible = useMemo(() => data?.stocks.filter((item) =>
    (directionFilter === 'all' || item.statistics?.direction === directionFilter) &&
    `${item.symbol} ${item.name}`.toLowerCase().includes(query.toLowerCase())) || [], [data, query, directionFilter]);
  const choose = (item) => { setSymbol(item.symbol); history.replaceState(null, '', `#${item.symbol}`); };
  if (!data) return <div className="splash"><span className="splash-mark"><ArrowIcon /></span><p>{error || 'Preparing the forecast desk…'}</p></div>;

  const shift = stock.newsAdjustmentPct || 0;
  const delta = stock.predictedClose - stock.priceOnlyClose;
  const first = stock.evidence?.[0];
  const targetPassed = new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' }) > stock.targetDate;
  return <div className="app-shell">
    <a className="skip-link" href="#main">Skip to chart</a>
    <aside className="rail" aria-label="Stock watchlist">
      <div className="brand"><span className="brand-mark"><ArrowIcon /></span><span>afterclose</span></div>
      <p className="rail-description">A closer look at tomorrow’s close.</p>
      <div className="rail-controls"><label htmlFor="stock-search">Stocks <span>{visible.length}</span></label><input id="stock-search" type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search company or ticker" />
        <div className="direction-filters" role="group" aria-label="Filter forecast direction">{['all', 'buy', 'sell'].map((value) => <button key={value} type="button" aria-pressed={directionFilter === value} onClick={() => setDirectionFilter(value)}>{value === 'all' ? 'All' : value === 'buy' ? 'Buy ↑' : 'Sell ↓'}</button>)}</div>
      </div>
      <nav className="stock-list" aria-label="Choose a stock">
        {visible.length ? visible.map((item) => <button key={item.symbol} type="button" className={`stock-row ${item.symbol === stock.symbol ? 'active' : ''}`} aria-current={item.symbol === stock.symbol ? 'true' : undefined} onClick={() => choose(item)}>
          <span><strong>{item.symbol}</strong><small>{item.name}</small></span><span className="stock-row-right"><span className="stock-price">{money.format(item.lastClose)}</span><small className={`direction-label ${item.statistics?.direction}`}>{item.statistics?.direction || '—'}</small></span>
        </button>) : <p className="no-match">No matching stock. Try a company name or ticker.</p>}
      </nav>
      <div className="rail-footer"><span className="rail-status-dot" /> Local research · NSE India<br />Buy/Sell shows forecast direction, not advice.<br />Prices through {prettyDate(stock.asOfDate)}</div>
    </aside>

    <main className="workspace" id="main">
      <header className="topbar"><span>NSE India <span className="topbar-divider">/</span> Forecast desk</span><div><span>Issued {prettyDate(stock.issuedAt)}</span><strong>Research preview</strong></div></header>
      <section className="hero" aria-labelledby="stock-title"><div><div className="stock-identity"><span className="ticker-pill">{stock.symbol}</span><span>Daily · NSE</span></div><h1 id="stock-title">{stock.name}</h1><p>One observed history. Two possible next closes.</p></div><div className="session-card"><span>Forecast target</span><strong>{prettyDate(stock.targetDate)}</strong><small>{stock.outcome ? 'Closing price observed' : targetPassed ? 'Outcome awaiting refreshed prices' : 'One trading day ahead'}</small></div></section>

      <Reasoning key={stock.symbol} stock={stock} evaluation={data.evaluation} />

      {first && <a className="featured-news" href="#evidence"><span className="featured-dot" /><span><b>News in this forecast</b><span>{first.title || first.evidence}</span></span><span className="featured-action">View all {stock.evidence.length} sources <ArrowIcon /></span></a>}

      <div className="primary-grid"><section className="chart-panel" aria-labelledby="chart-heading">
        <div className="section-heading chart-heading"><div><h2 id="chart-heading">Price history & forecast</h2><p>Historical OHLC candles; forecast points show the next close only.</p></div><div className="chart-controls"><div className="segmented" role="group" aria-label="Chart type"><button type="button" aria-pressed={mode === 'candles'} onClick={() => setMode('candles')}>Candles</button><button type="button" aria-pressed={mode === 'close'} onClick={() => setMode('close')}>Close</button></div><div className="segmented" role="group" aria-label="History range">{[[22, '1M'], [66, '3M'], [252, '1Y'], [0, 'All']].map(([value, label]) => <button key={value} type="button" aria-pressed={range === value} onClick={() => setRange(value)}>{label}</button>)}</div></div></div>
        <div className="indicator-controls" role="group" aria-label="Technical overlays"><span>Indicators</span><button type="button" aria-pressed={overlays.sma20} onClick={() => setOverlays((current) => ({ ...current, sma20: !current.sma20 }))}>SMA 20</button><button type="button" aria-pressed={overlays.sma50} onClick={() => setOverlays((current) => ({ ...current, sma50: !current.sma50 }))}>SMA 50</button><button type="button" aria-pressed={overlays.ema20} onClick={() => setOverlays((current) => ({ ...current, ema20: !current.ema20 }))}>EMA 20</button><button type="button" aria-pressed={overlays.rsi14} onClick={() => setOverlays((current) => ({ ...current, rsi14: !current.rsi14 }))}>RSI 14</button></div>
        <div className="legend"><span><i className="legend-swatch candle-up" /> Observed OHLC</span><span><i className="legend-swatch model" /> Price model</span><span><i className="legend-swatch adjusted" /> With news</span></div>
        <MarketChart stock={stock} range={range} mode={mode} overlays={overlays} />
      </section><Evidence stock={stock} /></div>

      <section className="forecast-summary" aria-label="Forecast and observed prices"><div className="summary-item"><span>Last observed close</span><strong>{money.format(stock.lastClose)}</strong><small>{prettyDate(stock.asOfDate)}</small></div><div className="summary-item model"><span>Price model</span><strong>{money.format(stock.priceOnlyClose)}</strong><small>{stock.architecture.toUpperCase()} · price only{stock.outcome ? ` · ${stock.outcome.priceAbsoluteErrorPct.toFixed(2)}% error` : ''}</small></div><div className="summary-item adjusted"><span>With news</span><strong>{money.format(stock.predictedClose)}</strong><small>{stock.outcome ? `${stock.outcome.adjustedAbsoluteErrorPct.toFixed(2)}% error` : `${signed(shift, 3)}% log-return adjustment`}</small></div>{stock.outcome && <div className="summary-item observed"><span>Actual target close</span><strong>{money.format(stock.outcome.actualClose)}</strong><small>{prettyDate(stock.targetDate)} · observed</small></div>}</section>
      {!stock.outcome && stock.recentOutcome && <section className="recent-outcome" aria-label="Most recent scored forecast"><div><h2>Last scored session</h2><p>{stock.symbol} · {prettyDate(stock.recentOutcome.targetDate)} · observed close {money.format(stock.recentOutcome.actualClose)}</p></div><dl><div><dt>Price model error</dt><dd>{stock.recentOutcome.priceAbsoluteErrorPct.toFixed(2)}%</dd></div><div><dt>With news error</dt><dd>{stock.recentOutcome.adjustedAbsoluteErrorPct.toFixed(2)}%</dd></div></dl></section>}

      <section className="stock-details" aria-label="Company and market details"><div className="details-heading"><h2>Inside {stock.name}</h2><p>Observed market measures through {prettyDate(stock.asOfDate)}. Company facts were collected {stock.fundamentalsCollectedAt ? prettyDate(stock.fundamentalsCollectedAt) : 'separately'} for local research.</p></div>
        <div className="details-grid"><div className="details-main"><div className="direction-explainer"><span className={`direction-large ${stock.statistics?.direction}`}>{stock.statistics?.direction || 'Unavailable'}</span><span>Research direction · {signed(stock.statistics?.expectedChangePct || 0, 3)}% predicted next-close change. This label is the sign of the forecast, not a calibrated trade recommendation.</span></div>
          <dl className="fact-grid"><div className="envelope"><dt>Illustrative next-close range <span>Recent 60-session moves · not calibrated</span></dt><dd>{valueOrDash(stock.statistics?.nextCloseEnvelope?.low, money.format)} – {valueOrDash(stock.statistics?.nextCloseEnvelope?.high, money.format)}</dd></div><div><dt>20-session mean</dt><dd>{valueOrDash(stock.statistics?.mean20, money.format)}</dd></div><div><dt>50-session SMA</dt><dd>{valueOrDash(stock.statistics?.sma50, money.format)}</dd></div><div><dt>20-session EMA</dt><dd>{valueOrDash(stock.statistics?.ema20, money.format)}</dd></div><div><dt>RSI · 14</dt><dd>{valueOrDash(stock.statistics?.rsi14)}</dd></div><div><dt>1-month change</dt><dd>{valueOrDash(stock.statistics?.change1mPct, (v) => `${signed(v)}%`)}</dd></div><div><dt>20-day volatility</dt><dd>{valueOrDash(stock.statistics?.realizedVolatility20Pct, (v) => `${v.toFixed(2)}%`)}</dd></div><div><dt>52-week high / low</dt><dd>{valueOrDash(stock.statistics?.high52w, money.format)} / {valueOrDash(stock.statistics?.low52w, money.format)}</dd></div><div><dt>20-day mean volume</dt><dd>{valueOrDash(stock.statistics?.averageVolume20, compact.format)}</dd></div></dl>
        </div><div className="company-facts"><h3>Company facts</h3><dl><div><dt>Sector</dt><dd>{stock.fundamentals?.sector || 'Unavailable'}</dd></div><div><dt>Industry</dt><dd>{stock.fundamentals?.industry || 'Unavailable'}</dd></div><div><dt>Trailing P/E</dt><dd>{valueOrDash(stock.fundamentals?.trailingPE, (v) => v.toFixed(2))}</dd></div><div><dt>Forward P/E</dt><dd>{valueOrDash(stock.fundamentals?.forwardPE, (v) => v.toFixed(2))}</dd></div><div><dt>Price / book</dt><dd>{valueOrDash(stock.fundamentals?.priceToBook, (v) => v.toFixed(2))}</dd></div><div><dt>Market cap</dt><dd>{valueOrDash(stock.fundamentals?.marketCap, marketCap)}</dd></div><div><dt>Dividend yield</dt><dd>{valueOrDash(stock.fundamentals?.dividendYield, (v) => `${v.toFixed(2)}%`)}</dd></div></dl>
        {stock.fundamentals?.longBusinessSummary && <details><summary>About the business</summary><p>{stock.fundamentals.longBusinessSummary}</p></details>}</div></div>
        <p className="model-diagnostic">Historical model check: test mean absolute return error {valueOrDash(stock.modelDiagnostics?.selectedTest?.meanAbsoluteReturnErrorPct, (v) => `${v.toFixed(3)}%`)} versus {valueOrDash(stock.modelDiagnostics?.zeroReturnTest?.meanAbsoluteReturnErrorPct, (v) => `${v.toFixed(3)}%`)} for no change. The ten displayed stocks were selected after viewing test results, so this is descriptive, not an unbiased reliability score.</p>
      </section>

      <section className="explain" aria-labelledby="explain-heading"><div><h2 id="explain-heading">What changed?</h2><p>The stock model gives one next-session close. Verified news events move that point by a bounded amount, shown separately from the historical candles.</p></div><div className="explain-measures"><div><span>News moved the model</span><strong>{signed(delta)} INR</strong></div><div><span>KL proxy / example budget</span><strong>{stock.klProxy?.toFixed(4)} / {stock.epsilon?.toFixed(2)}</strong></div></div></section>
      <footer>Experimental research forecast. The semantic gain and volatility proxy are uncalibrated. Historical prices are from a local Yahoo research feed and are not live quotes. No trading edge has been established. Charts by <a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer">TradingView</a>.</footer>
    </main>
  </div>;
}

createRoot(document.getElementById('root')).render(<App />);
