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
from datetime import datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from app.core.timeutil import now_local, to_local
from app.database import get_db, normalize_turkish
from app.models import Category, Event
from app.schemas import EventSummaryOut, ParsedFiltersOut, SearchEnvelope, SearchMeta
from app.models.tag import Tag, event_tags
from app.services.ai_tags import query_age, query_tags
from app.services.embeddings import get_index
from app.services.query_context import parse_context, venues_in_district
from app.services.query_parser import parse_query

router = APIRouter(tags=["search"])

# Anlamsal eşleşme eşikleri (kosinüs benzerliği). Model ve TF-IDF ölçekleri farklı.
SEMANTIC_MIN = {"model": 0.4, "tfidf": 0.15}
SEMANTIC_WINDOW = 0.08      # en iyi eşleşmeden en fazla bu kadar uzak olanlar alınır
SEMANTIC_MAX_EXTRA = 15     # kelimesi geçmeyen, yalnızca anlamca eşleşen en fazla kaç sonuç
KEYWORD_BONUS = 0.5         # kelimesi aynen geçen etkinlik her zaman üstte
TAG_BONUS = 0.5             # sorgudan çıkan etiketi (ör. "çocuklarla" → Çocuk) taşıyan etkinlik de üstte
TAG_EXTRA = 0.05            # sorgunun birden çok etiketini taşıyan biraz daha üstte


