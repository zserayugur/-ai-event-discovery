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
from datetime import datetime, timezone, timedelta

import requests
from bs4 import BeautifulSoup
from app.services.cankaya_event_service import find_cross_source_event
from app.database import SessionLocal, normalize_turkish
from app.models import Category, Event, Venue
from app.services.tag_service import enrich_event_tags

BASE_URL = "https://bilet.cankaya.bel.tr"
API_URL = f"{BASE_URL}/api/proxy/events"
HEADERS = {"User-Agent": "EventDiscoveryAcademicProject/1.0", "Accept": "application/json"}

TURKEY_TZ = timezone(timedelta(hours=3))


def parse_event_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if parsed.tzinfo is None:
        raise ValueError("Etkinlik saat dilimi belirtilmemiş.")

    return parsed.astimezone(TURKEY_TZ).replace(tzinfo=None)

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
    from app.services.category_service import get_or_create_category as shared_category
    return shared_category(db, name)



def get_or_create_venue(db, name: str, city: str) -> int:
    name = name.strip()
    city = city.strip()

    normalized_name = normalize_turkish(name)
    normalized_city = normalize_turkish(city)

    venues = db.query(Venue).order_by(Venue.id).all()

    for venue in venues:
        if (
            normalize_turkish((venue.name or "").strip()) == normalized_name
            and normalize_turkish((venue.city or "").strip()) == normalized_city
        ):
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

    start_date = parse_event_datetime(date_str)

    end_date_str = item.get("endDate")
    end_date = (
        parse_event_datetime(end_date_str)
        if end_date_str
        else start_date
    )

    now = datetime.now(TURKEY_TZ).replace(tzinfo=None)

    if end_date < start_date:
        return "atlandi"

    if end_date < now:
        return "atlandi"

    slug = (item.get("slug") or "").strip()

    if not slug:
        return "atlandi"

    source_url = f"{BASE_URL}/events/{slug}"
    is_free = bool(item.get("isFree"))
    price = 0 if is_free else item.get("basePrice")

    total_seats = item.get("totalSeats")
    available_seats = item.get("availableSeats")

    seat_status_known = (
        type(total_seats) is int
        and type(available_seats) is int
        and total_seats > 0
        and 0 <= available_seats <= total_seats
    )

    sold_out = seat_status_known and available_seats == 0

    existing = db.query(Event).filter(Event.source_url == source_url).first()


    promoted_from_html = False

    if existing is None:
        venue_data = item.get("venue") or {}

        existing = find_cross_source_event(
            db=db,
            title=name,
            start_date=start_date,
            venue_name=venue_data.get("name"),
            city=venue_data.get("city") or "Ankara",
            source_url=source_url,
        )

        promoted_from_html = existing is not None



    if existing:
        changed = False

        if promoted_from_html:
            existing.source_url = source_url
            existing.source = "Çankaya Belediyesi"
            changed = True

        description = strip_html(item.get("description"))

        if description and not (existing.description or "").strip():
            existing.description = description
            changed = True

        image_url = item.get("imageUrl")

        if image_url and image_url.startswith("/"):
            image_url = BASE_URL + image_url

        if (
            isinstance(image_url, str)
            and image_url.lower().startswith(("https://", "http://"))
            and not (existing.image_url or "").strip()
        ):
            existing.image_url = image_url
            changed = True



        if existing.start_date != start_date:
            existing.start_date = start_date
            changed = True

        if existing.end_date != end_date:
            existing.end_date = end_date
            changed = True

        if seat_status_known:
            if existing.total_seats != total_seats:
                existing.total_seats = total_seats
                changed = True

            if existing.available_seats != available_seats:
                existing.available_seats = available_seats
                changed = True

            if existing.sold_out != sold_out:
                existing.sold_out = sold_out
                changed = True

        sold_out = existing.sold_out

        target_price = None if sold_out else price

        if existing.price != target_price:
            if sold_out or price is not None:
                existing.price = target_price
                changed = True

        if enrich_event_tags(db, existing):
            changed = True

        if changed:
            db.commit()
            return "guncellendi"

        return "zaten_kayitli"



    venue_data = item.get("venue") or {}
    category_name = (item.get("eventCategory") or {}).get("name") or "Diğer"
    category_id = get_or_create_category(db, category_name)
    venue_id = get_or_create_venue(db, venue_data.get("name") or "Bilinmeyen Mekan", venue_data.get("city") or "Ankara")

    image_url = item.get("imageUrl")
    if image_url and image_url.startswith("/"):
        image_url = BASE_URL + image_url

    new_event = Event(
        title=name,
        description=strip_html(item.get("description")),
        category_id=category_id,
        venue_id=venue_id,
        start_date=start_date,
        end_date=end_date,
        price=None if sold_out else price,
        sold_out=sold_out,
        total_seats=total_seats if seat_status_known else None,
        available_seats=available_seats if seat_status_known else None,
        source="Çankaya Belediyesi",
        source_url=source_url,
        image_url=image_url,
    )
    db.add(new_event)
    enrich_event_tags(db, new_event)
    db.commit()
    return "eklendi"



def main():
    db = SessionLocal()

    stats = {
        "eklendi": 0,
        "guncellendi": 0,
        "zaten_kayitli": 0,
        "atlandi": 0,
        "basarisiz": 0,
    }

    page = 1

    try:
        while True:
            data = fetch_page(page)
            items = data.get("data") or []

            if not items:
                break

            for item in items:
                try:
                    result = save_event(db, item)
                    stats[result] += 1

                    print(result, "-", item.get("name"))

                except Exception as error:
                    db.rollback()
                    stats["basarisiz"] += 1

                    print(
                        "HATA:",
                        item.get("name"),
                        type(error).__name__,
                        str(error),
                    )

            meta = data.get("meta") or {}

            if page >= meta.get("totalPages", page):
                break

            page += 1
            time.sleep(1)

        print("\n=== CANKAYA API SUMMARY ===")

        for key, value in stats.items():
            print(f"{key}: {value}")

        if stats["basarisiz"] > 0:
            raise RuntimeError(
                "Cankaya API scraper finished with errors."
            )

    finally:
        db.close()


if __name__ == "__main__":
    main()
