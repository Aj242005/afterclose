# Stock forecast prototype

This project is being built for the **Build Without APIs** hackathon. It provides a local research dashboard with next-trading-day stock forecasts and cited news evidence. The forecast and news records are experimental; no calibrated trading edge has been established.

See [IMPLEMENTATION.md](IMPLEMENTATION.md) for the forecast contract, architecture, evaluation gates, and phase-by-phase plan.

Phase 2 now includes a standard-library CSV baseline and walk-forward scorecard in `forecasting/`. A local 20-stock NSE research pilot fetches history through yfinance. See the implementation plan for its run command and limits. No public-app market data source has been connected yet.

Phase 3 has pooled and per-stock CNN-GRU/LSTM experiments. The per-stock validation-selected models had only a tiny, uncertain average gain on held-out data. The baseline remains available on port 8080; the research dashboard uses an explicitly experimental issued forecast on port 8082.

Phase 4 has a separate OpenRouter headline extraction worker and Graftcode news service. The worker uses a free hosted model and validates cited event fields before the service exposes them. See `IMPLEMENTATION.md` for key setup and the retrospective-data limitation. Ollama is not used.

Phase 5 has research inference for ten saved stock-specific models and a news fusion preview. The historical news was collected after its cutoff, so the preview applies no adjustment to the price forecast. The KL value is a volatility-based proxy until the forecast distribution and news gain are calibrated.

Phase 6 adds an integrated experimental forecast issued after the news was collected and an interactive React forecast desk. Open **http://localhost:3000** while the local frontend server is running. It shows observed daily OHLC candlesticks, the stock model's next close, the bounded semantic adjustment, and full cited news headlines for each of ten stocks. The dashboard server obtains forecasts through the generated Graft client on port 8082. See `IMPLEMENTATION.md` for the full local run sequence and limitations.

The latest research dashboard also includes a **Buy/Sell forecast-direction filter**, 1M/3M/1Y/All chart ranges, SMA 20/50 overlays, RSI, moving averages, volume and volatility measures, an illustrative next-close range, and dated company facts including P/E when available. Buy/Sell means only that the experimental predicted close is above/below the observed close; it is not a calibrated recommendation. The company facts are retrieved separately with yfinance for **local personal research** and are not used by the price model or semantic adjustment.

The main stock view now explains **why the forecast leans Buy or Sell**. A free hosted OpenRouter model chooses salient factors from the already issued price forecast, validated headline IDs, and observed technical measures. The displayed sentences are assembled from those supplied facts rather than generated free-form; an invalid or unavailable model response falls back to a labeled rule summary. The chart can show EMA 20 and a separate RSI 14 pane in addition to SMA 20/50. To regenerate explanations for the current local issue:

```powershell
.venv\Scripts\python.exe news\explain.py
.venv\Scripts\python.exe frontend\build_data.py
```

The prospective scorecard compares price-only and news-adjusted error by target trading session. It excludes issues made after the target opened or without a verifiable issue timestamp. Once an observed target close arrives, the stock view shows it beside both forecast errors; later issues retain the most recent scored session for that stock. It requires at least 30 scored sessions before displaying a day-block bootstrap interval or a research evidence status. The current issue still has no observed target close, so the dashboard says **news impact pending**.

## Daily local research run

Install both price collection and model inference dependencies in the same Python environment:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r forecasting\requirements.txt -r forecasting\requirements-train.txt
cd frontend
npm install
cd ..
```

After the market closes, `pipeline/auto_daily.py` uses the NSE calendar to select the next regular session. Run it at or after **17:00 IST**, or use `pipeline/run_daily.py --as-of YYYY-MM-DD --target-date YYYY-MM-DD --refresh` when you have verified a special session manually. The runner refreshes local research data, scores previous outcomes as soon as fresh prices arrive, classifies news through OpenRouter, issues one immutable forecast per stock, and rebuilds the dashboard payload. If publication fails after archiving, the next run resumes that archive without changing its prediction; manually use `pipeline/run_daily.py --as-of YYYY-MM-DD --target-date YYYY-MM-DD --resume`. The free research feeds and calendar package can change or miss a special session, so check the [official NSE calendar](https://www.nseindia.in/resources/exchange-communication-holidays) before relying on an automated date.

```powershell
.venv\Scripts\python.exe pipeline\auto_daily.py --dry-run
.venv\Scripts\python.exe pipeline\auto_daily.py
.venv\Scripts\python.exe pipeline\evaluate.py
```

On Windows, `powershell -File pipeline\register_task.ps1` registers `AftercloseResearchDaily` hourly from 17:00 through 22:00 IST, allowing the same-day run to recover from transient feed or model failures. The task is registered on this development machine. Remove it with `Unregister-ScheduledTask -TaskName AftercloseResearchDaily -Confirm:$false` if you no longer want automatic local research runs. The runner skips non-session days and skips an already published issue.

The current December 7 issue is archived locally in `data/forecast_archive/`. On December 5 its outcome scorecard has **zero scored and ten pending**. `data/`, credentials, and the pre-final-phase backup are ignored by Git. A public deployment needs a market/company-data agreement permitting the intended display and model use; the Yahoo research feed does not provide that.

## Run Phase 1

Requires Node.js and Docker. In `forecast-service`:

```powershell
npm test
docker build -t stock-forecast-graft:phase1 .
docker run -d -p 8080:80 --name stock-forecast-graft-phase1 stock-forecast-graft:phase1
```

Open `http://localhost:8080/GV`. Copy the npm install command generated for this Gateway. In `forecast-consumer`, run that command, then:

```powershell
npm run demo
```

The consumer calls `ForecastService.listForecasts()` and then `ForecastService.getForecast(symbol)` through the generated Graft. The local Gateway runs at `ws://localhost:8080/ws`. See `IMPLEMENTATION.md` for the research pilot's mounted data command and the current JSON string return contract.

Never commit project keys, Kaggle credentials, or market/news feed secrets.
