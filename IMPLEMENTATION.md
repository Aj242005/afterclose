# Stock forecast app: implementation plan

## Goal

Show a watchlist of about 20 stocks with precomputed next-trading-day forecasts, a range, an actionable but uncertainty-aware signal, and the evidence behind any news adjustment. This is a forecasting experiment, not an order execution system.

The hackathon requires a meaningful Graftcode integration, a public repository with setup instructions, and a working demo. The application will call backend methods through a Graft rather than handwritten REST endpoints. External market and news data sources are separate inputs.

## Forecast contract

At a fixed cutoff after the exchange closes, produce one immutable record per symbol and target trading day:

- exchange, symbol, as-of time, target date, and data cutoff;
- latest observed close, predicted next close, and an interval for the next closing price;
- probability that the next close exceeds the observed close, with calibration measured before treating it as validated;
- `buy`, `hold`, or `sell`, derived from expected return, uncertainty, and costs;
- model version, price-only forecast, news adjustment, and cited evidence;
- `demo`, `experimental`, or `live` status, so a baseline cannot be mistaken for a trained forecast.

The first release uses daily data. A day-ahead interval is feasible; an intraday curve requires intraday data and a separately validated model. A forecast is never silently updated after publication: new information creates a new version with its own cutoff.

## Phases

### Phase 1 — Graftcode vertical slice (complete)

Expose `ForecastService.listForecasts()` and `ForecastService.getForecast(symbol)` through Graftcode Gateway. Back the service with stored, explicitly labelled demo forecasts. Verify it through Graftcode Vision and a generated Graft consumer. The current JavaScript Gateway mapped untyped object responses as arrays, so these two methods return JSON strings that the consumer parses. Upgrade this boundary to typed models only after the generated Graft passes the same remote smoke test.

### Phase 2 — Market data and honest baseline (local research pilot complete)

The market is **NSE India**. Choose around 20 liquid symbols and a permitted price source. Store split-adjusted daily OHLCV with exchange timezone, source, and collection time. Build a deterministic cutoff-aware dataset and predict next-day close-to-close return with persistence and simple rolling baselines. Write forecasts to the Phase 1 format. Add chronological backtesting and compare against baselines before adding complexity.

The source-independent baseline is implemented in `forecasting/baseline.py`. It validates daily OHLCV CSV, uses trailing returns, and writes experimental forecasts plus a walk-forward scorecard. The point forecast is the last close. `low` and `high` are **bounds for the next closing price**, not the next session's observed low and high. The empirical 5th–95th percentile interval and upward frequency are uncalibrated starting points; the scorecard measures actual coverage and Brier score. `action` remains `hold` because this baseline has no validated trading edge.

