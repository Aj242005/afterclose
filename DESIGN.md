# Afterclose design

The dashboard is a calm operating screen for examining a forecast. Its signature move is a **one-session forecast step**: observed OHLC candles end on the last known trading date, then the price model and news-adjusted closing-price lines extend by exactly one trading slot. Changing the visible history range changes the scale of that step naturally.

## Visual system

- Canvas: cool mist `#f4f7f6`; deep blue-green ink `#244148`; restrained teal `#4b817c` for rising candles; warm terracotta `#bf6d5d` for falling candles and the news-adjusted line; slate `#526f83` for the price model.
- Type: Manrope for interface, numbers, and controls; Newsreader for the stock title and explanatory heading.
- Layout: a quiet stock rail, a generous chart workspace, and source headlines visible beside the chart on desktop. On mobile, the first linked headline appears immediately above the chart.
- Glass effect: the sticky top bar uses translucent colour and backdrop blur while content scrolls beneath it. Chart and evidence surfaces remain opaque for contrast.
- Controls stay familiar: stock buttons, candlestick/close toggle, 1M/3M/1Y/All range buttons, and source links.
- The stock rail adds a compact direction filter. The chart has 1M, 3M, 1Y and All history plus quiet SMA overlays. Company and observed market measures sit below the forecast summary, with source and model limitations next to the numbers they qualify.
- A pale green explanation band now sits above the chart. It states the price-model estimate, the bounded news shift, the final direction, and the model-selected source and technical factors. On mobile the additional factors are expandable, keeping the chart within reach.

## Product truth

Observed OHLC bars stop on December 4, 2026. The December 7 point is an experimental **closing-price** forecast issued December 5. No future candlestick is fabricated. Full source headlines, publisher, publication date, and link are shown for the events behind the adjustment. The semantic shift is bounded by an illustrative KL proxy and has not been calibrated or backtested as a trading edge.
