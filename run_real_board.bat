@echo off
TITLE MCU BSP/IP Validation Platform - REAL BOARD MODE
cd /d "%~dp0"

set "ROOT_DIR=%~dp0"
cd /d "%ROOT_DIR%"

echo =========================================================
echo   MCU BSP/IP VALIDATION PLATFORM [REAL BOARD MODE]
echo =========================================================
echo.
echo 1. Starting AI Agent Backends in REAL BOARD mode...
start "AI Agent Backends (REAL BOARD)" cmd /k "cd /d "%ROOT_DIR%backend" && python start_all_agents.py --mode real"

timeout /t 2 >nul

echo 2. Starting React Dashboard UI (http://localhost:5173)...
start "MCU Dashboard UI" cmd /k "cd /d "%ROOT_DIR%frontend" && npm run dev"

echo.
echo [SUCCESS] Real Board Mode launched!
echo Connect your ST-Link / J-Link / USB-to-UART cable and click [Scan Connected Board] in the UI.
echo.
pause
