import React, { useEffect, useRef, useState } from 'react';
import { CandlestickSeries, createChart, LineSeries, LineStyle } from 'lightweight-charts';
import { chartSeries } from '../chart-data.mjs';

const colors = { ink: '#244148', grid: '#e5ebea', up: '#5f978b', down: '#c97c6c', model: '#526f83', adjusted: '#bf6d5d' };
const rupees = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 });
const priceFormat = { type: 'custom', formatter: (value) => rupees.format(value), minMove: 0.01 };

export default function MarketChart({ stock, range, mode, overlays }) {
  const host = useRef(null);
  const [hover, setHover] = useState(null);

  useEffect(() => {
    if (!host.current) return undefined;
    const data = chartSeries(stock, range);
    const container = host.current;
    const chart = createChart(container, {
      width: container.clientWidth,
      height: container.clientHeight,
      layout: { background: { type: 'solid', color: '#fbfcfb' }, textColor: '#60747a', fontFamily: 'Manrope', fontSize: 12 },
      grid: { vertLines: { color: '#f1f4f3' }, horzLines: { color: colors.grid } },
      rightPriceScale: { borderColor: '#d6e0de', scaleMargins: { top: 0.09, bottom: 0.08 } },
      timeScale: { borderColor: '#d6e0de', rightOffset: 2, barSpacing: 10, fixLeftEdge: true },
      crosshair: { vertLine: { color: '#a7b9b6', labelBackgroundColor: colors.ink },
                   horzLine: { color: '#a7b9b6', labelBackgroundColor: colors.ink } },
    });

    const observed = mode === 'candles'
      ? chart.addSeries(CandlestickSeries, {
          upColor: colors.up, downColor: colors.down, borderVisible: false,
          wickUpColor: colors.up, wickDownColor: colors.down, lastValueVisible: false, priceFormat,
        })
      : chart.addSeries(LineSeries, { color: colors.ink, lineWidth: 2, lastValueVisible: false, priceFormat });
    observed.setData(mode === 'candles' ? data.candles : data.closes);
    if (overlays.sma20) {
      const average = chart.addSeries(LineSeries, { color: '#b59655', lineWidth: 1, priceLineVisible: false,
        lastValueVisible: false, crosshairMarkerVisible: false, title: 'SMA 20', priceFormat });
      average.setData(data.sma20);
    }
    if (overlays.sma50) {
      const average = chart.addSeries(LineSeries, { color: '#8b82a8', lineWidth: 1, priceLineVisible: false,
        lastValueVisible: false, crosshairMarkerVisible: false, title: 'SMA 50', priceFormat });
      average.setData(data.sma50);
    }
    if (overlays.ema20) {
      const average = chart.addSeries(LineSeries, { color: '#527e9b', lineWidth: 1, priceLineVisible: false,
        lastValueVisible: false, crosshairMarkerVisible: false, title: 'EMA 20', priceFormat });
      average.setData(data.ema20);
    }
    if (overlays.rsi14 && data.rsi14.length) {
      const rsi = chart.addSeries(LineSeries, { color: '#8a79a8', lineWidth: 2, priceLineVisible: false,
        lastValueVisible: true, title: 'RSI 14', priceFormat: { type: 'custom', formatter: (value) => value.toFixed(1), minMove: 0.1 } }, 1);
      rsi.setData(data.rsi14);
      for (const value of [30, 70]) rsi.createPriceLine({ price: value, color: '#b4adb9', lineWidth: 1,
        lineStyle: LineStyle.Dashed, axisLabelVisible: false, title: '' });
      chart.panes()[1].setHeight(115);
    }
    const model = chart.addSeries(LineSeries, {
      color: colors.model, lineWidth: 2, lineStyle: LineStyle.Dashed,
      lastValueVisible: true, priceLineVisible: false, title: 'Price model', priceFormat,
    });
    const adjusted = chart.addSeries(LineSeries, {
      color: colors.adjusted, lineWidth: 3,
      lastValueVisible: true, priceLineVisible: false, title: 'With news', priceFormat,
    });
    model.setData(data.model);
    adjusted.setData(data.adjusted);
    // Logical bars, rather than pixels, make the projection exactly one next-session step at every range.
    chart.timeScale().setVisibleLogicalRange({ from: -0.5, to: data.candles.length + 1.5 });
    const onMove = (param) => {
      if (!param.time) { setHover(null); return; }
      const observedValue = param.seriesData.get(observed);
      const modelValue = param.seriesData.get(model);
      const adjustedValue = param.seriesData.get(adjusted);
      setHover({ time: String(param.time), observed: observedValue || null,
                 model: modelValue?.value, adjusted: adjustedValue?.value });
    };
    chart.subscribeCrosshairMove(onMove);
    const resize = new ResizeObserver(() => chart.applyOptions({ width: container.clientWidth, height: container.clientHeight }));
    resize.observe(container);
    return () => { resize.disconnect(); chart.unsubscribeCrosshairMove(onMove); chart.remove(); };
  }, [stock, range, mode, overlays.sma20, overlays.sma50, overlays.ema20, overlays.rsi14]);

  const last = stock.history.at(-1);
  const display = hover?.observed
    ? hover.observed.open === undefined
      ? `Close ${rupees.format(hover.observed.value)}`
      : `O ${rupees.format(hover.observed.open)}   H ${rupees.format(hover.observed.high)}   L ${rupees.format(hover.observed.low)}   C ${rupees.format(hover.observed.close)}`
    : hover?.adjusted !== undefined
      ? `Price model ${rupees.format(hover.model)}  ·  With news ${rupees.format(hover.adjusted)}`
      : `O ${rupees.format(last.open)}   H ${rupees.format(last.high)}   L ${rupees.format(last.low)}   C ${rupees.format(last.close)}`;

  return <>
    <div className="chart-readout" aria-live="polite"><span>{hover?.time || last.date}</span><span>{display}</span></div>
    <div className={`market-chart ${overlays.rsi14 ? 'with-rsi' : ''}`} ref={host} role="img" aria-label={`${stock.name} observed ${mode === 'candles' ? 'OHLC candlesticks' : 'closing prices'} through ${last.date}, then one next-session price model and news-adjusted forecast for ${stock.targetDate}${overlays.rsi14 ? ', with RSI 14 in a separate pane' : ''}`} />
    <div className="chart-time-note"><span>{dataLabel((range ? stock.history.slice(-range) : stock.history)[0].date)}</span><span className="future-note">Observed history <b>→</b> one forecast session</span><span>{dataLabel(stock.targetDate)}</span></div>
  </>;
}

function dataLabel(date) {
  return new Intl.DateTimeFormat('en-IN', { day: '2-digit', month: 'short', year: 'numeric', timeZone: 'UTC' })
    .format(new Date(`${date}T12:00:00Z`));
}
