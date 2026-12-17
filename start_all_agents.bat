@echo off
TITLE BSP Validation Agent - Real Board Mode
echo Starting all AI Agents in REAL BOARD Mode...
echo Connect your MCU board before proceeding.
echo.
cd /d "%~dp0backend"
python start_all_agents.py --mode real
pause
