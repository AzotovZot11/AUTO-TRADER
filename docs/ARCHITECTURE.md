# Architecture

## Components

1. **Data adapters** — provider-specific ingestion; every dataset carries source, symbol, timeframe, timezone and freshness metadata.
2. **Normalizer** — validates OHLCV rows, ordering, duplicates, gaps and numeric invariants.
3. **Indicators and patterns** — deterministic calculations over completed candles only.
4. **Context engine** — trend, volatility, volume, support/resistance and timeframe context.
5. **Strategies** — independent setup generators: trend pullback, breakout/retest, range rejection, momentum continuation and reversal confirmation.
6. **Ensemble** — combines compatible evidence without confusing a score with a calibrated probability.
7. **Risk engine** — position sizing, exposure caps, daily drawdown, loss streaks, cooldown and kill switch.
8. **Paper broker** — next-bar execution model, spread, fees, slippage, expiry, stop-loss and take-profit.
9. **Backtest / validation** — chronological train-validation-test splits, walk-forward runs and out-of-sample metrics.
10. **Ledger** — SQLite records for signals, orders, fills, positions, cash movements and audit events.
11. **API and dashboard** — local backend API and Flutter interface; execution adapter remains disabled until separately approved.

## Candlestick library target

At least 25 deterministic patterns, including:

- Engulfing, Hammer, Inverted Hammer, Hanging Man, Shooting Star, Pin Bar.
- Morning Star, Evening Star, Three White Soldiers, Three Black Crows.
- Rising Three Methods, Falling Three Methods, Inside Bar, breakout, Marubozu.
- Doji variants, Harami, Tweezer Top/Bottom, Piercing Line, Dark Cloud Cover.

Each detector must define direction, required candle count, tolerances and context tags, and have synthetic unit fixtures. Pattern score must not be reported as a win rate.

## Validation rules

- All feature calculations at time *t* use information available at or before *t*.
- A signal generated at candle close cannot fill at that same close unless the execution model explicitly supports it; default paper fills use the next bar open.
- Fees, spread and slippage are included in net results.
- Train, validation and test periods are chronological and non-overlapping.
- No duplicate position opens for the same signal; every state transition is auditable.
- Confidence intervals accompany win-rate estimates; insufficient samples are marked insufficient.
- Synthetic data is never labelled live; historical providers are not described as real-time unless verified.
