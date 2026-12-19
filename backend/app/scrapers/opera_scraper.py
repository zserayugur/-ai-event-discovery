"""Devlet Opera ve Balesi (Ankara) etkinliklerini çeker (İrem).

operabale.gov.tr'nin arka plandaki genel kullanıma açık JSON API'sini
kullanır (sayfa kaynağında görünmüyor; Next.js JS paketleri içinde bulundu):

    https://apimain.operabale.gov.tr/v1/web/temsil/program/listele?sehir=ANKARA&page=N

API fiyat bilgisi döndürmüyor; biletler biletinial.com üzerinden satılıyor
("seoFullUrl"), bu yüzden `price` boş bırakılır. Kategori bilgisi API'de yok
(hep null); başlığa göre basit bir sezgisel kural kullanılıyor.

Kullanım:
    python -m app.scrapers.opera_scraper
"""
import time
from datetime import datetime, timezone

import requests
from sqlalchemy import func

from app.database import SessionLocal
from app.models import Category, Event, Venue

API_URL = "https://apimain.operabale.gov.tr/v1/web/temsil/program/listele"
HEADERS = {"User-Agent": "EventDiscoveryAcademicProject/1.0", "Accept": "application/json"}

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
    title = (item.get("eserAdi") or "").strip()
    if not title or not item.get("oyunTarihi"):
        return "atlandi"

    start_date = datetime.fromisoformat(item["oyunTarihi"]).replace(tzinfo=timezone.utc)
    if start_date < datetime.now(timezone.utc):
        return "atlandi"

    # "seoFullUrl" esere ait (tarihten bağımsız) genel bir bilet linki; aynı
    # eserin farklı tarihli gösterimlerini ayırt edebilmek için tarih/saat
    # bilgisini ekleyerek gösterime özel bir anahtar oluşturuyoruz.
    base_url = item.get("seoFullUrl") or f"https://www.operabale.gov.tr/program/{item.get('seoUrl')}"
    source_url = f"{base_url}#{item['oyunTarihi']}"

    existing = db.query(Event).filter(Event.source_url == source_url).first()
    if existing:
        return "zaten_kayitli"

    category_id = get_or_create_category(db, classify(title))
    venue_id = get_or_create_venue(db, (item.get("sahneAdi") or "Bilinmeyen Sahne").title(), "Ankara")
    images = item.get("afisler") or []

    db.add(Event(
        title=title,
        description=(item.get("eserKonu") or "").strip() or None,
        category_id=category_id,
        venue_id=venue_id,
        start_date=start_date,
        end_date=start_date,
        source="Devlet Opera ve Balesi",
        source_url=source_url,
        image_url=images[0] if images else None,
    ))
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

        if page >= data.get("toplamSayfaSayisi", page):
            break
        page += 1
        time.sleep(1)

    print(f"\nTamamlandi: {stats}")
    db.close()


if __name__ == "__main__":
    main()
