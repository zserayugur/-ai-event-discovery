#!/bin/bash
# Üç scraper'ı (Biletix, Devlet Opera ve Balesi, CSO Ada Ankara) ve mekan
# koordinat tamamlamayı sırayla çalıştırır. Günlük otomatik çalıştırma için
# bkz. launchd-scraper.plist (macOS) veya crontab (Linux).
#
# Elle çalıştırmak için: ./update_data.sh
cd "$(dirname "$0")"
source .venv/bin/activate

mkdir -p logs
LOG="logs/update_$(date +%Y%m%d_%H%M%S).log"

{
    echo "=== Güncelleme başladı: $(date) ==="

    echo "--- Biletix ---"
    python -m app.scrapers.biletix_scraper || echo "Biletix scraper hata verdi, devam ediliyor."

    echo "--- Devlet Opera ve Balesi ---"
    python -m app.scrapers.opera_scraper || echo "Opera scraper hata verdi, devam ediliyor."

    echo "--- CSO Ada Ankara ---"
    python -m app.scrapers.cso_scraper || echo "CSO scraper hata verdi, devam ediliyor."

    echo "--- Mekan koordinatları ---"
    python -m scripts.geocode_venues || echo "Geocode script'i hata verdi, devam ediliyor."

    echo "=== Güncelleme bitti: $(date) ==="
} >> "$LOG" 2>&1

echo "Log: $LOG"
