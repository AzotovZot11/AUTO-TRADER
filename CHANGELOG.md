# Changelog

## 0.3.0 — research engine expansion (in progress)
- Added Flutter Android dashboard: API connection settings, secure key storage, live status refresh, finance panel, six filter results, positions, session controls and emergency stop.
- Added Flutter API-client tests and an Android CI workflow that analyzes, tests and builds a release APK artifact.
- Paper entries now retain the detected patterns and setup names; performance reports break down observed results by pattern and setup with sample counts and Wilson intervals.
- Added overall and per-pattern 95% Wilson confidence intervals to the mobile performance view.
- Added base/moderate/severe execution-cost stress testing and full closed-trade-history statistics.
- Added virtual deposit/withdrawal controls and visible pattern/setup/ensemble details to the dashboard.
- Added persistent SQLite emergency kill switch with explicit manual reset; monitoring and manual scans are blocked while active.
- Emergency paper exits require a sufficiently fresh cached quote; positions without one remain open and are reported rather than closed at a stale price.
- Persisted risk cooldown timestamps across backend restarts.
- Tightened hammer, inverted-hammer, hanging-man and shooting-star detectors to require the appropriate prior trend context.
- Added positive synthetic fixtures for all 28 registered candle patterns.
- Daily risk checks now include floating PnL and calculate the UTC-day starting equity from ledger activity.
- Withdrawals cannot consume capital reserved by open paper positions.
- Added startup migration for legacy SQLite trade tables.
- When quotes become stale, open paper positions are conservatively marked at the configured stop-loss for risk checks.
- Added configurable adverse slippage on paper entries/exits and included it in backtests and floating-equity estimates.
- Added a portfolio-wide exposure cap so increasing the concurrent position limit cannot multiply risk without bound.
- Migrated the Python backend core from the 0.2 archive into the repository.
- Added 28 deterministic OHLC pattern detectors with direction, morphology score and context tags.
- Added independent trend-pullback, breakout/retest, range-rejection, momentum-continuation and reversal-confirmation setup detectors.
- Added directional ensemble evidence scores; these are not calibrated win probabilities.
- Added pattern and setup metadata to each analyzed signal and persisted it in the audit-oriented signal ledger.
- Added regression tests for the original engine and new pattern library.
- Automated checks in the working archive: 21 tests passed; compileall passed; API smoke tests passed.
- Flutter source migration and APK build are still pending; live execution remains disabled.

## Repository initialization
- Added architecture, roadmap, secure ignore rules and environment template.
