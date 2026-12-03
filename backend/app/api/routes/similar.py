"""Benzer etkinlik önerisi uçları (İrem)."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.database import get_db
from app.models import Event
from app.schemas import Envelope, EventSummaryOut, SimilarEventOut
from app.services.similarity import similar_events

router = APIRouter(tags=["similar"])


@router.get("/events/{event_id}/similar", response_model=Envelope[list[SimilarEventOut]])
def get_similar_events(event_id: int, limit: int = Query(10, ge=1, le=50), db: Session = Depends(get_db)):
    if db.get(Event, event_id) is None:
        raise ApiError(404, "EVENT_NOT_FOUND", "Etkinlik bulunamadı.")

    items = similar_events(db, event_id, limit)
    return Envelope(
        data=[
            SimilarEventOut(event=EventSummaryOut.model_validate(i.event), score=i.score, reason=i.reason)
            for i in items
        ]
    )
