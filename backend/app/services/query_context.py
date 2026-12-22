"""Doğal dil aramasında saat ve ilçe ifadeleri (Seray).

query_parser.py (İrem) gün aralığını, fiyatı ve kategoriyi çıkarır; bu modül eksik kalan
iki bağlamı ekler:

- Günün saati: "bu akşam", "gündüz", "sabah", "gece", "hafta içi". Etkinliğin başlangıç
  saatine göre süzülür. "bu akşam" / "bu gece" tarih verilmemişse bugünü de seçer.
- İlçe: "Çankaya'da", "Keçiören'deki", "yenimahalle". Mekanın koordinatı, ana sayfanın da
  kullandığı ilçe sınırlarıyla (frontend/js/ankara-districts.js) eşleştirilir. Koordinatı
  olmayan mekanlar ilçe aramasında çıkmaz.

Eşleşen ifadeler serbest metinden çıkarılır; geriye kalan metin (varsa) anlam aramasına gider.
"""
from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import normalize_turkish
from app.models import Venue

DISTRICTS_FILE = Path(__file__).resolve().parents[3] / "frontend" / "js" / "ankara-districts.js"

# (ifade kökleri, başlangıç saati aralığı [dahil, hariç), etiket)
TIME_WORDS: list[tuple[list[str], tuple[int, int], str]] = [
    (["sabah"], (6, 12), "sabah"),
    (["öğleden sonra", "öğlen", "öğle"], (12, 18), "öğleden sonra"),
    (["gündüz"], (9, 18), "gündüz"),
    (["akşamüstü", "akşam üstü"], (16, 20), "akşamüstü"),
    (["akşam"], (17, 24), "akşam"),
    (["gece"], (20, 24), "gece"),
]
WEEKDAY_WORDS = ["hafta içi", "haftaiçi"]
TONIGHT_WORDS = ["bu akşam", "bu gece"]


@dataclass
class QueryContext:
    hours: tuple[int, int] | None = None
    time_label: str | None = None
    weekdays_only: bool = False
    tonight: bool = False
    district_id: str | None = None
    district_name: str | None = None
    remaining_text: str | None = None
    matched: list[str] = field(default_factory=list)


def _phrase(word: str) -> re.Pattern:
    # kelime başında başlar, Türkçe ekleri kabul eder: "akşamı", "geceleri". "gecesi" (caz gecesi,
    # yılbaşı gecesi) etkinlik adıdır, saat değil.
    if word == "gece":
        return re.compile(r"(?<!\w)gece(?!si)(?:\w*)")
    return re.compile(r"(?<!\w)" + re.escape(normalize_turkish(word)) + r"(?:['’]?\w*)")


# İlçe adından sonra yalnızca yer ekleri: "çankaya'da", "keçiörendeki". "bala" → "balayı" eşleşmez.
_PLACE_SUFFIX = (
    r"(?:['’]?(?:daki|deki|taki|teki|da|de|ta|te|dan|den|tan|ten|nın|nin|nun|nün|ya|ye|a|e)"
    r"|\s+(?:daki|deki|da|de))?(?!\w)"   # "çankaya da konser"
)


def _district_phrase(name: str) -> re.Pattern:
    return re.compile(r"(?<!\w)" + re.escape(normalize_turkish(name)) + _PLACE_SUFFIX)


_districts_lock = threading.Lock()
_districts: list[tuple[str, str, list]] | None = None   # (id, ad, poligonlar)
_venue_district: dict[tuple, str | None] = {}


def _load_districts() -> list[tuple[str, str, list]]:
    global _districts
    with _districts_lock:
        if _districts is None:
            try:
                raw = DISTRICTS_FILE.read_text(encoding="utf-8")
                data = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
                _districts = [
                    (f["properties"]["id"], f["properties"]["name"],
                     f["geometry"]["coordinates"] if f["geometry"]["type"] == "MultiPolygon"
                     else [f["geometry"]["coordinates"]])
                    for f in data["features"]
                ]
            except (OSError, ValueError, KeyError):
                _districts = []
        return _districts


def _in_ring(lng: float, lat: float, ring: list) -> bool:
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat) and lng < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def district_of(lat: float | None, lng: float | None) -> str | None:
    try:
        lat, lng = float(lat), float(lng)
    except (TypeError, ValueError):
        return None
    for did, _, polygons in _load_districts():
        for polygon in polygons:
            if polygon and _in_ring(lng, lat, polygon[0]) and not any(_in_ring(lng, lat, h) for h in polygon[1:]):
                return did
    return None


def venues_in_district(db: Session, district_id: str) -> list[int]:
    # Önbellek koordinata göre: geocode betiği koordinatı sonradan güncelleyebilir.
    rows = db.execute(select(Venue.id, Venue.latitude, Venue.longitude)).all()
    found = []
    for vid, lat, lng in rows:
        key = (lat, lng)
        if key not in _venue_district:
            _venue_district[key] = district_of(lat, lng)
        if _venue_district[key] == district_id:
            found.append(vid)
    return found


def parse_context(text: str | None) -> QueryContext:
    ctx = QueryContext()
    t = normalize_turkish(text or "")
    if not t:
        return ctx

    def take(word: str, pattern: re.Pattern | None = None) -> bool:
        nonlocal t
        pattern = pattern or _phrase(word)
        if pattern.search(t):
            t = pattern.sub(" ", t, count=1)
            ctx.matched.append(word)
            return True
        return False

    for word in TONIGHT_WORDS:
        if _phrase(word).search(t):
            ctx.tonight = True
            break
    for word in WEEKDAY_WORDS:
        if take(word):
            ctx.weekdays_only = True
            break
    for words, hours, label in TIME_WORDS:
        if any(take(w) for w in words):
            ctx.hours, ctx.time_label = hours, label
            break
    for did, name, _ in _load_districts():
        if take(name, _district_phrase(name)):
            ctx.district_id, ctx.district_name = did, name
            break

    t = re.sub(r"(?<!\w)bu(?!\w)", " ", t) if ctx.tonight else t
    ctx.remaining_text = " ".join(t.split()) or None
    return ctx
