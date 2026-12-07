
@echo off
setlocal

REM Scriptin bulundugu backend klasorune gec
cd /d "%~dp0"

REM Once backend icindeki sanal ortami dene
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m app.scrapers.biletix_scraper
) else (
    REM Sanal ortam yoksa PATH uzerindeki Python'u kullan
    python -m app.scrapers.biletix_scraper
)

endlocal
