"""Arama ve filtre uçları (İrem).

Hafta 2: anahtar kelime + filtre bazlı temel arama.
Hafta 4: `q` artık app.services.query_parser ile doğal dil sorgusu olarak da
okunur (örn. "bu hafta sonu ucuz bir konser"); çıkarılan filtreler açık
query parametreleriyle birleştirilir (açık parametre her zaman önceliklidir)
ve şeffaflık için `meta.parsed_filters` olarak döndürülür.
"""
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db, normalize_turkish
from app.models import Category, Event
from app.schemas import EventSummaryOut, ParsedFiltersOut, SearchEnvelope, SearchMeta
from app.services.query_parser import parse_query

router = APIRouter(tags=["search"])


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
    keyword_text = q
    parsed_out = None

    if q:
        category_map = {c.name: c.id for c in db.scalars(select(Category))}
        parsed = parse_query(
            normalize_turkish(q),
            datetime.now(timezone.utc),
            category_map
        )
        category_id = category_id if category_id is not None else parsed.category_id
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
        now = datetime.now()

        stmt = stmt.where(
            (Event.end_date >= now)
            | (
                Event.end_date.is_(None)
                & (Event.start_date >= now)
            )
        )

    if keyword_text and keyword_text.strip():
        keyword_text = keyword_text.strip()

        if db.get_bind().dialect.name == "sqlite":
            normalized_keyword = normalize_turkish(keyword_text)

            stmt = stmt.where(
                func.normalize_turkish(Event.title).contains(
                    normalized_keyword, autoescape=True
                )
                |
                func.normalize_turkish(Event.description).contains(
                    normalized_keyword, autoescape=True
                )
            )
        else:
            like = f"%{keyword_text}%"
            stmt = stmt.where(
                Event.title.ilike(like)
                | Event.description.ilike(like)
            )
    if category_id is not None:
        stmt = stmt.where(Event.category_id == category_id)
    if date_from is not None:
        stmt = stmt.where(Event.start_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(Event.start_date <= date_to)
    if price_min is not None:
        stmt = stmt.where(Event.price >= price_min)
    if price_max is not None:
        stmt = stmt.where(Event.price <= price_max)

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    events = db.scalars(
        stmt.order_by(Event.start_date).offset((page - 1) * limit).limit(limit)
    ).all()
    return SearchEnvelope(
        data=[EventSummaryOut.model_validate(e) for e in events],
        meta=SearchMeta(total=total, page=page, limit=limit, parsed_filters=parsed_out),
    )
