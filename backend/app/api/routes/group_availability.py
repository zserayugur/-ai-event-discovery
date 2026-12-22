"""Group availability endpoints for event discovery."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import DateTime, and_, column, or_, select, values
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Event
from app.api.routes.events import (
    build_discovery_query,
    serialize_event_summary,
    _availability_datetime,
)
from app.services.group_availability import normalize_datetime
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import get_current_user
from app.core.errors import ApiError
from app.models import User
from app.services.group_availability import (
    find_common_availability,
)


router = APIRouter(
    prefix="/group-availability",
    tags=["group-availability"],
)


class AvailabilityInterval(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: datetime
    end: datetime


class ParticipantAvailability(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: str = Field(min_length=1, max_length=100)

    intervals: list[AvailabilityInterval] = Field(
        max_length=30,
    )


class GroupAvailabilityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    participants: list[ParticipantAvailability] = Field(
        min_length=2,
        max_length=50,
    )


@router.post("")
def calculate_group_availability(
    payload: GroupAvailabilityRequest,
    user: User = Depends(get_current_user),
):
    participants = [
        [
            (interval.start, interval.end)
            for interval in participant.intervals
        ]
        for participant in payload.participants
    ]

    try:
        common = find_common_availability(participants)
    except (ValueError, OverflowError) as exc:
        raise ApiError(
            422,
            "INVALID_AVAILABILITY",
            "Invalid availability time interval.",
        ) from exc

    intervals = [
        {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "duration_minutes": (
                end - start
            ).total_seconds() / 60,
        }
        for start, end in common
    ]

    return {
        "data": {
            "participant_count": len(participants),
            "has_common_availability": bool(common),
            "common_intervals": intervals,
            "total_common_minutes": sum(
                item["duration_minutes"]
                for item in intervals
            ),
            "timezone": "Europe/Istanbul",
        }
    }


def serialize_group_event(event: Event, participant_count: int):
    result = serialize_event_summary(event)

    available = event.available_seats
    capacity = event.total_seats

    if event.sold_out:
        status = "insufficient"

    elif (
        capacity is not None
        and 0 < capacity < participant_count
    ):
        status = "insufficient"

    elif (
        available is None
        or available < 0
        or (
            capacity is not None
            and (
                capacity <= 0
                or available > capacity
            )
        )
    ):
        status = "unknown"

    elif available < participant_count:
        status = "insufficient"

    else:
        status = "sufficient"

    result["group_seat_status"] = status
    result["required_seats"] = participant_count
    result["group_time_status"] = (
        "confirmed"
        if event.end_date is not None
        and event.end_date > event.start_date
        else "unknown_end"
    )

    return result


def match_group_events(
    db: Session,
    common,
    participant_count: int,
    page: int,
    limit: int,
    require_known_seats: bool,
    *,
    allow_unknown_end: bool = False,
):
    common_intervals = [
        {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "duration_minutes": (
                end - start
            ).total_seconds() / 60,
        }
        for start, end in common
    ]

    events = []
    total = 0

    if common:
        dialect = db.get_bind().dialect.name

        now = _availability_datetime(
            normalize_datetime(datetime.now().astimezone()),
            dialect,
        )

        window_type = DateTime(
            timezone=(dialect != "sqlite")
        )

        availability = values(
            column("window_start", window_type),
            column("window_end", window_type),
            name="availability_windows",
        ).data([
            (
                _availability_datetime(start, dialect),
                _availability_datetime(end, dialect),
            )
            for start, end in common
        ]).cte("availability_windows")

        # Kaynak siteler çoğu etkinlikte bitiş saati vermiyor; bitiş boş ya da
        # başlangıçla aynı kaydediliyor. Bunlarda yalnızca başlangıç saatine bakılır.
        end_unknown = or_(
            Event.end_date.is_(None),
            Event.end_date <= Event.start_date,
        )

        # Unknown durations are allowed unless strict matching is requested.
        if allow_unknown_end:
            end_matches_window = or_(
                end_unknown,
                Event.end_date <= availability.c.window_end,
            )
        else:
            end_matches_window = and_(
                Event.end_date.is_not(None),
                Event.end_date > Event.start_date,
                Event.end_date <= availability.c.window_end,
            )

        matching_window = (
            select(1)
            .select_from(availability)
            .where(
                Event.start_date >= availability.c.window_start,
                Event.start_date < availability.c.window_end,
                end_matches_window,
            )
            .correlate(Event)
            .exists()
        )

        query = build_discovery_query(db).filter(
            Event.start_date >= now,
            Event.sold_out.is_(False),
            matching_window,
        )

        valid_seat_count = and_(
            Event.available_seats.is_not(None),
            Event.available_seats >= 0,
            or_(
                Event.total_seats.is_(None),
                and_(
                    Event.total_seats > 0,
                    Event.available_seats <= Event.total_seats,
                ),
            ),
        )

        sufficient_seats = and_(
            valid_seat_count,
            Event.available_seats >= participant_count,
        )

        unknown_seats = or_(
            Event.available_seats.is_(None),
            Event.available_seats < 0,
            and_(
                Event.total_seats.is_not(None),
                or_(
                    Event.total_seats <= 0,
                    Event.available_seats > Event.total_seats,
                ),
            ),
        )

        query = query.filter(
            or_(
                Event.total_seats.is_(None),
                Event.total_seats <= 0,
                Event.total_seats >= participant_count,
            )
        )

        if require_known_seats:
            query = query.filter(sufficient_seats)
        else:
            query = query.filter(
                or_(sufficient_seats, unknown_seats)
            )

        total = query.count()

        events = (
            query
            .order_by(
                Event.start_date.asc(),
                Event.id.asc(),
            )
            .offset((page - 1) * limit)
            .limit(limit)
            .all()
        )

    return {
        "data": {
            "participant_count": participant_count,
            "has_common_availability": bool(common),
            "common_intervals": common_intervals,
            "total_common_minutes": sum(
                item["duration_minutes"]
                for item in common_intervals
            ),
            "timezone": "Europe/Istanbul",
            "events": [
                serialize_group_event(event, participant_count)
                for event in events
            ],
        },
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "total_pages": (
                total + limit - 1
            ) // limit,
        },
    }


@router.post("/events")
def find_group_events(
    payload: GroupAvailabilityRequest,
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    require_known_seats: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    participants = [
        [
            (interval.start, interval.end)
            for interval in participant.intervals
        ]
        for participant in payload.participants
    ]

    try:
        common = find_common_availability(participants)
    except (ValueError, OverflowError) as exc:
        raise ApiError(
            422,
            "INVALID_AVAILABILITY",
            "Invalid availability time interval.",
        ) from exc

    return match_group_events(
        db=db,
        common=common,
        participant_count=len(participants),
        page=page,
        limit=limit,
        require_known_seats=require_known_seats,
        allow_unknown_end=True,
    )
