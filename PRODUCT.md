# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

The user requested React charting in the next phase. The frontend now uses React with TradingView Lightweight Charts, bundled by esbuild and served by the existing small Node process.

## Users

Hackathon judges and learners exploring how stock forecasts and cited news evidence combine.

## Product Purpose

Let a viewer choose one NSE stock, inspect its observed daily OHLC candlesticks or closing-price history, compare two next-session closing-price points, and read the full source headlines behind the bounded semantic news adjustment.

## Operating Context

The prototype runs locally using ignored research data. A price model and a hosted OpenRouter news worker produce precomputed forecast records. The dashboard presents those records without executing trades.

## Capabilities and Constraints

- Ten selected NSE stocks in the current demo.
- Search and Buy/Sell direction filters; Buy/Sell is the sign of the research forecast, not an actionable recommendation.
- Optional SMA 20/50 overlays, RSI and price/volume measures, an illustrative next-close envelope, and dated local-research company facts including P/E when supplied.
- A main-window explanation assembled from issued price, cited news, and observed technical facts; a hosted model selects salient factors without writing unsupported prose.
- Optional EMA 20 overlay and RSI 14 chart pane, with 30/70 reference guides.
- Actual daily OHLC candles, a price-only next-close point, and a semantically adjusted next-close point. The forecast has no predicted OHLC candle.
- Clear issue and target dates, model architecture, cited headline evidence, and experimental status.
- The semantic gain and KL proxy are uncalibrated; no buy/sell probability or demonstrated trading edge.
- Local Yahoo research prices are not licensed as a public market feed.
- Archived forecasts are scored only when the next-session close arrives; no adjusted forecast outcome is available for the December 7 issue yet.

## Evidence on Hand

- `data/nse_prices_20.csv`: locally fetched adjusted daily prices, ignored by version control.
- `data/per_stock_models/`: trained stock-specific checkpoints and evaluation report.
- `data/news/events.json`: validated event extraction with source links and collection times.
- `data/issued_forecasts.json`: ten experimental forecasts issued on December 5, 2026 for the December 7 target.

## Product Principles

- Show observed prices and model output as different kinds of information.
- Make each news contribution inspectable through a cited headline.
- Keep uncalibrated estimates visibly experimental.
