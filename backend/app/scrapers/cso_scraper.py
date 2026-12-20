"""CSO Ada Ankara (Cumhurbaşkanlığı Senfoni Orkestrası salonu) etkinliklerini çeker (İrem).

csoadaankara.gov.tr/tr/Event sayfası düz (JS'siz) HTML olarak tüm yaklaşan
etkinlikleri tek sayfada listeliyor; sayfalama yok. Fiyat ve hassas mekan
koordinatı listede yok; biletlerin satıldığı biletinial.com'daki JSON-LD'den
tamamlanıyor (bkz. app.scrapers.biletinial).

Kullanım:
    python -m app.scrapers.cso_scraper
"""
import time
from datetime import datetime, timedelta, timezone

import requests
import urllib3
from bs4 import BeautifulSoup

from app.database import SessionLocal, normalize_turkish
from app.models import Category, Event, Venue
from app.services.tag_service import enrich_event_tags
from app.scrapers import biletinial

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

EVENTS_URL = "https://csoadaankara.gov.tr/tr/Event"
HEADERS = {"User-Agent": "EventDiscoveryAcademicProject/1.0"}
CATEGORY_NAME = "Konser"
TR_TZ = timezone(timedelta(hours=3))  # Türkiye (DST yok), sayfadaki saatler yerel

MONTHS = {
    "OCAK": 1, "ŞUBAT": 2, "MART": 3, "NİSAN": 4, "MAYIS": 5, "HAZİRAN": 6,
    "TEMMUZ": 7, "AĞUSTOS": 8, "EYLÜL": 9, "EKİM": 10, "KASIM": 11, "ARALIK": 12,
}


def fetch_events_page() -> str:
    # csoadaankara.gov.tr'nin TLS sertifika zinciri eksik; sertifika doğrulaması
    # kapatılıyor (yalnızca okuma amaçlı, genel kullanıma açık bir sayfa).
    response = requests.get(EVENTS_URL, headers=HEADERS, timeout=20, verify=False)
    response.raise_for_status()
    return response.text


def parse_date(item) -> datetime | None:
    spans = item.select(".event_date > span")
    if len(spans) < 3:
        return None
    month_name = spans[0].get_text(strip=True).upper()
    day = spans[1].get_text(strip=True)
    year = spans[2].get_text(strip=True)
    month = MONTHS.get(month_name)
    if month is None or not day.isdigit() or not year.isdigit():
        return None

    time_text = item.select_one(".time .session-badge")
    hour, minute = (time_text.get_text(strip=True).split(":") if time_text else ("12", "0"))

    return datetime(int(year), month, int(day), int(hour), int(minute), tzinfo=TR_TZ)


