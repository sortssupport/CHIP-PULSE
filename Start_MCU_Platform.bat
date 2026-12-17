@echo off
title MCU BSP Validation Platform Launcher
cd /d "%~dp0"
echo ======================================================================
echo           MCU BSP/IP VALIDATION PLATFORM DESKTOP LAUNCHER
echo ======================================================================
echo.

if exist "%~dp0MCU BSP Validation Platform.exe" (
    echo Starting Desktop Application...
    start "" "%~dp0MCU BSP Validation Platform.exe"
    exit /b 0
)

if exist "%~dp0packaging\dist_electron\MCU BSP Validation Platform-win32-x64\MCU BSP Validation Platform.exe" (
    echo Starting Desktop Application...
    start "" "%~dp0packaging\dist_electron\MCU BSP Validation Platform-win32-x64\MCU BSP Validation Platform.exe"
    exit /b 0
)

if exist "%~dp0packaging\dist\mcu_backend\mcu_backend.exe" (
    echo Starting Backend Engine...
    start "" "%~dp0packaging\dist\mcu_backend\mcu_backend.exe" --mode real
) else if exist "%~dp0mcu_backend\mcu_backend.exe" (
    echo Starting Backend Engine...
    start "" "%~dp0mcu_backend\mcu_backend.exe" --mode real
) else (
    echo Starting Python Backend...
    cd /d "%~dp0backend"
    start "" python start_all_agents.py --mode real
)

echo Platform services initiated.
