@echo off
title MCU BSP Validation Platform - Launcher
echo ===================================================================
echo     Launching MCU BSP Validation Platform (Agents + Dashboard)
echo ===================================================================
echo.

echo [1/2] Starting Peripheral AI Agent Backends in Real Hardware Mode...
start "MCU AI Agents Backend" cmd /k "cd /d "%~dp0backend" && python start_all_agents.py --mode real"

echo [2/2] Starting Web Dashboard UI...
cd /d "%~dp0frontend"
start "MCU Validation Dashboard" cmd /k "npm run dev"

timeout /t 3 >nul
start http://localhost:5173/

echo.
echo Platform successfully launched!
echo - Local UI: http://localhost:5173/
echo.
pause
