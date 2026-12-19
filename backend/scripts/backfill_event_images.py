"""Görseli olmayan etkinliklerin görselini kaynak sayfasından tamamlar.

Biletix scraper'ı eskiden görseli kaydetmiyordu; bu betik görseli boş olan
Biletix etkinliklerinin sayfasını bir kez açıp JSON-LD'deki "image" alanını
image_url sütununa yazar. Yeni taramalar görseli zaten kaydediyor.

Kullanım (backend klasöründen):
    .venv/bin/python -m scripts.backfill_event_images            # yalnızca yaklaşan etkinlikler
    .venv/bin/python -m scripts.backfill_event_images --all      # geçmişler dahil
"""
import sys
import time
from datetime import datetime, timezone

import requests

from app.database import SessionLocal
from app.models import Event
from app.scrapers.biletix_scraper import get_event_image

DELAY_SECONDS = 1.0


def main(include_past: bool = False) -> None:
    db = SessionLocal()
    try:
        query = db.query(Event).filter(
            Event.source == "Biletix",
            (Event.image_url.is_(None)) | (Event.image_url == ""),
            Event.source_url.isnot(None),
        )
        if not include_past:
            query = query.filter(Event.start_date >= datetime.now(timezone.utc))
        events = query.order_by(Event.start_date.asc()).all()
        print(f"Görseli eksik {len(events)} etkinlik bulundu.")

        found = 0
        for index, event in enumerate(events, start=1):
            try:
                image_url = get_event_image(event.source_url)
            except (requests.RequestException, ValueError) as error:
                print(f"[{index}/{len(events)}] okunamadı: {event.title} ({error})")
                image_url = None
            if image_url:
                event.image_url = image_url
                db.commit()
                found += 1
                print(f"[{index}/{len(events)}] görsel eklendi: {event.title}")
            else:
                print(f"[{index}/{len(events)}] görsel yok: {event.title}")
            if index < len(events):
                time.sleep(DELAY_SECONDS)

        print(f"Bitti: {found}/{len(events)} etkinliğe görsel eklendi.")
    finally:
        db.close()


if __name__ == "__main__":
    main(include_past="--all" in sys.argv)
