# AUTO TRADER Flutter dashboard

Dark mobile dashboard for the local AUTO-TRADER paper engine.

## Features
- Connects to the local backend using a computer LAN address and optional API key.
- Stores the API key with platform secure storage.
- Shows balance, equity, realized PnL and daily PnL.
- Records virtual deposits/withdrawals in the local ledger; these are bookkeeping entries, not bank transfers.
- Shows all six signal gates, matched patterns/setups, observed per-pattern performance, open paper positions and active data source.
- Starts/stops 1-hour or 5-hour sessions.
- Exposes manual scan and persistent emergency-stop/reset controls.
- Refreshes status every five seconds while connected.

## Connect a physical Android phone
1. Start the backend on the computer with `AUTO_TRADER_API_KEY` set.
2. Run Uvicorn on the LAN interface: `python -m uvicorn auto_trader.api:app --host 0.0.0.0 --port 8765`.
3. Find the computer's private LAN IPv4 address (for example `192.168.1.10`).
4. In the app settings, enter `http://COMPUTER_LAN_IP:8765` and the same API key.
5. Keep the phone and computer on the same trusted Wi-Fi network. Do not expose port 8765 to the public internet.

## Build
Install Flutter stable and Android SDK, then run `build_apk.bat` on Windows, or:
```bash
flutter pub get
flutter analyze
flutter test
flutter build apk --release
```

If the Android platform folder has not been generated yet, run `setup_android.bat` first.

The GitHub Actions workflow also builds a release-mode APK artifact when Flutter source changes. The CI APK uses the default debug signing key for device testing; it is not a Play Store-signed production release.
