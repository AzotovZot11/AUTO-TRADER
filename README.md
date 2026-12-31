# AUTO-TRADER

Platform-independent market-analysis and paper-trading research system.

<small>Development line: 0.3.0 · Live order execution: disabled</small>

## Current repository status

- Python backend core from the 0.2 archive has been migrated.
- 28 deterministic candlestick detectors and five independent setup families are added.
- Signal records now include pattern matches, setup matches and directional ensemble evidence.
- Persistent SQLite emergency stop blocks monitoring and manual scans; paper positions close only against fresh cached quotes.
- Loss-streak cooldown timestamps survive backend restarts.
- GitHub Actions runs the backend test suite and compile checks on pushes and pull requests; the latest verified backend run passed 46 tests.
- Android release-mode test APK is available from the Flutter Actions workflow artifacts.
- The six original filters, SQLite paper ledger, local API, CSV/Stooq research adapters and next-bar backtester are retained.
- Added a Flutter Android dashboard with six filters, account metrics, observed pattern/setup performance, virtual cash ledger controls, 1/5-hour session controls, secure API-key storage and emergency-stop controls; Android release-mode test APK is built by GitHub Actions (debug-signed for device testing, not Play Store release).

## Mobile dashboard

See [Flutter Android dashboard](flutter_app/README.md).

## Architecture and roadmap

- [Backend guide](backend/README.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Implementation roadmap](docs/ROADMAP.md)
- [Changelog](CHANGELOG.md)

## Safety and data integrity

- Synthetic, historical and live data must be labelled distinctly.
- Pattern strength and setup scores are heuristic evidence scores, not win probabilities.
- Historical win rates are only reported from closed paper trades, with sample counts and Wilson intervals.
- No look-ahead in signal generation; backtests use next-bar entry.
- Real order execution stays disabled until official API access, legal availability and strategy robustness are independently checked.
- Never commit API keys, passwords, tokens, private keys or account credentials.

## Backend quick start (Windows PowerShell)

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn auto_trader.api:app --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765/docs` for the local API.

## Tests

```powershell
cd backend
python -m pytest -q
python -m compileall -q auto_trader tests
```

This is a research and paper-trading project, not a promise of returns or a ready-to-use real-money trading bot.