For a local 20-symbol research pilot, `forecasting/fetch_yahoo.py` downloads adjusted NSE history from Yahoo through yfinance. [yfinance's own documentation](https://ranaroussi.github.io/yfinance/) describes this access as personal research use and directs users to Yahoo's terms. This adapter is unsuitable as the data source for a public app displaying quotes. Replace it with a source licensed for the intended public demo before publishing market-derived records.

NSE also offers a [free, no-login official MCP service](https://www.nseindia.in/nse-mcp) with up to five years of end-of-day history. It is **not** the training feed for this project: NSE's published MCP disclaimer does not grant permission to train or fine-tune models or algorithms using that data, and describes the service as informational rather than for investment advice or commercial products. Its historical prices are unadjusted for splits and bonuses, and stock-history calls return at most three months at a time. Obtain a suitable separate data license before using NSE-origin data to train the prediction model or power public recommendations.

[Angel One SmartAPI](https://smartapi.angelone.in/docs/Historical) is a candidate for a **private account-based research feed**. It supports NSE daily candles, but requires an Angel One client account, API key, PIN/TOTP, and session handling. [Angel One's FAQ](https://smartapi.angelone.in/faq) says historical data access is free. A [SmartAPI moderator](https://smartapi.angelone.in/smartapi/forum/topic/5733/use-of-static-api/5?lang=en-GB) says personal use is permitted, requires a static IP at present, and does not permit an end user to redistribute the market feed. Before connecting it to a public watchlist or training a model for other users, obtain written confirmation or a separate market-data agreement for that exact use. Also verify split/bonus adjustment semantics and point-in-time availability; the public candle documentation does not settle them.

Required CSV columns: `symbol,date,open,high,low,close,volume`. Dates are ISO calendar dates and rows may be interleaved across symbols. Provide split-adjusted daily prices from a source whose terms permit the intended use. Place raw CSV and scorecards in ignored `data/`; do not publish vendor market data in the public repository without permission.

Example local research run after obtaining at least 81 daily bars per symbol with the default 60-day window:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r forecasting\requirements.txt
.venv\Scripts\python.exe forecasting\fetch_yahoo.py RELIANCE TCS HDFCBANK ICICIBANK INFY BHARTIARTL ITC HINDUNILVR SBIN LT AXISBANK KOTAKBANK BAJFINANCE TITAN SUNPHARMA HCLTECH NTPC POWERGRID ULTRACEMCO ASIANPAINT --start 2023-01-01 --output data\nse_prices_20.csv
python -m unittest discover -s forecasting -v
python forecasting\baseline.py --csv data\nse_prices_20.csv --exchange NSE --source yahoo-research --as-of 2026-12-04T16:00:00+05:30 --target-date 2026-12-07 --output data\nse_forecasts.json --scorecard data\nse_scorecard.json
```

Supply the actual next trading date from the [official NSE holiday calendar](https://betanseapi.nseindia.com/resources/exchange-communication-holidays). The CLI does not guess through holidays or special sessions. Its `as-of` date must equal the newest bar date for every symbol. Change the example dates to match the latest completed trading session returned by the feed. A permitted public-app source and scheduled update remain before this phase is deployable.

To serve the generated records without copying them into the public repository, build `forecast-service` and start Gateway with the ignored data directory mounted:

```powershell
docker build -t stock-forecast-graft:phase2 .\forecast-service
$forecastDataPath = (Resolve-Path -LiteralPath 'data').Path
docker run -d -p 8080:80 --name stock-forecast-graft-phase2 --mount "type=bind,source=$forecastDataPath,target=/usr/app/data,readonly" -e FORECAST_FILE=/usr/app/data/nse_forecasts.json stock-forecast-graft:phase2
```

Open `http://localhost:8080/GV`, install the **current** generated npm Graft in `forecast-consumer`, and run `npm run demo`. Gateway reads the mounted forecast file for each call, so later atomic forecast writes do not require a restart. The verified local pilot used 968 daily bars for each of 20 symbols and made 18,140 walk-forward test predictions in total. Mean absolute next-day return error was 1.018%; the mean Brier score was 0.2537, and empirical 90% closing-price interval coverage was only 86.82%. These are baseline diagnostics that show calibration needs work, not evidence of a profitable strategy. Historical prices adjusted as of today are not a full point-in-time archive.

### Phase 3 — CNN-GRU (first local experiment complete)

Train a pooled CNN-GRU with stock identity and market/sector context. Use training/validation/test periods in time order. Compare return error, directional accuracy, probability calibration, and interval coverage with Phase 2. Keep the CNN-GRU only if it improves out-of-sample results. Try per-stock models only where sufficient data and measured gains justify them. Kaggle is an asynchronous training runner: upload a notebook/script, check status, download artifacts, then run inference in the app's own pipeline.

`forecasting/train_cnn_gru.py` now trains a small pooled 1D CNN + GRU on four trailing daily price/volume features. It predicts next-session log return in percent. The input window is 30 sessions; target dates before 2026-01-01 are training, 2026-01-01 through 2026-06-30 are validation, and dates from 2026-07-01 are untouched test. Feature normalization fits on training samples only. The selected checkpoint and report are written under ignored `data/model/`.

```powershell
python -m pip install -r forecasting/requirements-train.txt
python -m unittest discover -s forecasting -v
python forecasting/train_cnn_gru.py --csv data/nse_prices_20.csv --output data/model --epochs 12
```

The first local CPU run used 14,180 training, 2,400 validation, and 2,160 test windows. Validation selected epoch 1. Test mean absolute return error was **1.1643%** for CNN-GRU versus **1.1608%** for the zero-return baseline; direction accuracy was **49.44%** versus **50.37%**. The model did not beat the baseline, so it is saved as a research artifact and is **not served** by Graftcode. It produces no calibrated probability or interval yet. The Kaggle GPU link was not needed for this small run; no access URL or credential is stored in the repository.

The stock-specific experiment in `forecasting/train_per_stock.py` trains a separate candidate for each of the 20 symbols. For each stock, validation compares CNN-GRU and LSTM using either raw inputs or raw inputs plus one-sided EMA, five-session momentum/volatility, and volume smoothing. Training-only statistics normalize each stock. Validation also selects a forecast shrinkage value of 0, 0.25, 0.5, or 1; zero means the stock falls back to the no-change forecast. The July–December test window is never used to choose architecture, features, or shrinkage.

```powershell
python forecasting/train_per_stock.py --csv data/nse_prices_20.csv --output data/per_stock_models --epochs 15
```

The local run selected 10 LSTMs and 10 CNN-GRUs, with enriched causal features for 14 stocks. Ten stocks beat the zero-return baseline on test mean absolute return error, eight were worse, and two fell back to zero. Mean error across stocks was **1.1589%** versus **1.1608%** for the baseline, a tiny 0.0019 percentage-point difference. A bootstrap across the 20 stock-level differences gave a 95% interval of about **−0.0010 to +0.0049 percentage points**, so this result is not a reliable overall improvement. The 18 active directional models averaged **52.83%** test direction accuracy versus **51.44%** for a sign chosen from those same stocks' training history. The best validation-selected CNN-GRU for each stock was also saved separately: only five of those 20 beat the baseline on test error, and their mean error was **1.1623%**. The models remain research artifacts and are not served by Graftcode. The report and safely reloadable individual checkpoints are under ignored `data/per_stock_models/`.

The selected model outputs are now served through a separate, explicitly experimental Gateway on port 8082 for the Phase 6 dashboard. The baseline Gateway remains on port 8080. The model comparison and selection-bias limitations above still apply.

### Phase 4 — Verified news events

Collect point-in-time articles, remove duplicates, map mentions to valid symbols, and store publication/collection times. An LLM extracts structured events with category, direction, strength, affected symbols, source IDs, and supporting text. Validate each field and cited span. No source or uncertain entity mapping means no adjustment. Article count is deduplicated by underlying event and source.

The first research slice is in `news/`: Google News RSS collects dated headline metadata for the 10-stock demo watchlist. `news/analyze.py` selects at most three headlines per symbol between consecutive NSE trading-session cutoffs, sends chunks of ten to [Particle-1's free OpenRouter endpoint](https://openrouter.ai/particle-ai/particle-1:free), and records the actual model IDs. Set `OPENROUTER_MODEL` to another `:free` model when an upstream provider is unavailable. Independent trading days run concurrently with two workers and a shared rate limiter. The worker rejects untrusted symbols, invalid event fields, and evidence absent from the headline. It never asks the LLM for a buy probability or trades on the LLM's confidence. Free variants are subject to [OpenRouter's current request limits](https://openrouter.ai/collections/free-models), and availability can change.

`news-service/` is a separate Graftcode Gateway microservice that reads only validated event records. It exposes `NewsService.getEvents(symbol, cutoff)` and returns the analysis status with the events. The forecast Gateway remains a separate process. Data collection, extraction, and serving are separate processes; the forecast and news services are not yet joined by an adjustment worker.

The 2026-11-27 through 2026-12-04 research headlines were collected on December 5. Therefore any event extracted from them has `retrospective` status and cannot be used to claim a point-in-time forecasting result or tune a KL budget. For a valid backtest, collect and archive the feed before each cutoff, then join it with price predictions made at that cutoff.

Keep the OpenRouter key in the environment or ignored root `.env`; never put it in a command argument or commit it. Add `OPENROUTER_API_KEY=your-key` to `.env` locally after replacing the placeholder. Then run:

```powershell
python news/analyze.py --start 2026-11-27 --end 2026-12-04 --dry-run
python news/analyze.py --start 2026-11-27 --end 2026-12-04
python news/analyze.py --start 2026-11-27 --end 2026-12-04 --resume
python -m unittest discover -s news -v
cd news-service
npm test
docker build -t stock-news-graft:phase4 .
cd ..
$newsDataPath = (Resolve-Path -LiteralPath 'data/news').Path
docker run -d -p 8081:80 --name stock-news-graft --mount "type=bind,source=$newsDataPath,target=/usr/app/data,readonly" -e NEWS_EVENTS_FILE=/usr/app/data/events.json stock-news-graft:phase4
```

The Docker service requires `data/news/events.json` from an analysis run. Failed days have `unavailable` status and no events. No local Ollama inference is used.

The local December 5 run produced 49 validated event rows across six research trading days. The default `particle-ai/particle-1:free` endpoint had one upstream 429; rerunning that missing day with `OPENROUTER_MODEL=nvidia/nemotron-3.5-super-vl:free` completed it. Both model IDs are recorded in each day's result. All six days are marked `retrospective`. The news Gateway was built and returned `OK` on port 8081 with the ignored event file mounted. This validates the pipeline, not the model's financial interpretation of each headline.

RSS collection uses three concurrent feed requests. OpenRouter extraction uses two concurrent workers and a shared rate limiter.

### Phase 5 — Controlled news adjustment

Measure whether event features improve forecasts in walk-forward tests. Initially cap the return adjustment relative to predicted volatility. If the price model produces a calibrated distribution, optionally constrain the final distribution's KL divergence from the original price forecast. Anchor the constraint to the original forecast, not each intermediate update. Backtest the adjustment budget; exceptional verified events can widen uncertainty or trigger abstention rather than be disguised as small changes.

For an equal-variance Gaussian return forecast, `KL(N(μ₁,σ²) || N(μ₀,σ²)) = (μ₁−μ₀)²/(2σ²)`. Thus a chosen budget `ε` limits the news shift to `|μ₁−μ₀| ≤ σ√(2ε)`. This only has a useful meaning after `σ` and the base distribution are calibrated on earlier data. Select `ε` on a separate chronological validation window, comparing no adjustment, capped adjustment, interval coverage, and net action outcomes. The retrospective December news collection cannot establish any numeric `ε` or improvement. Never repeatedly re-anchor KL to the previous intermediate prediction; that would permit accumulated drift.

`forecasting/predict_per_stock.py` now reloads the ten saved stock-specific checkpoints and produces price-only forecasts using the same feature and normalization path as training. `fusion/build.py` joins them to the last five analyzed trading sessions. It computes a bounded *candidate* shift and a Gaussian KL proxy using recent realized volatility. The default `ε=0`; even a nonzero illustrative epsilon leaves `predictedClose` unchanged while events are retrospective or the return distribution remains uncalibrated. `previewClose` is hypothetical and is never the served price. No buy/sell decision is derived from LLM confidence.

```powershell
python forecasting/predict_per_stock.py --as-of 2026-12-04 --target-date 2026-12-07
python fusion/build.py --as-of 2026-12-04 --epsilon 0.01 --gain 0.25
python -m unittest discover -s forecasting -v
python -m unittest discover -s fusion -v
```

The ten symbols were chosen after inspecting the July–December test scores, so their subset performance is selection-biased. The saved models were selected on earlier validation, but these ten are a demonstration cohort, not an unbiased performance claim. The volatility estimate and news gain are not calibrated; `klProxy` is a mechanical bound illustration, not a validated divergence estimate.

The December 4 run wrote ten December 7 price-only forecasts and ten joined preview records. At illustrative `ε=0.01` and `gain=0.25`, the largest `klProxy` was 0.01 and **zero news adjustments were applied** because every news batch was collected after its forecast cutoff. The forecast Gateway still serves its baseline file; do not mount `fusion_preview.json` as a live forecast without point-in-time news and calibration.

### Phase 6 — Forecast desk (local prototype complete)

`forecasting/predict_per_stock.py` now runs the stock-specific model and bounded news adjustment in one issuance command. A news event may be used only if its publication and collection timestamps precede `--issued-at`. The `--apply-news` flag opts into an **experimental**, uncalibrated shift, limited by the original model forecast and the volatility-based KL proxy. The result keeps `priceOnlyClose`, `predictedClose`, `newsAdjustmentPct`, source evidence, cutoff, issue time, and target date together. It makes no buy/sell claim. The December 5 run produced ten experimental adjusted forecasts for December 7; eight use validation-selected LSTMs and two use CNN-GRUs. Ten adjustments were nonzero, and the maximum KL proxy was 0.01. This is a forward-looking issued demo; its outcome and trading value have not been observed or validated.

```powershell
$issuedAt = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
python forecasting/predict_per_stock.py --as-of 2026-12-04 --target-date 2026-12-07 --events data/news/events.json --issued-at $issuedAt --epsilon 0.01 --gain 0.25 --apply-news --output data/issued_forecasts.json
python forecasting/predict_per_stock.py --as-of 2026-12-04 --target-date 2026-12-07 --events data/news/events.json --issued-at $issuedAt --epsilon 0.01 --gain 0.25 --apply-news --cnn-gru-only --output data/cnn_gru_issued_forecasts.json
python frontend/build_data.py

$dataPath = (Resolve-Path -LiteralPath 'data').Path
docker run -d -p 8082:80 --name stock-forecast-graft-issued --mount "type=bind,source=$dataPath,target=/usr/app/data,readonly" -e FORECAST_FILE=/usr/app/data/issued_forecasts.json stock-forecast-graft:phase2

cd frontend
npm install
npm test
npm start
```

Open `http://localhost:3000`. The dashboard server reads OHLC history and headline metadata from ignored `data/ui_payload.json` and obtains the forecast records through the generated Graft client installed in `forecast-consumer`, with `GRAFT_HOST=ws://localhost:8082/ws` by default. It rejects a symbol or date mismatch between the two inputs. The React frontend renders observed daily candlesticks with TradingView Lightweight Charts; a Close toggle switches the observed series to a line. The model and news-adjusted forecast are **closing-price points** connected from the last observed close to exactly one next trading session. The 1M, 3M, and All controls change the logical trading-session range, so the forecast segment occupies one session at each scale. Full RSS headlines, publisher names, dates, and source links appear beside the chart on desktop and in a visible teaser plus source list on mobile. The interface is documented in `PRODUCT.md` and `DESIGN.md`.

`--cnn-gru-only` exercises the same semantic adjustment on all ten saved CNN-GRU candidates. The default issued file uses each stock's validation-selected CNN-GRU or LSTM. The dashboard labels the architecture used. The CNN-GRU-only output is a separate research comparison and does not overwrite the default issued file.

The dashboard requires the generated Graft package already installed under `forecast-consumer/node_modules`; if that directory is missing, open the issued Gateway's `/GV` page, use its current generated npm install command in `forecast-consumer`, and restart the dashboard. Graft's free registry address can change after a Gateway restart. The chart is a daily OHLC history plus **one** next-session closing-price forecast point, not an intraday prediction path or a predicted OHLC candle. No calibrated upward probability, interval, or buy/sell signal is shown until those quantities pass a chronological evaluation gate.

### Phase 7 — Research operations and stock detail (implemented locally)

Before this phase, the prototype was saved as `backups/prototype-before-final-phase-2026-12-05.zip` with data and checkpoints but no `.env` or credentials. The archive is local and ignored by Git.

`pipeline/run_daily.py` now composes the existing price, RSS, OpenRouter, stock-model, and UI steps. `pipeline/auto_daily.py` selects regular NSE sessions using `pandas-market-calendars` and is intended for a local 17:00 IST task. Every issue is archived under `data/forecast_archive/` and is never overwritten. `pipeline/evaluate.py` scores only target sessions with an observed close, comparing persistence, price-only, and adjusted forecasts. The December 7 issue is still pending as of December 5; no semantic accuracy improvement or buy/sell edge has been established. Automated calendar dates should be checked against official special-session notices.

`pipeline/register_task.ps1` registered the local `AftercloseResearchDaily` Windows task at 17:00 IST. The task runs on the developer's computer and uses the existing ignored `.env` and research data; it is not a hosted service or public data feed.

`forecasting/fetch_company.py` collects optional sector, industry, trailing/forward P/E, price/book, market cap, dividend yield, and description from yfinance for local personal research. Each field may be unavailable. The collection timestamp is separate from the forecast cutoff, and these facts are display-only. `frontend/analytics.py` computes causal descriptive measures from the observed OHLCV history: moving averages, RSI, 52-week extremes, average volume, recent change and volatility. Its next-close envelope re-centers the recent 60-session 5th/95th return quantiles on the prediction; it is **illustrative and uncalibrated**, not a probability interval or next-day candle high/low.

The React desk displays this data and offers a Buy/Sell rail filter. The label is mechanically the sign of `predictedClose - lastClose`; it is **not** the forecast record's `action`, which remains `hold`, and it is not a trade recommendation. All historical sessions can be viewed; SMA 20/50 overlays can be toggled. The model's retrospective test error is displayed with the explicit caveat that the ten demo stocks were selected after test inspection.

The local research application is operational, but public release and validated prediction claims remain gated by suitable market-data rights, future point-in-time forecast outcomes, calibration of the base distribution and semantic gain, and demonstrated performance after costs. A five-LLM buy-probability vote is not used: uncalibrated model votes would not establish a reliable probability. User authentication and broker order execution remain outside this project's scope.

### Phase 8 — Grounded explanation and prospective evidence gate (implemented locally)

`news/explain.py` makes one batched free OpenRouter call for the ten issued stocks. It supplies only factor IDs and verified sentences derived from the issued price model, its cited headlines, and observed technical measures. The model returns **IDs only**; unknown symbols, invented IDs, absent news citations, or missing technical factors are rejected. The final prose is assembled locally from the verified factor table, and the actual model ID is recorded. If the hosted model is unavailable, a visibly labeled rule summary is produced. Explanation generation occurs after issuance and never changes `predictedClose`.

The React main window now shows the forecast direction, price-only estimate, bounded news shift, selected headline and technical context, plus a link to the source. Mobile shows two factors immediately and offers a button for the rest. The chart adds an EMA 20 overlay and an RSI 14 pane with 30/70 guides. RSI is measured on observed closes only and uses its own non-currency axis.

`pipeline/evaluate.py` now groups paired news-versus-price errors by target session. Until 30 distinct sessions are scored, `semanticEvidence` stays `insufficient_data`. At that point it reports a deterministic day-block bootstrap interval for the mean percentage-point error difference. `lower_error_observed` is a research diagnostic, not calibration, a profit claim, or a public recommendation. The current local archive has zero scored sessions, so no conclusion is possible yet.

### Phase 9 — Recoverable publication and visible outcomes (implemented locally)

`pipeline/run_daily.py` archives each issue before publication and can finish a failed publication with `--resume`. It reuses the archived forecast, regenerates the dashboard and any missing explanation, and atomically replaces only the latest published pointer. The archive is created through an exclusive hard link from a completed temporary file, so a crash cannot leave a partly written issue. A refreshed daily run also scores earlier issues before starting news extraction; a later failure will not hide an available outcome. The Windows task retries hourly from 17:00 through 22:00 IST and skips work once the issue and dashboard match.

The scorecard verifies `issuedAt` is after the as-of close and before the target session's 09:15 IST open. Missing, naive, or retrospective timestamps are counted as `excludedNonProspective` and cannot contribute to the research evidence gate. Each stock's target close and paired errors appear in the dashboard once the refreshed price feed contains that session. When a new forecast replaces the scored one, its most recent scored session remains visible. The December 7 target is still pending on December 5; these changes add measurement and recovery, not evidence of improved accuracy.

## Evaluation and safety gates

- Never use data published after a prediction cutoff in that prediction or its backtest.
- Preserve forecasts and model versions so results cannot be rewritten after outcomes arrive.
- Track price error, direction accuracy, Brier score/calibration, interval coverage, and action results including costs and abstentions.
- LLM-generated probabilities and hard votes do not become the forecast. LLMs extract evidence; the calibrated model and decision rules produce probabilities and actions.
- A failed data feed, stale quote, invalid event citation, or missing model artifact yields an unavailable forecast, not a confident fallback.

## Immediate setup

The `forecast-service` directory contains Phase 1. From that directory:

```powershell
npm test
docker build -t stock-forecast-graft:phase1 .
docker run -d -p 8080:80 --name stock-forecast-graft-phase1 stock-forecast-graft:phase1
Invoke-WebRequest http://localhost:8080/status -UseBasicParsing
```

Open `http://localhost:8080/GV` and copy the current npm install command for the Graft. In `forecast-consumer`, run that command and then `npm run demo`. The registry address can change on a free Gateway restart, so the generated lockfile is ignored until the project has a stable key. The consumer expects `ws://localhost:8080/ws`; override it with `GRAFT_HOST` if needed.

The verified local run used Gateway 1.5.2. `npm test` passed, `/status` returned `OK`, and the generated Node Graft returned the two demo forecasts. The demo rows are fictional and make no accuracy claim.

Do not commit Graftcode project keys, market/news credentials, Kaggle credentials, or generated secret-bearing files. A project key is optional for local Gateway testing; register one for the hackathon submission.
