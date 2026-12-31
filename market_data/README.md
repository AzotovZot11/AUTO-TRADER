# Market data input

The backend CSV provider expects one file per symbol, named `SYMBOL.csv`, with a header:

```csv
timestamp,open,high,low,close,volume
2026-12-30T10:00:00Z,1.0800,1.0810,1.0790,1.0805,120
```

- Timestamps must be ISO-8601; UTC is recommended.
- Candles must be chronological, unique, and completed.
- OHLC values must satisfy `low <= min(open, close) <= max(open, close) <= high`.
- At least 40 rows are required by the provider.
- The six-level analyzer rejects stale data; tune `AUTO_TRADER_MAX_DATA_AGE` only to match the real candle interval and source latency.
- Never relabel synthetic or delayed historical data as live.
- Stooq is a research/history source and may return daily data. It is not suitable for real-time execution.
