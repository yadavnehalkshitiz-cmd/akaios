@echo off
title Stop Aria Voice OS
color 0C
echo.
echo  ================================================
echo   SHUTTING DOWN ARIA VOICE OS...
echo  ================================================
echo.

:: 1. Stop Aria Backend (Port 8743)
echo  [*] Terminating AGI Core (Port 8743)...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8743 " 2^>nul') do (
    taskkill /PID %%a /F >nul 2>&1
    echo  [OK] Killed Core (PID %%a)
)

:: 2. Stop Neural Engine (VoxCPM)
echo  [*] Terminating Neural Voice Engine...
taskkill /IM voxcpm.exe /F >nul 2>&1
echo  [OK] Killed VoxCPM Daemon

:: 3. Optional: Stop Ollama (Not recommended if you use it for other apps)
:: echo  [*] Terminating Ollama...
:: taskkill /IM ollama.exe /F >nul 2>&1

echo.
echo  [DONE] Aria has been put to sleep.
timeout /t 3
