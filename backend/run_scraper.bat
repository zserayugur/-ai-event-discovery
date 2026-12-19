
@echo off
setlocal

chcp 65001 > nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUNBUFFERED=1"

cd /d "%~dp0"

set "PYTHON=%~dp0.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo Python virtual environment not found.
    exit /b 1
)

if not exist "logs" mkdir logs

for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "STAMP=%%i"

set "LOG=logs\update_%STAMP%.log"
set "FAILED=0"

echo ===== UPDATE STARTED %date% %time% ===== > "%LOG%"

call :run "Biletix" app.scrapers.biletix_scraper
call :run "Opera" app.scrapers.opera_scraper
call :run "CSO" app.scrapers.cso_scraper
call :run "Cankaya" app.scrapers.cankaya_scraper
call :run "Geocode" scripts.geocode_venues

echo ===== UPDATE FINISHED %date% %time% ===== >> "%LOG%"

echo Log: %LOG%

if "%FAILED%"=="1" (
    echo Update completed with errors.
    endlocal & exit /b 1
)

echo All modules completed successfully.
endlocal & exit /b 0

:run
echo ===== %~1 STARTED ===== >> "%LOG%"
"%PYTHON%" -m %~2 >> "%LOG%" 2>&1

if errorlevel 1 (
    echo ===== %~1 FAILED ===== >> "%LOG%"
    set "FAILED=1"
) else (
    echo ===== %~1 COMPLETED ===== >> "%LOG%"
)

exit /b 0
