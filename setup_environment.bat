@echo off
title MCU BSP Validation Platform - Automated Setup
echo ===================================================================
echo     MCU BSP Validation Platform - Setup & Dependency Installer
echo ===================================================================
echo.

echo [1/3] Verifying Python installation...
python --version
if %errorlevel% neq 0 (
    echo [ERROR] Python 3.10+ is required but not found in PATH. Please install Python.
    pause
    exit /b 1
)

echo [2/3] Installing Python microservice dependencies...
pip install fastapi uvicorn pydantic pyserial pyocd aiosqlite pyyaml requests
if exist "requirements.txt" (
    pip install -r requirements.txt
)

echo [3/3] Setting up React UI Dashboard dependencies...
cd /d "%~dp0frontend"
call npm install
cd /d "%~dp0"

echo.
echo ===================================================================
echo   Setup Complete! You can now run "launch_platform.bat" to start.
echo ===================================================================
pause
