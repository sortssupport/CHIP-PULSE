@echo off
setlocal enabledelayedexpansion
title MCU BSP Validation Platform Desktop Setup
cd /d "%~dp0..\"
set "ROOT_DIR=%cd%"

echo ======================================================================
echo           MCU BSP/IP VALIDATION PLATFORM DESKTOP INSTALLER
echo ======================================================================
echo.

set "TARGET_DIR=%LOCALAPPDATA%\MCU_BSP_Validation_Platform"
echo Target Installation Folder: %TARGET_DIR%
echo.

echo [1/4] Building latest React Dashboard assets...
cd /d "%ROOT_DIR%\frontend"
call npm run build
cd /d "%ROOT_DIR%"

echo.
echo [2/4] Copying platform files to destination...
if not exist "%TARGET_DIR%" mkdir "%TARGET_DIR%"

xcopy /E /I /Y "backend\desktop_launcher.py" "%TARGET_DIR%\backend\" >nul
xcopy /E /I /Y "Start_MCU_Platform.bat" "%TARGET_DIR%\" >nul
xcopy /E /I /Y "Stop_MCU_Platform.bat" "%TARGET_DIR%\" >nul
xcopy /E /I /Y "setup_offline_ai.bat" "%TARGET_DIR%\" >nul
xcopy /E /I /Y "backend\start_all_agents.py" "%TARGET_DIR%\backend\" >nul
xcopy /E /I /Y "backend\test_generator_core.py" "%TARGET_DIR%\backend\" >nul
xcopy /E /I /Y "backend\unified_backend.py" "%TARGET_DIR%\backend\" >nul
xcopy /E /I /Y ".env" "%TARGET_DIR%\" >nul
xcopy /E /I /Y "frontend\dist" "%TARGET_DIR%\frontend\dist\" >nul

xcopy /E /I /Y "backend\knowledge_base" "%TARGET_DIR%\backend\knowledge_base\" >nul
xcopy /E /I /Y "backend\agents" "%TARGET_DIR%\backend\agents\" >nul

echo.
echo [3/4] Creating Desktop and Start Menu Shortcuts...
powershell -ExecutionPolicy Bypass -Command "$WshShell = New-Object -comObject WScript.Shell; $Desktop = [System.Environment]::GetFolderPath('Desktop'); $Shortcut = $WshShell.CreateShortcut(\"$Desktop\MCU BSP Validation Platform.lnk\"); $Shortcut.TargetPath = \"$env:LOCALAPPDATA\MCU_BSP_Validation_Platform\Start_MCU_Platform.bat\"; $Shortcut.WorkingDirectory = \"$env:LOCALAPPDATA\MCU_BSP_Validation_Platform\"; $Shortcut.Save(); $StartMenu = [System.Environment]::GetFolderPath('StartMenu') + '\Programs'; $SmShortcut = $WshShell.CreateShortcut(\"$StartMenu\MCU BSP Validation Platform.lnk\"); $SmShortcut.TargetPath = \"$env:LOCALAPPDATA\MCU_BSP_Validation_Platform\Start_MCU_Platform.bat\"; $SmShortcut.WorkingDirectory = \"$env:LOCALAPPDATA\MCU_BSP_Validation_Platform\"; $SmShortcut.Save()"

echo.
echo [4/4] Installation Complete!
echo ======================================================================
echo [SUCCESS] MCU BSP Validation Platform has been installed!
echo - Desktop Shortcut created: "MCU BSP Validation Platform"
echo - Start Menu Shortcut created.
echo ======================================================================
echo.
set /p RUN_NOW="Would you like to launch the application now? (Y/N): "
if /i "%RUN_NOW%"=="Y" (
    start "" "%TARGET_DIR%\Start_MCU_Platform.bat"
)
