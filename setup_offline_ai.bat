@echo off
setlocal enabledelayedexpansion
title Setup Offline AI Engine (Ollama)

echo ======================================================================
echo           OFFLINE LOCAL AI ENGINE SETUP (OLLAMA)
echo ======================================================================
echo.

:: 1. Check if Ollama is already installed
set "OLLAMA_EXE="

if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" (
    set "OLLAMA_EXE=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
) else if exist "C:\Program Files\Ollama\ollama.exe" (
    set "OLLAMA_EXE=C:\Program Files\Ollama\ollama.exe"
) else (
    where ollama >nul 2>&1
    if !ERRORLEVEL! EQU 0 (
        for /f "tokens=*" %%i in ('where ollama') do (
            set "OLLAMA_EXE=%%i"
            goto :found_ollama
        )
    )
)
:found_ollama

:: 2. Download and install if not found
if "!OLLAMA_EXE!"=="" (
    echo [1/3] Ollama is not installed on this system.
    echo Downloading Ollama Windows Installer from ollama.com...
    
    :: Always download to %TEMP% to prevent "Permission denied" in Program Files
    set "TARGET_EXE=%TEMP%\OllamaSetup.exe"
    if exist "!TARGET_EXE!" del /f /q "!TARGET_EXE!" >nul 2>&1
    
    :: Try curl.exe first (with User-Agent and follow redirects)
    where curl.exe >nul 2>&1
    if !ERRORLEVEL! EQU 0 (
        echo [INFO] Downloading via curl to !TARGET_EXE!...
        curl.exe -L -k --user-agent "Mozilla/5.0 (Windows NT 10.0; Win64; x64)" "https://ollama.com/download/OllamaSetup.exe" -o "!TARGET_EXE!"
    )
    
    :: Fallback to PowerShell BITS or WebClient if curl fails
    if not exist "!TARGET_EXE!" (
        echo [INFO] Trying PowerShell BitsTransfer...
        powershell -ExecutionPolicy Bypass -Command "Import-Module BitsTransfer; Start-BitsTransfer -Source 'https://ollama.com/download/OllamaSetup.exe' -Destination '!TARGET_EXE!'"
    )

    if not exist "!TARGET_EXE!" (
        echo [INFO] Trying PowerShell WebClient with TLS 1.2...
        powershell -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; $wc = New-Object System.Net.WebClient; $wc.Headers.Add('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'); $wc.DownloadFile('https://ollama.com/download/OllamaSetup.exe', '!TARGET_EXE!')"
    )

    if not exist "!TARGET_EXE!" (
        echo.
        echo [ERROR] Could not download OllamaSetup.exe automatically.
        echo Please manually download and install Ollama from: https://ollama.com/download
        pause
        exit /b 1
    )

    echo.
    echo Installing Ollama silently from !TARGET_EXE!...
    start /wait "" "!TARGET_EXE!" /silent
    del /f /q "!TARGET_EXE!" >nul 2>&1
    timeout /t 5 >nul

    if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" (
        set "OLLAMA_EXE=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
    ) else if exist "C:\Program Files\Ollama\ollama.exe" (
        set "OLLAMA_EXE=C:\Program Files\Ollama\ollama.exe"
    )
)

if "!OLLAMA_EXE!"=="" (
    echo [ERROR] Ollama installation path could not be located.
    pause
    exit /b 1
)

echo [OK] Found Ollama at: "!OLLAMA_EXE!"
echo.

:: 3. Start Ollama service in background
echo [2/3] Starting Ollama local background service...
start "" "!OLLAMA_EXE!" serve
timeout /t 4 >nul

:: 4. Pull local model weights
echo.
echo [3/3] Pulling Local AI Model (qwen3.5:4b)...
echo This will download the neural network weights (~4.5 GB) for 100% offline use.
"!OLLAMA_EXE!" pull qwen3.5:4b

echo.
echo ======================================================================
echo [SUCCESS] Offline AI Engine (qwen3.5:4b) is ready for offline mode!
echo ======================================================================
timeout /t 5 >nul
