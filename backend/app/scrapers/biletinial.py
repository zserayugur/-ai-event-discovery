"""biletinial.com etkinlik sayfalarından fiyat ve hassas mekan konumu çeker (İrem).

Devlet Opera ve Balesi ile CSO Ada Ankara'nın kendi siteleri fiyat ve tam
mekan koordinatı/adresi vermiyor; biletler biletinial.com üzerinden
satıldığından oradaki JSON-LD (`application/ld+json`) kullanılıyor. Bir
sayfada aynı eserin/mekanın birden fazla tarihli gösterimi listelenebiliyor;
bu yüzden aranan tarihe en yakın (30 dk toleranslı) kayıt seçiliyor.
"""
import json
import re
from datetime import datetime

import requests

HEADERS = {"User-Agent": "EventDiscoveryAcademicProject/1.0"}
_LD_JSON_RE = re.compile(r'application/ld\+json"[^>]*>(.*?)</script>', re.S)
_TOLERANCE_SECONDS = 30 * 60


def fetch_offer(url: str, target_date: datetime) -> dict | None:
    """`url`'deki JSON-LD'de `target_date`'e en yakın gösterimin fiyat/konum
    bilgisini döner (`price`, `latitude`, `longitude`, `address`); bulunamazsa
    veya sayfa erişilemezse None döner (çağıran taraf bunu normal kabul etmeli)."""
    try:
        response = requests.get(url, headers=HEADERS, timeout=20)
        response.raise_for_status()
    except requests.RequestException:
        return None

    match = _LD_JSON_RE.search(response.text)
    if not match:
        return None
    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError:
        return None

    for item in data if isinstance(data, list) else [data]:
        try:
            item_date = datetime.fromisoformat(item["startDate"])
        except (KeyError, ValueError, TypeError):
            continue
        if abs((item_date - target_date).total_seconds()) > _TOLERANCE_SECONDS:
            continue

        offers = item.get("offers") or {}
        place = item.get("location") or {}
        geo = place.get("geo") or {}
        address = (place.get("address") or {}).get("streetAddress")

        # Bilet tükendiğinde biletinial "price": 0 ile birlikte
        # "availability": SoldOut döndürüyor — bu durumda 0'ı gerçek bir
        # fiyat (yani "ücretsiz") gibi kaydetmiyoruz, fiyat bilinmiyor sayılır.
        sold_out = offers.get("availability") == "https://schema.org/SoldOut"
        price = None if sold_out else offers.get("price")

        return {
            "price": price,
            "sold_out": sold_out,
            "latitude": geo.get("latitude"),
            "longitude": geo.get("longitude"),
            "address": address,
        }
    return None
