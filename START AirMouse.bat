@echo off
title AirMouse — Starting...
color 0B
echo.
echo  ================================================
echo   AirMouse - Phone to Mouse via QR Code
echo  ================================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python not found! Please install Python 3.8+
    echo  Download from: https://python.org/downloads
    pause
    exit /b 1
)

echo  [OK] Python found
echo.

:: Install dependencies if needed
echo  [*] Checking dependencies...
pip install flask flask-cors websockets pynput qrcode[pil] Pillow --quiet --disable-pip-version-check

echo  [OK] Dependencies ready
echo.

:: Start the server
echo  [*] Starting AirMouse server...
echo  [*] A window with QR code will appear.
echo  [*] Scan it with your phone to connect!
echo.
echo  Press Ctrl+C or close the QR window to stop.
echo.

cd /d "%~dp0"
python server.py

pause
