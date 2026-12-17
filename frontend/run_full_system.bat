@echo off
TITLE MCU BSP/IP Validation Platform - Full System Launcher

:: Detect main_project root directory
if exist "%~dp0start_all_agents.py" (
    set "ROOT_DIR=%~dp0"
) else (
    set "ROOT_DIR=%~dp0..\"
)

cd /d "%ROOT_DIR%"

echo =========================================================
echo   MCU BSP/IP VALIDATION PLATFORM & FLASHER
echo =========================================================
echo.
echo 1. Starting 13 AI Agent Backends (Ports 8000 - 8012)...
start "AI Agent Backends" cmd /k "cd /d "%ROOT_DIR%" && python start_all_agents.py --mode simulation"

timeout /t 2 >nul

echo 2. Starting React Dashboard UI (http://localhost:5173)...
start "MCU Dashboard UI" cmd /k "cd /d "%ROOT_DIR%mcu-validation-dashboard" && npm run dev"

echo.
echo [SUCCESS] Application launched in separate terminal windows!
echo Open your browser at: http://localhost:5173
echo.
pause
