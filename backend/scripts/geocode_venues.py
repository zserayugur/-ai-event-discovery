"""Koordinatı olmayan mekanlara koordinat ekler (İrem) — harita görünümü için gerekli.

Scraper (app/scrapers/biletix_scraper.py) mekan adı ve şehrini kaydediyor ama
koordinat çekmiyor; bu script OpenStreetMap'in ücretsiz Nominatim servisiyle
(https://nominatim.org/release-docs/latest/api/Search/) mekan adını arayıp
koordinatı günceller. Ankara dışına düşen veya bulunamayan mekanlar koordinatsız
bırakılır — harita sayfası bu durumu zaten ayrı listeleyerek gösteriyor
(bkz. frontend/README.md).

Kullanım:
    python -m scripts.geocode_venues

Nominatim'in kullanım politikası gereği istekler arası en az 1 saniye beklenir
ve açıklayıcı bir User-Agent gönderilir
(bkz. https://operations.osmfoundation.org/policies/nominatim/).
"""
import time

import requests
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Venue

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
HEADERS = {"User-Agent": "EventDiscoveryAcademicProject/1.0 (Ankara etkinlik platformu)"}
# Ankara'nın kabaca etrafı (sol-üst, sağ-alt): sonuçları yanlış şehre
# düşmekten korumak için aramayı bu kutuyla sınırlıyoruz.
ANKARA_VIEWBOX = "32.4,40.2,33.3,39.6"
# Tam mekan adı bulunamazsa denenecek kısa ad: çok kısa/anlamsız kelimelerle
# (bağlaç vb.) yanlış eşleşme riskini azaltmak için en az 4 harfli olmalı.
_SKIP_WORDS = {"ve", "ile", "the", "el", "la", "bir", "ankara"}


def geocode(query: str) -> tuple[str, str] | None:
    response = requests.get(
        NOMINATIM_URL,
        params={
            "q": query,
            "format": "json",
            "limit": 1,
            "countrycodes": "tr",
            "viewbox": ANKARA_VIEWBOX,
            "bounded": 1,
        },
        headers=HEADERS,
        timeout=20,
    )
    response.raise_for_status()
    results = response.json()
    if not results:
        return None
    return results[0]["lat"], results[0]["lon"]


def _short_name(name: str) -> str | None:
    """Tam ad bulunamazsa denenecek kısa ad (ör. "Atakule Çim Teras" -> "Atakule").

    Birçok mekan OSM'de yalnızca bina/işletme adıyla kayıtlı, içindeki özel
    salon/teras adıyla değil. İlk kelime çok kısa veya bir bağlaçsa (yanlış
    eşleşme riski) kısa ad denenmez.
    """
    first_word = name.split()[0].strip(",-")
    if len(first_word) < 4 or first_word.casefold() in _SKIP_WORDS:
        return None
    return first_word


def main():
    db = SessionLocal()
    venues = db.scalars(select(Venue).where(Venue.latitude.is_(None))).all()
    print(f"{len(venues)} mekan icin koordinat aranacak.")

    found = 0
    for i, venue in enumerate(venues, start=1):
        try:
            coords = geocode(f"{venue.name}, {venue.city}, Türkiye")
            attempted_name = venue.name
            if coords is None:
                short_name = _short_name(venue.name)
                if short_name:
                    time.sleep(1)
                    coords = geocode(f"{short_name}, {venue.city}, Türkiye")
                    attempted_name = short_name

            if coords:
                venue.latitude, venue.longitude = coords
                found += 1
                print(f"[{i}/{len(venues)}] {venue.name} ('{attempted_name}' ile) -> {coords}")
            else:
                print(f"[{i}/{len(venues)}] {venue.name} -> bulunamadi")
        except requests.RequestException as error:
            print(f"[{i}/{len(venues)}] {venue.name} -> hata: {error}")

        db.commit()
        time.sleep(1)  # Nominatim kullanim politikasi: saniyede en fazla 1 istek

    print(f"Tamamlandi: {found}/{len(venues)} mekana koordinat eklendi.")
    db.close()


if __name__ == "__main__":
    main()
