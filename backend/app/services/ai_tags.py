"""Akıllı etiketler ve sorgu → etiket eşlemesi (Seray).

Elifnaz'ın etiket yapısı (app/models/tag.py, app/services/tag_service.py) üzerine kurulur;
yeni tablo yoktur, aynı `tags` / `event_tags` tabloları kullanılır.

1. Kelime etiketleri: tag_service'in kelime listesi (Çocuk, Atölye, Caz, Stand-up...) bütün
   etkinliklere uygulanır. Eskiden yalnızca scraper yeni etkinlik eklerken çalışıyordu, bu
   yüzden veritabanındaki eski kayıtlar etiketsizdi.
2. Ruh hali etiketleri (yapay zeka): metinde kelime olarak geçmeyen "Eğlenceli", "Gece hayatı",
   "Aile" gibi nitelikler, sıfır örnekli sınıflandırmayla (zero-shot) atanır: her etiket için
   birkaç örnek cümle yazılır, dil modeli etkinliğin anlam vektörünü bu cümlelerle karşılaştırır,
   benzerlik eşiği geçerse etiket eklenir. Yalnızca dil modeli yüklüyken çalışır; TF-IDF yedeği
   bunun için yeterince iyi değil.
   "Romantik" için model güvenilir değildi (genel konserleri de romantik buluyordu); bu etiket
   açıklamada geçen aşk / sevgili / romantik kelimelerinden atanır.
3. Kaynak bilgisi: Biletix etkinlik adresindeki grup (`/tr/family-...`) aile ve çocuk
   etkinliklerini işaretler; bu, metinden tahminden daha güvenilirdir.
4. Yaş aralığı: açıklamada yazıyorsa ("Yaş Sınırı: 13+", "(5-7 Yaş)", "12 yaş ve üzeri")
   events.min_age / max_age sütunlarına yazılır. Yaklaşan etkinliklerin yalnızca ~%5'inde
   bu bilgi var; olmayanlar aramada elenmez.
5. Sorgu eşlemesi: aramadaki "çocuklarla", "sevgilimle", "gülmek istiyorum" gibi ifadeler
   etiketlere çevrilir; arama bu etiketleri taşıyan etkinlikleri en üste koyar.
"""
from __future__ import annotations

import logging
import re

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import normalize_turkish
from app.models import Event
from app.services.embeddings import EventIndex, get_index
from app.services.tag_service import assign_event_tags, enrich_event_tags, extract_event_tags

log = logging.getLogger(__name__)

# Sıfır örnekli etiketler: örnek cümleler ve eşik (çok dilli MiniLM, ham kosinüs).
# Eşikler gerçek veride (439 yaklaşan etkinlik) elle kontrol edilerek seçildi.
SEMANTIC_LABELS: dict[str, tuple[list[str], float]] = {
    "Eğlenceli": (
        [
            "Kahkaha dolu eğlenceli bir komedi",
            "Gülmekten kırıp geçiren stand-up gösterisi",
            "Neşeli ve eğlenceli bir gece",
        ],
        0.55,
    ),
    "Gece hayatı": (
        [
            "Gece kulübünde DJ performansı ve parti",
            "Dans edilecek hareketli bir parti gecesi",
            "Sabaha kadar eğlence, kulüp gecesi",
        ],
        0.55,
    ),
    "Aile": (
        [
            "Çocuklar için eğlenceli bir etkinlik",
            "Ailece gidilecek çocuk oyunu, minikler için",
            "4-10 yaş çocuk atölyesi",
        ],
        0.5,
    ),
}

# Kelime tabanlı ek etiketler (tag_service listesinde olmayanlar)
LEXICON_LABELS: dict[str, list[str]] = {
    "Romantik": ["romantik", "aşk", "aşkı", "aşkın", "aşka", "sevgili", "sevgililer", "aşık", "tutku", "tutkulu"],
}

# Sorgudaki ifade → aranacak etiketler. Kelime kökleri: "çocuk" "çocuklarla"yı da yakalar.
QUERY_TAGS: list[tuple[list[str], list[str]]] = [
    (["çocuk", "minik", "küçükler"], ["Çocuk", "Aile"]),
    (["aile", "ailece", "ailemle", "aileyle"], ["Aile", "Çocuk"]),
    (["romantik", "sevgili", "aşk", "baş başa", "randevu", "date"], ["Romantik"]),
    (["eğlenceli", "eğlence", "gülmek", "güleceğim", "komik", "kahkaha", "güldür"], ["Eğlenceli", "Komedi", "Stand-up"]),
    (["gece hayatı", "kulüp", "dans etmek", "parti"], ["Gece hayatı", "Parti", "DJ"]),
]


# Biletix adres grubu -> etiketler (ör. .../tr/family-cizmeli-kedi-01-02-2027-ankara)
SOURCE_URL_TAGS: dict[str, list[str]] = {"family": ["Aile", "Çocuk"]}
_BILETIX_GROUP = re.compile(r"biletix\.com/etkinlik/[^/]+/[^/]+/[^/]+/([a-z]+)-")

