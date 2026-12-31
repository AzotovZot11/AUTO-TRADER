@echo off
setlocal
cd /d "%~dp0"
where flutter >nul 2>nul
if errorlevel 1 (
  echo Flutter SDK not found. Install Flutter and add flutter\bin to PATH.
  exit /b 1
)
flutter create --platforms=android --project-name auto_trader_app --org com.autotrader .
if errorlevel 1 exit /b 1
flutter pub get
if errorlevel 1 exit /b 1
echo Android project is ready.
