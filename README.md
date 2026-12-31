# AUTO-TRADER

Platform-independent trading research and paper-trading system.

> **Current status:** repository connected. The 0.2 source archive has not yet been migrated or independently audited in this repository. No live trading is enabled.

## Goals

- Ingest and normalize OHLCV market data from clearly identified sources.
- Detect candlestick patterns and contextual market setups.
- Combine independent strategies with transparent scoring.
- Backtest chronologically with transaction costs and walk-forward validation.
- Simulate orders in a paper broker with realistic execution assumptions.
- Enforce position sizing, drawdown limits, cooldowns and a kill switch.
- Maintain an auditable SQLite ledger and performance statistics.
- Expose a local API and mobile dashboard.

## Safety and data integrity

- Synthetic, historical and live data must be labelled distinctly.
- Pattern strength is not a win probability.
- Probabilities may only be calibrated on adequate out-of-sample data.
- Never use future candles in signals or backtests.
- Real order execution stays disabled until official API access, legal availability and strategy robustness are independently checked.
- Never commit API keys, passwords, tokens, private keys or account credentials.

## Planned architecture

See [Architecture](docs/ARCHITECTURE.md) and [Roadmap](docs/ROADMAP.md).

## Development

The exact setup and test commands will be documented after the 0.2 source archive has been migrated and verified. This initial documentation commit is not a runnable release.
