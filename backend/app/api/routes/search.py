"""Arama ve filtre uçları (İrem).

Hafta 2: anahtar kelime + filtre bazlı temel arama.
Hafta 4: `q` artık app.services.query_parser ile doğal dil sorgusu olarak da
okunur (örn. "bu hafta sonu ucuz bir konser"); çıkarılan filtreler açık
query parametreleriyle birleştirilir (açık parametre her zaman önceliklidir)
ve şeffaflık için `meta.parsed_filters` olarak döndürülür.

Anlamsal arama (yapay zeka katmanı, app/services/embeddings.py): filtrelerden
sonra kalan serbest metin (ör. "romantik bir akşam") dil modeliyle vektöre
çevrilir ve etkinliklerin anlam vektörleriyle karşılaştırılır. Kelimesi geçen
etkinlikler (eski LIKE araması) yine bulunur ve öne alınır; kelimesi geçmeyen
ama anlamca yeterince yakın etkinlikler de sonuca eklenir. Sonuçlar bu durumda
tarihe değil alakaya göre sıralanır (`meta.ranking = "semantic"`). Anlam
katmanı kapalıysa eski anahtar kelime araması çalışır (`"keyword"`).
"""
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.timeutil import now_local, to_local
from app.database import get_db, normalize_turkish
from app.models import Category, Event
from app.schemas import EventSummaryOut, ParsedFiltersOut, SearchEnvelope, SearchMeta
from app.services.embeddings import get_index
from app.services.query_parser import parse_query

router = APIRouter(tags=["search"])

# Anlamsal eşleşme eşikleri (kosinüs benzerliği). Model ve TF-IDF ölçekleri farklı.
SEMANTIC_MIN = {"model": 0.4, "tfidf": 0.15}
SEMANTIC_WINDOW = 0.08      # en iyi eşleşmeden en fazla bu kadar uzak olanlar alınır
SEMANTIC_MAX_EXTRA = 15     # kelimesi geçmeyen, yalnızca anlamca eşleşen en fazla kaç sonuç
KEYWORD_BONUS = 0.5         # kelimesi aynen geçen etkinlik her zaman üstte


@router.get("/search", response_model=SearchEnvelope)
def search_events(
    q: str | None = Query(None, min_length=1, max_length=200),
    category_id: int | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    price_min: Decimal | None = Query(None, ge=0),
    price_max: Decimal | None = Query(None, ge=0),
    active_only: bool = False,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    # İstemci "...Z" (UTC) gönderebilir; veritabanı Ankara saatiyle karşılaştırır.
    date_from, date_to = to_local(date_from), to_local(date_to)
    keyword_text = q
    parsed_out = None
    category_ids = [category_id] if category_id is not None else []

    if q:
        category_map = {c.name: c.id for c in db.scalars(select(Category))}
        parsed = parse_query(normalize_turkish(q), now_local(), category_map)
        if category_id is None:
            category_ids = parsed.category_ids
        date_from = date_from if date_from is not None else parsed.date_from
        date_to = date_to if date_to is not None else parsed.date_to
        price_min = price_min if price_min is not None else parsed.price_min
        price_max = price_max if price_max is not None else parsed.price_max
        keyword_text = parsed.keywords
        parsed_out = ParsedFiltersOut(
            category_id=parsed.category_id,
            date_from=parsed.date_from,
            date_to=parsed.date_to,
            price_min=parsed.price_min,
            price_max=parsed.price_max,
            keywords=parsed.keywords,
        )

    stmt = select(Event)
    if active_only:
        now = now_local()
        stmt = stmt.where(
            (Event.end_date >= now)
            | (Event.end_date.is_(None) & (Event.start_date >= now))
        )
    if keyword_text:
        keyword_text = keyword_text.strip() or None
    if category_ids:
        stmt = stmt.where(Event.category_id.in_(category_ids))
    if date_from is not None:
        stmt = stmt.where(Event.start_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(Event.start_date <= date_to)
    if price_min is not None:
        stmt = stmt.where(Event.price >= price_min)
    if price_max is not None:
        stmt = stmt.where(Event.price <= price_max)

    meta_extra = {}
    if keyword_text:
        index = get_index(db)
        if index is not None:
            events, total = _semantic_page(db, stmt, keyword_text, index, page, limit)
            return SearchEnvelope(
                data=[EventSummaryOut.model_validate(e) for e in events],
                meta=SearchMeta(total=total, page=page, limit=limit, parsed_filters=parsed_out, ranking="semantic"),
            )
        stmt = stmt.where(_keyword_clause(db, keyword_text))
        meta_extra["ranking"] = "keyword"

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    events = db.scalars(
        stmt.order_by(Event.start_date).offset((page - 1) * limit).limit(limit)
    ).all()
    return SearchEnvelope(
        data=[EventSummaryOut.model_validate(e) for e in events],
        meta=SearchMeta(total=total, page=page, limit=limit, parsed_filters=parsed_out, **meta_extra),
    )


def _keyword_clause(db: Session, text: str):
    """Kelime eşleşmesi. SQLite'ta Türkçe harfler normalize edilerek (İ/ı, I/i) aranır."""
    if db.get_bind().dialect.name == "sqlite":
        normalized = normalize_turkish(text)
        return func.normalize_turkish(Event.title).contains(normalized, autoescape=True) | func.normalize_turkish(
            Event.description
        ).contains(normalized, autoescape=True)
    like = f"%{text}%"
    return Event.title.ilike(like) | Event.description.ilike(like)


def _semantic_page(db: Session, stmt, text: str, index, page: int, limit: int):
    """Filtrelere uyan etkinlikleri sorguya anlamca yakınlığa göre sıralar."""
    candidates = db.scalars(stmt).all()
    if not candidates:
        return [], 0
    keyword_ids = set(db.scalars(stmt.with_only_columns(Event.id).where(_keyword_clause(db, text))))
    sims = index.query_similarities(text)
    best = max((sims.get(e.id, 0.0) for e in candidates), default=0.0)
    threshold = max(SEMANTIC_MIN.get(index.backend, 0.5), best - SEMANTIC_WINDOW)

    keyword_hits, semantic_hits = [], []
    for e in candidates:
        sim = sims.get(e.id, 0.0)
        if e.id in keyword_ids:
            keyword_hits.append((sim + KEYWORD_BONUS, e))
        elif sim >= threshold:
            semantic_hits.append((sim, e))
    semantic_hits.sort(key=lambda x: (-x[0], x[1].start_date))
    scored = keyword_hits + semantic_hits[:SEMANTIC_MAX_EXTRA]
    scored.sort(key=lambda x: (-x[0], x[1].start_date))
    start = (page - 1) * limit
    return [e for _, e in scored[start:start + limit]], len(scored)
