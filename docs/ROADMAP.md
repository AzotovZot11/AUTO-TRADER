# Implementation roadmap

Items are marked complete only after implementation and checks.

## Phase 1 — 0.2 source migration and baseline audit
- [x] Migrate Python backend models, config, indicators, data adapters, ledger, risk, execution, engine, API, backtest and statistics.
- [x] Preserve synthetic/CSV/Stooq source labelling and paper-only execution.
- [x] Run regression tests, compile checks and API smoke tests in the working archive.
- [ ] Migrate Flutter dashboard, launch scripts and full original documentation.
- [ ] Compare every migrated source file against 0.2 and complete repository-wide verification.

## Phase 2 — Market data and signal engine
- [x] Add 28 deterministic candlestick detectors with direction and context tags.
- [x] Add trend-pullback, breakout/retest, range-rejection, momentum-continuation and reversal-confirmation setup detectors.
- [x] Add directional ensemble scoring and signal metadata.
- [x] Add positive synthetic fixtures for all 28 registered candle detectors.
- [x] Add deterministic synthetic fixtures for all five independent setup families.
- [ ] Add robust OHLCV gap/duplicate/freshness policies per provider.
- [x] Persist pattern/setup metadata with paper entries and report observed per-pattern/per-setup results with Wilson intervals using the complete closed-trade history.

## Phase 3 — Research-quality backtesting
- [x] Chronological train/validation/test split and walk-forward reporting.
- [x] Next-bar paper entry, spread, fees, stop-loss, take-profit and expiry model.
- [x] Win-rate sample size and Wilson confidence intervals for paper history.
- [x] Add configurable adverse slippage to paper entries/exits and backtests.
- [x] Add base/moderate/severe spread, fee and slippage stress scenarios.
- [ ] Add tests for intrabar ambiguity, gap-through stops and no-lookahead invariants.
- [ ] Calibrate probabilities only on adequate out-of-sample samples; no calibration is currently claimed.

## Phase 4 — Paper broker and risk
- [x] Paper open/close lifecycle and SQLite audit ledger.
- [x] Position sizing, daily loss limit, open-position cap and loss-streak cooldown.
- [x] Kill/stop control for monitoring session; live execution fails closed.
- [x] Add persistent risk state, equity-aware daily loss guard including floating PnL, and explicit emergency kill-switch state.
- [x] Block manual scans and session restarts while the persistent kill switch is active.
- [x] Require a fresh cached quote before emergency paper exits; report positions that cannot be safely marked.
- [x] Add tests for kill-switch persistence, restart lockout, manual scan lockout, fresh/stale quote exits, reserved capital and floating-loss limits.
- [x] Add backward-compatible SQLite migration for legacy trade tables.
- [ ] Add stronger order idempotency and database recovery tests.

## Phase 5 — API and mobile dashboard
- [x] Local API, status, start/stop, scan, ledger, performance, CSV export and backtest endpoints.
- [x] Add Flutter dashboard with six filters, financial panel, 1/5-hour session controls, secure API-key storage and emergency stop.
- [x] Add observed paper performance by pattern and setup to the dashboard.
- [x] Add Flutter API-client tests and pass static analysis.
- [ ] Verify phone-to-computer connection and authentication.
- [x] Build and verify release APK through GitHub Actions; installable artifact is uploaded with a 14-day retention window.

## Phase 6 — Platform integration (later)
- [ ] Research official, legally available APIs and instrument/data semantics.
- [ ] Validate data-feed differences and execution rules.
- [ ] Keep live orders disabled until a separate platform and safety review.
- [ ] Never bypass regional, banking or regulatory restrictions.

## Release gate
A release requires full tests, clean repository, matching docs and verified artifacts. No performance claim is made without reproducible out-of-sample evidence.