_AGE_PATTERNS = [
    # "(5-7 Yaş)", "8-12 yaş"
    (re.compile(r"(?<!\d)(\d{1,2})\s*[-–]\s*(\d{1,2})\s*yaş"), lambda m: (int(m[1]), int(m[2]))),
    # "Yaş Sınırı: 13+", "Yaş Sınırı 8+"
    (re.compile(r"yaş\s*sınırı\s*:?\s*(\d{1,2})\s*\+"), lambda m: (int(m[1]), None)),
    # "6+Yaş Sınırı", "6+ yaş"
    (re.compile(r"(?<!\d)(\d{1,2})\s*\+\s*yaş"), lambda m: (int(m[1]), None)),
    # "12 yaş ve üzeri", "8 yaş üstü"
    (re.compile(r"(?<!\d)(\d{1,2})\s*yaş\s*(?:ve\s*)?(?:üstü|üzeri)"), lambda m: (int(m[1]), None)),
]


def parse_age_range(text: str | None) -> tuple[int | None, int | None]:
    """Metindeki yaş aralığı: (alt, üst). Bulunamazsa (None, None)."""
    t = normalize_turkish(text or "")
    for pattern, build in _AGE_PATTERNS:
        m = pattern.search(t)
        if m:
            low, high = build(m)
            if high is not None and high < low:
                low, high = high, low
            if low <= 25:  # "50+" gibi yaş olmayan sayıları ele
                return low, high
    return None, None


def source_tags(source_url: str | None) -> list[str]:
    m = _BILETIX_GROUP.search(source_url or "")
    return SOURCE_URL_TAGS.get(m.group(1), []) if m else []


_QUERY_AGE = re.compile(r"(?<!\d)(\d{1,2})\s*yaş")


def query_age(query: str) -> int | None:
    """Sorgudaki yaş: "5 yaşındaki çocuğum için" -> 5."""
    m = _QUERY_AGE.search(normalize_turkish(query or ""))
    return int(m.group(1)) if m else None


def _lexicon_tags(text: str) -> list[str]:
    found = []
    for tag, words in LEXICON_LABELS.items():
        if any(re.search(r"(?<!\w)" + re.escape(normalize_turkish(w)) + r"(?!\w)", text) for w in words):
            found.append(tag)
    return found


def semantic_tags(index: EventIndex, event_ids: list[int]) -> dict[int, list[str]]:
    """Etkinlik -> sıfır örnekli sınıflandırmayla bulunan etiketler (yalnızca dil modeliyle)."""
    if index.backend != "model":
        return {}
    import numpy as np

    rows = [index.pos[e] for e in event_ids if e in index.pos]
    ids = [e for e in event_ids if e in index.pos]
    if not ids:
        return {}
    matrix = index.raw[rows]
    found: dict[int, list[str]] = {}
    for tag, (examples, threshold) in SEMANTIC_LABELS.items():
        sims = (matrix @ index.encoder.encode(examples).T).max(axis=1)
        for eid, s in zip(ids, np.asarray(sims)):
            if s >= threshold:
                found.setdefault(eid, []).append(tag)
    return found


def tag_all_events(db: Session) -> int:
    """Bütün etkinliklere kelime + ruh hali etiketlerini ekler (var olanları silmez). Değişen sayısını döner."""
    events = db.scalars(select(Event).options(selectinload(Event.tags), selectinload(Event.category))).all()
    index = get_index(db)
    smart = semantic_tags(index, [e.id for e in events]) if index is not None else {}
    changed = 0
    for e in events:
        text = normalize_turkish(f"{e.title or ''} {e.description or ''}")
        did = enrich_event_tags(db, e)
        extra = _lexicon_tags(text) + smart.get(e.id, []) + source_tags(e.source_url)
        did = assign_event_tags(db, e, extra) or did
        low, high = parse_age_range(f"{e.title or ''} {e.description or ''}")
        if (low, high) != (None, None) and (e.min_age, e.max_age) != (low, high):
            e.min_age, e.max_age = low, high
            did = True
            if high is not None and high <= 14:  # açıkça çocuklara yönelik aralık
                assign_event_tags(db, e, ["Çocuk"])
        changed += did
    db.commit()
    return changed


def query_tags(query: str) -> list[str]:
    """Arama metninden etiket adları: tag_service kelimeleri + ruh hali ifadeleri."""
    text = normalize_turkish(query or "")
    tags = set(extract_event_tags(query, None))
    for phrases, names in QUERY_TAGS:
        if any(re.search(r"(?<!\w)" + re.escape(normalize_turkish(p)), text) for p in phrases):
            tags.update(names)
    age = query_age(query)
    if age is not None and age < 13:
        tags.update(["Çocuk", "Aile"])
    return sorted(tags)
