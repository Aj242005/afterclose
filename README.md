# Afterclose

**A closer look at tomorrow's close.**

Afterclose is a research dashboard for ten NSE stocks. It forecasts one thing — the next trading session's closing price — then shows its work: the price model's estimate, the bounded news adjustment, and the cited headline behind every change.

Built for people who want to see the reasoning, not a black box.

> **Experimental research prototype.** Forecasts are uncalibrated, outcomes are still pending, and no trading edge has been established. This is not investment advice.

`status: experimental` · `stack: React · Node · Python` · `runtime: Docker`

---

## Contents

- [What you'll see](#what-youll-see)
- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [Project layout](#project-layout)
- [The daily research run](#the-daily-research-run)
- [Forecast contract](#forecast-contract)
- [Honesty & limits](#honesty--limits)
- [Tests](#tests)
- [Tech stack](#tech-stack)
- [Data & licensing](#data--licensing)
- [Deployment](#deployment)

---

## What you'll see

A calm forecast desk, not a trading terminal.

- **A one-session forecast step.** Observed OHLC candles stop at the last completed session; the price model and the news-adjusted model each extend a single closing-price point into the next session. No fabricated candles, no intraday curve.
- **Two estimates, side by side.** The price-only close and the news-adjusted close are drawn as separate lines, so you can see exactly what the headlines changed.
- **The evidence behind the move.** Every adjustment links to the RSS headline, publisher, and date that caused it. No citation, no adjustment.
- **Why it leans buy or sell.** A grounded explanation names the selected technical and news factors. It is assembled from verified facts, not free-form prose.
- **Context on demand.** Candles or a close line, 1M / 3M / 1Y / All ranges, SMA 20/50 and EMA 20 overlays, RSI 14, volume, volatility, and dated company facts.
- **An honest status.** Buy/Sell is only the sign of the predicted move, labelled as such. The record stays `experimental`.

> Observed candles stop at the last completed close. One session later sit two points: the price model's close and the news-adjusted close.

## Quick start

### Fastest: Docker

```bash
docker build -t afterclose .
docker run --rm -p 3000:80 afterclose
```

Open **http://localhost:3000**. The image builds the dashboard, installs the generated Graft client, and runs the forecast service in-process — no sidecar gateway.

### Local development

```powershell
# Python research environment
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r forecasting\requirements.txt -r forecasting\requirements-train.txt

# Dashboard
cd frontend
npm install
npm start
```

The dashboard resolves forecasts through the generated Graft client in `forecast-consumer/node_modules`. If that package is missing, open the gateway's `/GV` page, run its current npm install command, then restart. The full local sequence — including the Graft gateway on port 8082 and regenerating data — is in [IMPLEMENTATION.md](IMPLEMENTATION.md) (Phase 6).

## How it works

```mermaid
flowchart LR
  P["Yahoo research prices"] --> M["Per-stock LSTM / CNN-GRU"]
  N["Google News RSS"] --> L["OpenRouter event extraction"]
  M --> F["Price-only next close"]
  L --> V["Validated events"]
  V --> A["Bounded news adjustment"]
  F --> A
  A --> I["Immutable issued forecast"]
  I --> D["Dashboard payload"]
  D --> U["React forecast desk"]
  I --> S["Outcome scorecard"]
```

A forecast is issued once per symbol and target session, archived, and scored only after the real close arrives. News is used only when its publication and collection timestamps precede the issue time; otherwise the adjustment is zero.

## Project layout

| Path | What lives there |
| --- | --- |
| `frontend/` | React desk, charting, dashboard server, data builder |
| `forecasting/` | Price fetch, baselines, model training, per-stock inference |
| `news/` | RSS collection, OpenRouter extraction, grounded explanations |
| `fusion/` | Bounded news-adjustment preview |
| `pipeline/` | Daily orchestration, NSE calendar, scoring, Windows task |
| `forecast-service/` | Graftcode forecast gateway |
| `news-service/` | Graftcode news gateway |
| `forecast-consumer/` | Generated Graft client used by the dashboard |
| `data/` | Local research data (mostly ignored; two files committed) |

## The daily research run

After the market closes, the runner refreshes prices, scores earlier outcomes, classifies news, issues one immutable forecast per stock, and rebuilds the dashboard.

```powershell
.venv\Scripts\python.exe pipeline\auto_daily.py --dry-run
.venv\Scripts\python.exe pipeline\auto_daily.py
.venv\Scripts\python.exe pipeline\evaluate.py
```

Run at or after **17:00 IST**. The runner uses the NSE calendar to pick the next regular session; verify special sessions against the [official NSE holiday calendar](https://www.nseindia.in/resources/exchange-communication-holidays). News classification needs `OPENROUTER_API_KEY` in `.env` — copy `.env.example` to start. On Windows, `pipeline/register_task.ps1` registers an hourly 17:00–22:00 IST task that retries transient failures and skips already-published issues.

To finish a failed publication without changing its prediction:

```powershell
.venv\Scripts\python.exe pipeline\run_daily.py --as-of YYYY-MM-DD --target-date YYYY-MM-DD --resume
```

## Forecast contract

Each issued record carries:

| Field | Meaning |
| --- | --- |
| `symbol`, `asOfDate`, `targetDate` | Stock, last completed session, next session |
| `lastClose`, `predictedClose` | Observed close and the model's next close |
| `priceOnlyClose`, `newsAdjustmentPct` | The two estimates, kept separate |
| `architecture`, `status` | Selected model and the `experimental` label |
| `cutoff`, `issuedAt` | Data cutoff and immutable issue time |
| `evidence` | Cited headlines behind any adjustment |

A forecast is never silently updated. New information creates a new version with its own cutoff.

## Honesty & limits

- **No calibrated edge.** The per-stock models showed only a tiny, uncertain improvement over a zero-return baseline. The news gain and KL proxy are uncalibrated.
- **No buy/sell signal.** The Buy/Sell label is the sign of `predictedClose − lastClose`; the record's `action` remains `hold`.
- **Pending outcomes.** The December 7 issue has no observed close yet, so the dashboard says *news impact pending*.
- **Retrospective news.** The first headline batch was collected after its cutoff, so it cannot support a point-in-time backtest.
- **Selection bias.** The ten demo stocks were chosen after inspecting test scores.

## Tests

```powershell
# JavaScript
cd frontend; npm test
cd ..\forecast-service; npm test
cd ..\news-service; npm test

# Python
.venv\Scripts\python.exe -m unittest discover -s forecasting -v
.venv\Scripts\python.exe -m unittest discover -s fusion -v
.venv\Scripts\python.exe -m unittest discover -s news -v
```

## Tech stack

| Layer | Tools |
| --- | --- |
| Dashboard | React 19, TradingView Lightweight Charts, esbuild |
| Serving | Node.js, plain HTTP |
| Models | PyTorch (LSTM / CNN-GRU) |
| News | Google News RSS, OpenRouter free models |
| Services | Graftcode gateways |
| Deployment | Vercel services + container runtime |

## Data & licensing

Local research prices come from Yahoo through `yfinance`, which its documentation describes as personal research use. They are **not** a licensed public market feed. Before publishing market-derived records, replace them with a source that permits the intended display and model use.

NSE's official MCP service and Angel One SmartAPI are documented alternatives, with their own limits (no training permission; account-based and non-redistributable respectively). See [IMPLEMENTATION.md](IMPLEMENTATION.md) for the full comparison.

Never commit credentials, Kaggle keys, or feed secrets. Keep them in `.env` (ignored).

## Deployment

The repository ships a `vercel.json` with three services (`frontend`, `forecast-service`, `news-service`) and a root `Dockerfile`.

```bash
npx vercel --prod
```

The forecast service runs in-process inside the frontend container, so no WebSocket sidecar is required.

---

<details>
<summary>Run the Graftcode gateway locally (Phase 1 vertical slice)</summary>

Requires Node.js and Docker. In `forecast-service`:

```powershell
npm test
docker build -t stock-forecast-graft:phase1 .
docker run -d -p 8080:80 --name stock-forecast-graft-phase1 stock-forecast-graft:phase1
```

Open **http://localhost:8080/GV**, copy the generated npm install command for this Gateway, run it in `forecast-consumer`, then:

```powershell
npm run demo
```

The consumer calls `ForecastService.listForecasts()` and `ForecastService.getForecast(symbol)` through the generated Graft. The local Gateway runs at `ws://localhost:8080/ws`.

</details>

---

Build history, evaluation gates, and the phase-by-phase plan live in [IMPLEMENTATION.md](IMPLEMENTATION.md). Product scope and constraints live in [PRODUCT.md](PRODUCT.md); the visual system lives in [DESIGN.md](DESIGN.md).
