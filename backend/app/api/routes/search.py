"""Arama ve filtre uçları (İrem).

Hafta 2: anahtar kelime + filtre bazlı temel arama. Doğal dil sorgularını
(örn. "bu hafta sonu ucuz bir konser") bu filtrelere çeviren ayrıştırma
Hafta 3-4'te bu endpoint'in üzerine eklenecek.
"""
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Event
from app.schemas import EventSummaryOut, PagedEnvelope, PageMeta

router = APIRouter(tags=["search"])


@router.get("/search", response_model=PagedEnvelope[list[EventSummaryOut]])
def search_events(
    q: str | None = Query(None, min_length=1, max_length=200),
    category_id: int | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    price_min: Decimal | None = Query(None, ge=0),
    price_max: Decimal | None = Query(None, ge=0),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    stmt = select(Event)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(Event.title.ilike(like) | Event.description.ilike(like))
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
    return PagedEnvelope(
        data=[EventSummaryOut.model_validate(e) for e in events],
        meta=PageMeta(total=total, page=page, limit=limit),
    )
