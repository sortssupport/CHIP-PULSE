@echo off
TITLE MCU BSP/IP Validation Platform - Full System Launcher
cd /d "%~dp0"

set "ROOT_DIR=%~dp0"
cd /d "%ROOT_DIR%"

echo =========================================================
echo   MCU BSP/IP VALIDATION PLATFORM & FLASHER
echo =========================================================
echo.
echo 1. Starting AI Agent Backends (Real Board Mode)...
start "AI Agent Backends" cmd /k "cd /d "%ROOT_DIR%backend" && python start_all_agents.py --mode real"

timeout /t 2 >nul

echo 2. Starting React Dashboard UI (http://localhost:5173)...
start "MCU Dashboard UI" cmd /k "cd /d "%ROOT_DIR%frontend" && npm run dev"

echo.
echo [SUCCESS] Application launched in separate terminal windows!
echo Open your browser at: http://localhost:5173
echo.
pause