"""Devlet Opera ve Balesi (Ankara) etkinliklerini çeker (İrem).

operabale.gov.tr'nin arka plandaki genel kullanıma açık JSON API'sini
kullanır (sayfa kaynağında görünmüyor; Next.js JS paketleri içinde bulundu):

    https://apimain.operabale.gov.tr/v1/web/temsil/program/listele?sehir=ANKARA&page=N

API fiyat ve hassas mekan koordinatı döndürmüyor; bunlar biletlerin satıldığı
biletinial.com'daki JSON-LD'den tamamlanıyor (bkz. app.scrapers.biletinial).
Kategori bilgisi API'de yok (hep null); başlığa göre basit bir sezgisel kural
kullanılıyor.

Kullanım:
    python -m app.scrapers.opera_scraper
"""
import time
from datetime import datetime, timedelta, timezone

import requests

from app.database import SessionLocal, normalize_turkish
from app.models import Category, Event, Venue
from app.services.tag_service import enrich_event_tags
from app.scrapers import biletinial

API_URL = "https://apimain.operabale.gov.tr/v1/web/temsil/program/listele"
HEADERS = {"User-Agent": "EventDiscoveryAcademicProject/1.0", "Accept": "application/json"}
TR_TZ = timezone(timedelta(hours=3))  # Türkiye (DST yok), API saatleri yerel

BALLET_TITLES = {
    "fındıkkıran", "kuğu gölü", "uyuyan güzel", "giselle", "don kişot",
    "romeo ve juliet", "coppelia", "bayadere",
}


def fetch_page(page: int, city: str = "ANKARA") -> dict:
    response = requests.get(
        API_URL, params={"sehir": city, "page": page}, headers=HEADERS, timeout=20
    )
    response.raise_for_status()
    return response.json()


def _tr_casefold(text: str) -> str:
    """Python'un casefold'u Türkçe İ/I harflerini doğru çevirmiyor
    ("FINDIKKIRAN".casefold() -> "findikkiran", "fındıkkıran" değil)."""
    return text.replace("İ", "i").replace("I", "ı").casefold()


def classify(title: str) -> str:
    t = _tr_casefold(title)
    if "konser" in t:
        return "Konser"
    if t in BALLET_TITLES or "bale" in t:
        return "Bale"
    return "Opera"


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


def save_event(db, item: dict) -> str:
    title = (item.get("eserAdi") or "").strip()
    if not title or not item.get("oyunTarihi"):
        return "atlandi"

    start_date = datetime.fromisoformat(item["oyunTarihi"]).replace(tzinfo=TR_TZ)
    if start_date < datetime.now(TR_TZ):
        return "atlandi"

    # "seoFullUrl" esere ait (tarihten bağımsız) genel bir bilet linki; aynı
    # eserin farklı tarihli gösterimlerini ayırt edebilmek için tarih/saat
    # bilgisini ekleyerek gösterime özel bir anahtar oluşturuyoruz.
    base_url = item.get("seoFullUrl") or f"https://www.operabale.gov.tr/program/{item.get('seoUrl')}"
    source_url = f"{base_url}#{item['oyunTarihi']}"

    offer = biletinial.fetch_offer(base_url, start_date) if base_url.startswith("https://biletinial.com") else None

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

    category_id = get_or_create_category(db, classify(title))
    venue_id = get_or_create_venue(db, (item.get("sahneAdi") or "Bilinmeyen Sahne").title(), "Ankara", offer)
    images = item.get("afisler") or []

    new_event = Event(
        title=title,
        description=(item.get("eserKonu") or "").strip() or None,
        category_id=category_id,
        venue_id=venue_id,
        start_date=start_date,
        end_date=start_date,
        price=offer.get("price") if offer else None,
        sold_out=bool(offer and offer.get("sold_out")),
        rating=offer.get("rating") if offer else None,
        rating_count=offer.get("rating_count") if offer else None,
        source="Devlet Opera ve Balesi",
        source_url=source_url,
        image_url=images[0] if images else None,
    )
    db.add(new_event)
    enrich_event_tags(db, new_event)
    db.commit()
    return "eklendi"


def main():
    db = SessionLocal()
    stats = {"eklendi": 0, "zaten_kayitli": 0, "atlandi": 0}

    page = 1
    while True:
        data = fetch_page(page)
        if not data.get("data"):
            break
        for item in data["data"]:
            try:
                result = save_event(db, item)
            except Exception as error:  # tek etkinlik hatasi tum taramayi durdurmasin
                db.rollback()
                print(f"  Hata ({item.get('eserAdi')}): {error}")
                result = "atlandi"
            stats[result] = stats.get(result, 0) + 1
            print(f"[{item.get('eserAdi')}] -> {result}")
            time.sleep(0.5)  # biletinial.com'a da istek atıldığı için nazik bir bekleme

        if page >= data.get("toplamSayfaSayisi", page):
            break
        page += 1
        time.sleep(1)

    print(f"\nTamamlandi: {stats}")
    db.close()


if __name__ == "__main__":
    main()
