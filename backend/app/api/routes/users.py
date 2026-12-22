from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, union
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models import (
    Event,
    Favorite,
    GroupEvent,
    GroupMember,
    User,
)
from app.schemas import (
    Envelope,
    EventSummaryOut,
    PagedEnvelope,
    PageMeta,
    UserOut,
    UserUpdateIn,
)

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=Envelope[UserOut])
def get_me(user: User = Depends(get_current_user)):
    return Envelope(data=UserOut.model_validate(user))


@router.put("/me", response_model=Envelope[UserOut])
def update_me(body: UserUpdateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return Envelope(data=UserOut.model_validate(user))


# --- Personal calendar ---


@router.get(
    "/me/calendar",
    response_model=PagedEnvelope[list[EventSummaryOut]],
)
def get_my_calendar(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return favorites and selected events from joined groups."""

    favorite_ids = (
        select(Favorite.event_id.label("event_id"))
        .where(Favorite.user_id == user.id)
    )

    group_event_ids = (
        select(GroupEvent.event_id.label("event_id"))
        .join(
            GroupMember,
            GroupMember.group_id == GroupEvent.group_id,
        )
        .where(GroupMember.user_id == user.id)
    )

    calendar_ids = union(
        favorite_ids,
        group_event_ids,
    ).subquery("calendar_event_ids")

    total = db.scalar(
        select(func.count())
        .select_from(Event)
        .join(
            calendar_ids,
            calendar_ids.c.event_id == Event.id,
        )
    ) or 0

    events = db.scalars(
        select(Event)
        .join(
            calendar_ids,
            calendar_ids.c.event_id == Event.id,
        )
        .order_by(Event.start_date, Event.id)
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    return PagedEnvelope(
        data=[
            EventSummaryOut.model_validate(event)
            for event in events
        ],
        meta=PageMeta(
            total=total,
            page=page,
            limit=limit,
        ),
    )