def parse_events(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for item in soup.select(".event_list_div"):
        title_el = item.select_one(".event_title_link h3")
        link_el = item.select_one(".event_title_link")
        if title_el is None or link_el is None:
            continue

        start_date = parse_date(item)
        if start_date is None:
            continue

        desc_el = item.select_one(".event_shortdetail")
        saloon_el = item.select_one(".saloon")
        img_el = item.select_one(".event_img img")
        buy_el = item.select_one(".buy")

        events.append({
            "title": title_el.get_text(strip=True),
            "description": desc_el.get_text(strip=True) if desc_el else None,
            "start_date": start_date,
            "saloon": saloon_el.get_text(strip=True).lstrip("- ").title() if saloon_el else "Ana Salon",
            "source_url": link_el.get("href"),
            "ticket_url": buy_el.get("href") if buy_el else None,
            "image_url": img_el.get("src") if img_el else None,
        })
    return events


def get_or_create_category(db, name: str) -> int:
    name = " ".join(name.split())
    normalized_name = normalize_turkish(name)

    category = next(
        (
            item
            for item in db.query(Category).order_by(Category.id).all()
            if normalize_turkish(" ".join(item.name.split()))
            == normalized_name
        ),
        None,
    )
    if category:
        return category.id
    category = Category(name=name)
    db.add(category)
    db.flush()
    return category.id


def get_or_create_venue(db, name: str, city: str, offer: dict | None = None) -> int:
    name = " ".join(name.split())
    city = " ".join(city.split())

    normalized_name = normalize_turkish(name)
    normalized_city = normalize_turkish(city)

    venue = next(
        (
            item
            for item in db.query(Venue).order_by(Venue.id).all()
            if normalize_turkish(" ".join((item.name or "").split()))
            == normalized_name
            and normalize_turkish(" ".join((item.city or "").split()))
            == normalized_city
        ),
        None,
    )
    if venue:
        if venue.latitude is None and offer and offer.get("latitude") is not None:
            venue.latitude, venue.longitude = str(offer["latitude"]), str(offer["longitude"])
            venue.address = venue.address or offer.get("address")
            db.commit()
        return venue.id

    venue = Venue(
        name=name,
        city=city,
        address=offer.get("address") if offer else None,
        latitude=str(offer["latitude"]) if offer and offer.get("latitude") is not None else None,
        longitude=str(offer["longitude"]) if offer and offer.get("longitude") is not None else None,
    )
    db.add(venue)
    db.flush()
    return venue.id


def save_event(db, item: dict, category_id: int) -> str:
    source_url = item["source_url"]
    if not source_url or item["start_date"] < datetime.now(TR_TZ):
        return "atlandi"

    # CSO her zaman biletinial.com kullanmıyor (bazı etkinlikler biletevo.com,
    # bubilet.com.tr gibi başka sitelerden satılıyor) — sadece biletinial
    # linklerinde deneyerek alakasız sitelere boşuna istek atmayı önlüyoruz.
    ticket_url = item.get("ticket_url") or ""
    offer = biletinial.fetch_offer(ticket_url, item["start_date"]) if ticket_url.startswith("https://biletinial.com") else None

    existing = db.query(Event).filter(Event.source_url == source_url).first()
    if existing:
        changed = False
        if offer and offer.get("sold_out"):
            # Her çalıştırmada yeniden uygulanır (tek seferlik bayrak değil):
            # tükenmiş bir etkinlikte fiyat hiçbir zaman 0/gerçek bir değer olarak kalmamalı.
            if not existing.sold_out or existing.price is not None:
                existing.sold_out = True
                existing.price = None
                changed = True
        elif existing.price is None and offer and offer.get("price") is not None:
            existing.price = offer["price"]
            changed = True
        if offer and offer.get("rating") is not None and existing.rating_count != offer.get("rating_count"):
            existing.rating, existing.rating_count = offer["rating"], offer["rating_count"]
            changed = True
        if changed:
            enrich_event_tags(db, existing)
            db.commit()
            return "fiyat_tamamlandi"
        if enrich_event_tags(db, existing):
            db.commit()
            return "etiket_guncellendi"

        return "zaten_kayitli"

    venue_id = get_or_create_venue(db, f"CSO Ada Ankara - {item['saloon']}", "Ankara", offer)

    new_event = Event(
        title=item["title"],
        description=item.get("description"),
        category_id=category_id,
        venue_id=venue_id,
        start_date=item["start_date"],
        end_date=item["start_date"],
        price=offer.get("price") if offer else None,
        sold_out=bool(offer and offer.get("sold_out")),
        rating=offer.get("rating") if offer else None,
        rating_count=offer.get("rating_count") if offer else None,
        source="CSO Ada Ankara",
        source_url=source_url,
        image_url=item.get("image_url"),
    )
    db.add(new_event)
    enrich_event_tags(db, new_event)
    db.commit()
    return "eklendi"


def main():
    db = SessionLocal()
    category_id = get_or_create_category(db, CATEGORY_NAME)
    db.commit()

    html = fetch_events_page()
    events = parse_events(html)
    print(f"{len(events)} etkinlik bulundu.")

    stats = {"eklendi": 0, "zaten_kayitli": 0, "atlandi": 0}
    for item in events:
        try:
            result = save_event(db, item, category_id)
        except Exception as error:
            db.rollback()
            print(f"  Hata ({item['title']}): {error}")
            result = "atlandi"
        stats[result] = stats.get(result, 0) + 1
        print(f"[{item['title']}] -> {result}")
        time.sleep(0.5)  # biletinial.com'a da istek atıldığı için nazik bir bekleme

    print(f"\nTamamlandi: {stats}")
    db.close()


if __name__ == "__main__":
    main()
