"""Çankaya Belediyesi (bilet.cankaya.bel.tr) etkinliklerini çeker (İrem).

Sitenin arayüzü sunucu tarafında (SSR akışıyla) karışık render ediliyor ama
arkasındaki gerçek API düz JSON döndürüyor (sayfa kaynağındaki Next.js JS
paketleri içinde "/api/proxy" olarak bulundu):

    https://bilet.cankaya.bel.tr/api/proxy/events?page=N&limit=M

Diğer kaynakların aksine burada `isFree` alanı açıkça var — "ücretsiz mi"
tahmin etmeye gerek yok. `availableSeats`/`totalSeats` tükenmiş etkinlikleri
de (seat_count=0) belirlemek için kullanılıyor.

Kullanım:
    python -m app.scrapers.cankaya_scraper
"""
import time
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup
from sqlalchemy import func

from app.database import SessionLocal
from app.models import Category, Event, Venue

BASE_URL = "https://bilet.cankaya.bel.tr"
API_URL = f"{BASE_URL}/api/proxy/events"
HEADERS = {"User-Agent": "EventDiscoveryAcademicProject/1.0", "Accept": "application/json"}


def fetch_page(page: int, limit: int = 20) -> dict:
    response = requests.get(API_URL, params={"page": page, "limit": limit}, headers=HEADERS, timeout=20)
    response.raise_for_status()
    return response.json()


def strip_html(html: str | None) -> str | None:
    if not html:
        return None
    text = BeautifulSoup(html, "html.parser").get_text(separator="\n").strip()
    return text or None


def get_or_create_category(db, name: str) -> int:
    category = db.query(Category).filter(func.lower(Category.name) == name.casefold()).first()
    if category:
        return category.id
    category = Category(name=name)
    db.add(category)
    db.flush()
    return category.id


def get_or_create_venue(db, name: str, city: str) -> int:
    venue = db.query(Venue).filter(
        func.lower(Venue.name) == name.casefold(), func.lower(Venue.city) == city.casefold()
    ).first()
    if venue:
        return venue.id
    venue = Venue(name=name, city=city)
    db.add(venue)
    db.flush()
    return venue.id


def save_event(db, item: dict) -> str:
    name = (item.get("name") or "").strip()
    date_str = item.get("date")
    if not name or not date_str:
        return "atlandi"

    start_date = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    if start_date < datetime.now(timezone.utc):
        return "atlandi"

    source_url = f"{BASE_URL}/events/{item.get('slug')}"
    is_free = bool(item.get("isFree"))
    price = 0 if is_free else item.get("basePrice")

    total_seats = item.get("totalSeats") or 0
    available_seats = item.get("availableSeats")
    sold_out = total_seats > 0 and available_seats == 0

    end_date_str = item.get("endDate")
    end_date = datetime.fromisoformat(end_date_str.replace("Z", "+00:00")) if end_date_str else start_date

    existing = db.query(Event).filter(Event.source_url == source_url).first()
    if existing:
        changed = False
        if sold_out and (not existing.sold_out or existing.price is not None):
            existing.sold_out = True
            existing.price = None
            changed = True
        elif not sold_out and existing.price is None and price is not None:
            existing.price = price
            changed = True
        if changed:
            db.commit()
            return "fiyat_tamamlandi"
        return "zaten_kayitli"

    venue_data = item.get("venue") or {}
    category_name = (item.get("eventCategory") or {}).get("name") or "Diğer"
    category_id = get_or_create_category(db, category_name)
    venue_id = get_or_create_venue(db, venue_data.get("name") or "Bilinmeyen Mekan", venue_data.get("city") or "Ankara")

    image_url = item.get("imageUrl")
    if image_url and image_url.startswith("/"):
        image_url = BASE_URL + image_url

    db.add(Event(
        title=name,
        description=strip_html(item.get("description")),
        category_id=category_id,
        venue_id=venue_id,
        start_date=start_date,
        end_date=end_date,
        price=None if sold_out else price,
        sold_out=sold_out,
        source="Çankaya Belediyesi",
        source_url=source_url,
        image_url=image_url,
    ))
    db.commit()
    return "eklendi"


def main():
    db = SessionLocal()
    stats = {"eklendi": 0, "zaten_kayitli": 0, "atlandi": 0}

    page = 1
    while True:
        data = fetch_page(page)
        items = data.get("data") or []
        if not items:
            break
        for item in items:
            try:
                result = save_event(db, item)
            except Exception as error:
                db.rollback()
                print(f"  Hata ({item.get('name')}): {error}")
                result = "atlandi"
            stats[result] = stats.get(result, 0) + 1
            print(f"[{item.get('name')}] -> {result}")

        meta = data.get("meta") or {}
        if page >= meta.get("totalPages", page):
            break
        page += 1
        time.sleep(1)

    print(f"\nTamamlandi: {stats}")
    db.close()


if __name__ == "__main__":
    main()
