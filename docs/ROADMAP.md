# Implementation roadmap

This roadmap consolidates the agreed scope. Items are not marked complete until code and tests verify them.

## Phase 1 — Source migration and baseline audit
- [ ] Import the complete 0.2 project without losing existing functionality.
- [ ] Compare migrated files with the source archive and preserve provenance.
- [ ] Run backend tests, static checks and API smoke tests.
- [ ] Record known defects and reproducible commands.

## Phase 2 — Market data and signal engine
- [ ] Validate OHLCV schema, timestamps, duplicates, gaps and source labels.
- [ ] Implement 25+ deterministic candlestick detectors with unit fixtures.
- [ ] Add long/short signal metadata and context tags.
- [ ] Add trend pullback, breakout/retest, range rejection, momentum continuation and reversal-confirmation strategies.
- [ ] Add ensemble scoring and avoid unsupported probability claims.

## Phase 3 — Research-quality backtesting
- [ ] Enforce chronological train/validation/test splits.
- [ ] Add walk-forward evaluation and leakage checks.
- [ ] Model next-bar fills, spread, fees and slippage.
- [ ] Report sample size, win rate, expectancy, drawdown and Wilson intervals.
- [ ] Calibrate probabilities only on adequate out-of-sample samples.

## Phase 4 — Paper broker and risk
- [ ] Complete open/close lifecycle, expiry, stop-loss and take-profit.
- [ ] Add position sizing and exposure limits.
- [ ] Add daily loss/drawdown limits, loss-streak controls and cooldown.
- [ ] Add kill switch and persistent equity accounting.
- [ ] Add audit events for every decision and state transition.

## Phase 5 — API and mobile dashboard
- [ ] Preserve the dark dashboard concept and one main Start/Stop control.
- [ ] Support 1-hour and 5-hour sessions.
- [ ] Show six filtering levels, capital, open positions, history and idle state.
- [ ] Verify phone-to-computer local API connectivity and authentication.
- [ ] Build an APK only when the Flutter SDK is available; verify the artifact.

## Phase 6 — Platform integration (later)
- [ ] Research official, legally available APIs and their instrument/data semantics.
- [ ] Validate data-feed differences and execution rules.
- [ ] Keep live orders disabled until explicit platform selection and separate safety review.
- [ ] Never bypass regional, banking or regulatory restrictions.

## Release gate
A release is not complete until automated tests pass, the working tree is clean, documentation matches behavior, and ZIP/APK artifacts (if produced) are verified. No performance claim is made without reproducible out-of-sample evidence.
