@echo off
setlocal
cd /d "%~dp0"

set "PYW=%~dp0.venv\Scripts\pythonw.exe"
if not exist "%PYW%" (
    where uv >nul 2>nul
    if errorlevel 1 (
        echo [GropPeek] uv not found. Install uv first: https://docs.astral.sh/uv/
        pause
        exit /b 1
    )
    echo [GropPeek] Setting up environment with uv sync...
    call uv sync
    if errorlevel 1 (
        echo [GropPeek] uv sync failed.
        pause
        exit /b 1
    )
)

start "" "%PYW%" -m grop_peek %*
exit /b 0
