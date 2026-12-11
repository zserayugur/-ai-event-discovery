
@echo off
setlocal

REM Backend klasorune gec
cd /d "%~dp0"

REM Python yorumlayicisini belirle
if exist ".venv\Scripts\python.exe" (
    set "PYTHON=.venv\Scripts\python.exe"
) else (
    set "PYTHON=python"
)

REM Baslangicta hata yok
set "FAILED=0"

REM Biletix scraper
echo.
echo ===== BILETIX SCRAPER STARTED =====
"%PYTHON%" -m app.scrapers.biletix_scraper

if errorlevel 1 (
    echo BILETIX SCRAPER FAILED
    set "FAILED=1"
)

REM Cankaya Belediyesi scraper
echo.
echo ===== CANKAYA SCRAPER STARTED =====
"%PYTHON%" -m app.scrapers.cankaya_scraper

if errorlevel 1 (
    echo CANKAYA SCRAPER FAILED
    set "FAILED=1"
)

REM Sonucu bildir
echo.
if "%FAILED%"=="1" (
    echo ===== SCRAPER RUN FAILED =====
    endlocal & exit /b 1
)

echo ===== ALL SCRAPERS FINISHED SUCCESSFULLY =====
endlocal & exit /b 0
