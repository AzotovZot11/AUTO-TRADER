# AUTO-TRADER backend — 0.3 development build

Platform-independent analysis and paper-trading core. Live execution is disabled.

## Data sources
- `demo`: synthetic test data; by default it cannot open paper positions.
- `csv`: local OHLCV history.
- `stooq`: public research history that may be delayed or daily, not an execution quote feed.

## Analysis
- Six original filters: data quality/freshness, spread/volatility, EMA trend, RSI momentum, candle quality and multi-factor agreement.
- 28 deterministic candle pattern detectors in `auto_trader/patterns.py`.
- Independent setups in `auto_trader/setups.py`: trend pullback, breakout/retest, range rejection, momentum continuation and reversal confirmation.
- Pattern and ensemble scores are heuristic evidence scores, never win probabilities.
- Historical win-rate statistics use closed paper trades, sample counts and Wilson intervals; reports break down observed results by pattern and setup. Insufficient samples must not be interpreted as a proven edge.

## Research and risk
- SQLite ledger and audit events.
- Paper-only execution adapter; live adapter fails closed.
- Position sizing, daily loss limit including floating PnL, open-position cap, persistent loss-streak cooldown, stop-loss, take-profit and expiry.
- Capital reserved by open positions is excluded from withdrawable cash.
- A portfolio-wide exposure cap limits the sum of open paper stakes, even when multiple concurrent positions are enabled.
- Paper entries/exits and backtests include configurable adverse slippage, spread and fees; walk-forward splits are chronological 60/20/20.
- Synthetic data is explicitly labelled and excluded from default paper entry.

## Run (Windows PowerShell)
```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env if you want to change the data source or risk settings.
python -m uvicorn auto_trader.api:app --host 127.0.0.1 --port 8765
```
API docs: `http://127.0.0.1:8765/docs`.

For a phone on the same trusted local network, configure a strong local key and bind only as needed:
```powershell
$env:AUTO_TRADER_API_KEY="use-a-long-random-local-key"
python -m uvicorn auto_trader.api:app --host 0.0.0.0 --port 8765
```
Do not expose the API port to the public internet.

## Tests
```powershell
cd backend
python -m pytest -q
python -m compileall -q auto_trader tests
```

## Emergency stop
- `POST /api/kill` persists a kill-switch state, stops the scan loop and closes paper positions only when a sufficiently fresh cached quote is available.
- If a position has no fresh quote, it remains open and is explicitly reported; the kill switch still blocks all new scans and entries.
- `POST /api/kill/reset` manually clears the persistent stop state. It does not restart monitoring.
- The kill switch also blocks manual `POST /api/scan` requests. Its state survives a backend restart.
- Risk cooldown timestamps are persisted in SQLite so a restart cannot silently bypass a loss-streak pause.
- `POST /api/stop` only stops monitoring; use the emergency endpoint when you intend to activate the fail-closed guard.

## Important
The 0.3 migration is still in progress. This backend README does not claim that the Flutter dashboard has been migrated. Do not connect real money or enable live orders based on this research build.
