@echo off
title Stop MCU BSP Validation Platform
echo ======================================================================
echo           STOPPING ALL MCU BSP VALIDATION PLATFORM SERVICES
echo ======================================================================

echo Releasing active ST-Link / USB probe handles cleanly...
powershell -NoProfile -Command "try { Invoke-RestMethod -Uri 'http://127.0.0.1:8012/api/flasher/shutdown' -Method Post -TimeoutSec 1 | Out-Null } catch {}" >nul 2>&1

echo Stopping standalone backend executable if active...
taskkill /F /IM mcu_backend.exe >nul 2>&1

echo Stopping services on ports 8000 to 8015...
for /L %%P in (8000,1,8015) do (
    for /f "tokens=5" %%a in ('netstat -aon ^| findstr /R ":%%P .*LISTENING"') do (
        taskkill /F /PID %%a >nul 2>&1
    )
)

echo Stopping dashboard server on port 5173...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr /R ":5173 .*LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)

echo [SUCCESS] All services stopped successfully.
ping -n 2 127.0.0.1 >nul
