@echo off
title Aria Voice OS - Neural AGI Core
color 0B

:: Set Version
set ARIA_VERSION=2.5.3
set DEFAULT_MODEL=llama3.2:latest
set PORT=8743

echo.
echo  ================================================
echo   ARIA VOICE OS - NEURAL CORE v%ARIA_VERSION%
echo  ================================================
echo.

:: Change to script directory
cd /d "%~dp0"

:: 1. PROCESS CLEANUP
echo  [*] Cleaning up stale processes...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":%PORT% " 2^>nul') do (
    taskkill /PID %%a /F >nul 2>&1
)
taskkill /IM voxcpm.exe /F >nul 2>&1

:: Engine Fallbacks
set WGPU_BACKEND=Vulkan
set WGPU_POWER_PREF=Low
set WGPU_FORCE_FALLBACK_ADAPTER=1
set RUST_BACKTRACE=1
set VOXCPM_USE_CPU=1


:: 2. PYTHON DISCOVERY
echo  [*] Locating Python environment...
set PYTHON_CMD=python
where %PYTHON_CMD% >nul 2>&1 || (
    set PYTHON_CMD=py
    where %PYTHON_CMD% >nul 2>&1 || (
        echo  [!] ERROR: Python not found. Please install Python 3.10+.
        pause
        exit /b
    )
)

:: Install critical dependencies
echo  [*] Validating dependencies...
%PYTHON_CMD% -m pip install motor python-telegram-bot fastapi uvicorn[standard] httpx psutil pydantic pyautogui pygetwindow pycaw comtypes -q

:: 3. OLLAMA AGENT
echo  [*] Checking Ollama...
curl -s http://localhost:11434/api/tags >nul 2>&1 || (
    echo  [*] Waking up Ollama...
    start /B "" ollama serve
    timeout /t 5 /nobreak >nul
)

:: 4. FRONTEND SYNC
echo  [*] Checking Interface...
if not exist "frontend\dist\index.html" (
    echo  [!] Production assets missing. 
    echo  [*] Checking Node.js...
    where npm >nul 2>&1 || (
        echo  [!] WARNING: Node.js/NPM not found. Cannot build frontend.
        echo  [*] Falling back to Legacy Interface...
    ) && (
        if not exist "frontend\node_modules" (
            echo  [*] Installing packages...
            cd frontend && call npm install -q && cd ..
        )
        echo  [*] Building Aria Interface...
        cd frontend && call npx vite build && cd ..
    )
)

:: 5. LAUNCH CORE
echo  [*] Launching AGI Core...
echo.
echo  [SYSTEM] DASHBOARD: http://127.0.0.1:%PORT%
echo.

:: Launch in a separate window with visible output
start "Aria AGI Core" /D "%~dp0" cmd /c "title Aria AGI Core && %PYTHON_CMD% -m uvicorn assistant_app:app --host 127.0.0.1 --port %PORT% --log-level info && pause"

:: 6. RELIABLE WAIT
echo  [*] Waiting for Aria to wake up...
set /a "counter=0"
:wait_loop
set /a "counter+=1"
if %counter% gtr 30 (
    echo.
    echo  [!] Timeout reached. Forcing browser launch...
    goto launch_browser
)

ping 127.0.0.1 -n 2 >nul
netstat -ano | findstr "0.0.0.0:%PORT%" >nul 2>&1 || netstat -ano | findstr "127.0.0.1:%PORT%" >nul 2>&1
if %errorlevel% neq 0 (
    echo  [.] Waiting... (%counter%s)
    goto wait_loop
)

:launch_browser
echo.
echo  [OK] Aria is online. Opening dashboard...
timeout /t 2 /nobreak >nul
start http://127.0.0.1:%PORT%

echo.
echo  ================================================
echo   ARIA VOICE OS IS ACTIVE
echo  ================================================
echo.
pause