@router.get("/search", response_model=SearchEnvelope)
def search_events(
    q: str | None = Query(None, min_length=1, max_length=200),
    category_id: int | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    price_min: Decimal | None = Query(None, ge=0),
    price_max: Decimal | None = Query(None, ge=0),
    active_only: bool = False,
    include_past: bool = False,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    # İstemci "...Z" (UTC) gönderebilir; veritabanı Ankara saatiyle karşılaştırır.
    date_from, date_to = to_local(date_from), to_local(date_to)
    keyword_text = q
    parsed_out = None
    category_ids = [category_id] if category_id is not None else []
    # Saat ("bu akşam", "hafta içi") ve ilçe ("Çankaya'da") önce çıkarılır; kalan metin
    # İrem'in ayrıştırıcısına gider (yoksa "hafta içi" "bu hafta" diye okunurdu).
    ctx = parse_context(q) if q else None

    if q and ctx.remaining_text is None:
        keyword_text = None
        parsed_out = ParsedFiltersOut(
            category_id=None, date_from=None, date_to=None, price_min=None, price_max=None, keywords=None,
        )
    elif q:
        category_map = {c.name: c.id for c in db.scalars(select(Category))}
        parsed = parse_query(ctx.remaining_text, now_local(), category_map)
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
    if ctx is not None and parsed_out is not None:
        parsed_out.time_of_day = ctx.time_label
        parsed_out.weekdays_only = ctx.weekdays_only
        parsed_out.district = ctx.district_name
        if ctx.tonight and date_from is None and date_to is None:
            today = now_local().replace(hour=0, minute=0, second=0, microsecond=0)
            date_from, date_to = today, today + timedelta(days=1) - timedelta(microseconds=1)
            parsed_out.date_from, parsed_out.date_to = date_from, date_to

    stmt = select(Event)
    if active_only or (not include_past and date_from is None and date_to is None):
        # Tarih filtresi verilmediyse (ne active_only ne açık date_from/date_to)
        # bitmiş etkinlikler listeye sızmasın (ör. "hamlet" araması geçmiş bir
        # Hamlet seansını da getiriyordu). Çok günlük, hâlâ devam eden etkinlikler
        # (end_date gelecekte) başlangıcı geçmiş olsa da listede kalır — active_only
        # ile aynı tanım.
        now = now_local()
        stmt = stmt.where((Event.end_date >= now) | (Event.end_date.is_(None) & (Event.start_date >= now)))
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
    if ctx is not None and ctx.hours is not None:
        start_hour, end_hour = ctx.hours
        stmt = stmt.where(extract("hour", Event.start_date).between(start_hour, end_hour - 1))
    if ctx is not None and ctx.weekdays_only:
        stmt = stmt.where(extract("dow", Event.start_date).between(1, 5))   # 0 = pazar
    if ctx is not None and ctx.district_id is not None:
        stmt = stmt.where(Event.venue_id.in_(venues_in_district(db, ctx.district_id)))

    # "5 yaşındaki çocuğum için": yaş aralığı yazılı ve uymayan etkinlikler elenir,
    # aralığı uyanlar öne alınır; yaş bilgisi olmayanlar (çoğunluk) elenmez.
    age = query_age(q) if q else None
    if age is not None:
        stmt = stmt.where(
            (Event.min_age.is_(None) | (Event.min_age <= age)) & (Event.max_age.is_(None) | (Event.max_age >= age))
        )

    meta_extra = {}
    if keyword_text:
        tag_names = query_tags(q or keyword_text)
        index = get_index(db)
        if index is not None:
            events, total = _semantic_page(db, stmt, keyword_text, index, page, limit, tag_names, age)
            return SearchEnvelope(
                data=[EventSummaryOut.model_validate(e) for e in events],
                meta=SearchMeta(total=total, page=page, limit=limit, parsed_filters=parsed_out, ranking="semantic"),
            )
        clause = _keyword_clause(db, keyword_text)
        if tag_names:
            clause = clause | Event.tags.any(Tag.name.in_(tag_names))
        if age is not None:
            clause = clause | Event.min_age.is_not(None)
        stmt = stmt.where(clause)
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


def _tag_hits(db: Session, tag_names: list[str]) -> dict[int, int]:
    """Etkinlik -> sorgudaki etiketlerden kaçını taşıdığı."""
    if not tag_names:
        return {}
    rows = db.execute(
        select(event_tags.c.event_id).join(Tag, Tag.id == event_tags.c.tag_id).where(Tag.name.in_(tag_names))
    )
    hits: dict[int, int] = {}
    for (eid,) in rows:
        hits[eid] = hits.get(eid, 0) + 1
    return hits


def _semantic_page(
    db: Session, stmt, text: str, index, page: int, limit: int, tag_names: list[str] = (), age: int | None = None
):
    """Filtrelere uyan etkinlikleri sorguya anlamca yakınlığa göre sıralar.

    Kelimesi geçen ve sorgudan çıkan etiketi taşıyan etkinlikler her zaman listede ve üstte;
    yalnızca anlamca yakın olanlar (eşik üstü, en fazla SEMANTIC_MAX_EXTRA) altlarına eklenir.
    """
    candidates = db.scalars(stmt).all()
    if not candidates:
        return [], 0
    keyword_ids = set(db.scalars(stmt.with_only_columns(Event.id).where(_keyword_clause(db, text))))
    tags = _tag_hits(db, list(tag_names))
    if age is not None:  # yaş aralığı yazılı ve uyan etkinlik (filtre zaten uymayanları eledi)
        for e in candidates:
            if e.min_age is not None:
                tags[e.id] = tags.get(e.id, 0) + 1
    sims = index.query_similarities(text)
    best = max((sims.get(e.id, 0.0) for e in candidates), default=0.0)
    threshold = max(SEMANTIC_MIN.get(index.backend, 0.5), best - SEMANTIC_WINDOW)

    keyword_hits, semantic_hits = [], []
    for e in candidates:
        sim = sims.get(e.id, 0.0)
        bonus = (KEYWORD_BONUS if e.id in keyword_ids else 0.0)
        if e.id in tags:
            bonus = max(bonus, TAG_BONUS) + TAG_EXTRA * tags[e.id]
        if bonus:
            keyword_hits.append((sim + bonus, e))
        elif sim >= threshold:
            semantic_hits.append((sim, e))
    semantic_hits.sort(key=lambda x: (-x[0], x[1].start_date))
    scored = keyword_hits + semantic_hits[:SEMANTIC_MAX_EXTRA]
    scored.sort(key=lambda x: (-x[0], x[1].start_date))
    start = (page - 1) * limit
    return [e for _, e in scored[start:start + limit]], len(scored)
