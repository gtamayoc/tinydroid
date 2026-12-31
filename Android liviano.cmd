@echo off
setlocal
set "TD=%~dp0.android-local\tinydroid\tinydroid-windows\tinydroid-v0.11.5.exe"
if defined TINYDROID_EXE set "TD=%TINYDROID_EXE%"
if not exist "%TD%" (
  echo Tinydroid is missing. See docs\android-pc.md or set TINYDROID_EXE.
  pause
  exit /b 1
)
if "%~1"=="" (
  start "" "%TD%" --locale es-CO --no-stats --no-adb --offline
) else (
  start "" "%TD%" --locale es-CO --no-stats --no-adb --offline "%~f1"
)
