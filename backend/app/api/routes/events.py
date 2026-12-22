from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func
from app.schemas import EventCreate, EventUpdate, EventResponse
from app.database import get_db, normalize_turkish
from app.models import Event, Venue
from app.api.deps import require_admin
from app.core.timeutil import now_local
from app.services.tag_service import enrich_event_tags
router = APIRouter(prefix="/events", tags=["Events"])


def _coord(value):
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _venue_out(venue):
    """Liste ve detayda aynı mekan bilgisi (harita sayfasındaki hızlı bakışla aynı alanlar)."""
    if venue is None:
        return None
    return {
        "id": venue.id,
        "name": venue.name,
        "city": venue.city,
        "address": venue.address,
        "latitude": _coord(venue.latitude),
        "longitude": _coord(venue.longitude),
    }


@router.get("")
def get_events(
    search: str | None = None,
    category: str | None = None,
    city: str | None = None,
    include_past: bool = False,
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db)
):


    now = now_local()

    query = db.query(Event).filter(
        Event.venue.has(Venue.city.ilike("Ankara")),
        ~func.lower(
            func.trim(func.coalesce(Event.source, ""))
        ).in_(["demo", "sentetik"]),
        or_(
            Event.source_url.is_(None),
            ~Event.source_url.ilike("%example.com%"),
        ),
        or_(
            func.lower(func.trim(Event.source)) == "manual",
            and_(
                Event.source_url.is_not(None),
                func.trim(Event.source_url) != "",
            ),
        ),
    )


    if search and search.strip():
        normalized_search = normalize_turkish(search.strip())

        if db.get_bind().dialect.name == "sqlite":
            query = query.filter(
                func.normalize_turkish(Event.title).contains(
                    normalized_search,
                    autoescape=True
                )
            )
        else:
            query = query.filter(
                Event.title.ilike(f"%{search.strip()}%")
            )
    if category:
        query = query.filter(
            Event.category.has(name=category)
        )

    if city:
        query = query.filter(
            Event.venue.has(Venue.city.ilike(city))
        )

    # Keşif listesi varsayılan olarak yaklaşan etkinlikleri gösterir; scraper'lar
    # zaten kayıtlı bir etkinlik geçmişe düştüğünde satırı silmiyor (sadece yeni
    # eklerken geçmişi atlıyor), bu yüzden burada filtrelemek gerekiyor.
    if not include_past:
        query = query.filter(
            or_(
                Event.end_date >= now,
               (Event.end_date.is_(None)) & (Event.start_date >= now),
            )
       )

    total = query.count()

    events = (
     query
     .order_by(Event.start_date.asc(), Event.id.asc())
     .offset((page - 1) * limit)
     .limit(limit)
     .all()
     )






    return {
        "data": [
            {
                "id": event.id,
                "title": event.title,
                "description": event.description,
                "category": event.category.name,
                "tags": sorted(tag.name for tag in event.tags),
                "start_date": event.start_date,
                "end_date": event.end_date,
                "price": event.price,
                "sold_out": event.sold_out,
                "total_seats": event.total_seats,
                "available_seats": event.available_seats,
                "rating": event.rating,
                "rating_count": event.rating_count,
                "source": event.source,
                "image_url": event.image_url,
                "venue_id": event.venue_id,
                "venue": _venue_out(event.venue),
            }
            for event in events
        ],
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "total_pages": (total + limit - 1) // limit
        }
    }



@router.get("/{event_id}")
def get_event_detail(
    event_id: int,
    db: Session = Depends(get_db)
):
    event = db.query(Event).filter(
        Event.id == event_id
    ).first()

    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Etkinlik bulunamadi."
        )

    return {
        "data": {
            "id": event.id,
            "title": event.title,
            "description": event.description,
            "category": event.category.name,
            "tags": sorted(tag.name for tag in event.tags),
            "start_date": event.start_date,
            "end_date": event.end_date,
            "price": event.price,
            "sold_out": event.sold_out,
            "total_seats": event.total_seats,
            "available_seats": event.available_seats,
            "rating": event.rating,
            "rating_count": event.rating_count,
            "source": event.source,
            "source_url": event.source_url,
            "image_url": event.image_url,
            "venue_id": event.venue_id,
            "venue": _venue_out(event.venue)
        }
    }


@router.post("", response_model=EventResponse, status_code=201, dependencies=[Depends(require_admin)])
def create_event(
    event_data: EventCreate,
    db: Session = Depends(get_db)
):
    from app.models import Category

    category = db.query(Category).filter(
        Category.id == event_data.category_id
    ).first()

    if category is None:
        raise HTTPException(
            status_code=404,
            detail="Belirtilen kategori bulunamadi."
        )

    if event_data.venue_id is not None:
        venue = db.query(Venue).filter(
            Venue.id == event_data.venue_id
        ).first()

        if venue is None:
            raise HTTPException(
                status_code=404,
                detail="Belirtilen mekan bulunamadi."
            )

    if (
        event_data.end_date is not None
        and event_data.end_date <= event_data.start_date
    ):
        raise HTTPException(
            status_code=422,
            detail="Bitis tarihi baslangic tarihinden sonra olmalidir."
        )

    event_values = event_data.model_dump()

    if not (event_values.get("source") or "").strip():
        event_values["source"] = "manual"

    new_event = Event(**event_values)

    db.add(new_event)
    enrich_event_tags(db, new_event)
    db.commit()
    db.refresh(new_event)

    return new_event

@router.patch("/{event_id}", response_model=EventResponse, dependencies=[Depends(require_admin)])
def update_event(
    event_id: int,
    event_data: EventUpdate,
    db: Session = Depends(get_db)
):
    from app.models import Category

    event = db.query(Event).filter(Event.id == event_id).first()

    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Etkinlik bulunamadi."
        )

    update_data = event_data.model_dump(exclude_unset=True)

    if "category_id" in update_data:
        category = db.query(Category).filter(
            Category.id == update_data["category_id"]
        ).first()

        if category is None:
            raise HTTPException(
                status_code=404,
                detail="Belirtilen kategori bulunamadi."
            )

    if "venue_id" in update_data and update_data["venue_id"] is not None:
        venue = db.query(Venue).filter(
            Venue.id == update_data["venue_id"]
        ).first()

        if venue is None:
            raise HTTPException(
                status_code=404,
                detail="Belirtilen mekan bulunamadi."
            )

    if "title" in update_data and update_data["title"] is None:
        raise HTTPException(
            status_code=422,
            detail="Etkinlik basligi bos olamaz."
        )

    if "start_date" in update_data and update_data["start_date"] is None:
        raise HTTPException(
            status_code=422,
            detail="Baslangic tarihi bos olamaz."
        )

    if "category_id" in update_data and update_data["category_id"] is None:
        raise HTTPException(
            status_code=422,
            detail="Kategori bos olamaz."
        )

    start_date = update_data.get("start_date", event.start_date)
    end_date = update_data.get("end_date", event.end_date)

    if end_date is not None and end_date <= start_date:
        raise HTTPException(
            status_code=422,
            detail="Bitis tarihi baslangic tarihinden sonra olmalidir."
        )

    for field, value in update_data.items():
        setattr(event, field, value)

    if {"title", "description", "category_id"} & update_data.keys():
        enrich_event_tags(db, event)

    db.commit()
    db.refresh(event)

    return event


@router.delete("/{event_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_event(
    event_id: int,
    db: Session = Depends(get_db)
):
    event = db.query(Event).filter(
        Event.id == event_id
    ).first()

    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Etkinlik bulunamadi."
        )

    db.delete(event)
    db.commit()
