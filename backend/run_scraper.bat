@echo off
setlocal

chcp 65001 > nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUNBUFFERED=1"

cd /d "%~dp0" || exit /b 1

set "PYTHON=%~dp0.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo Python virtual environment not found.
    exit /b 1
)

"%PYTHON%" -m app.scraper_runner

set "RESULT=%ERRORLEVEL%"
endlocal & exit /b %RESULT%
