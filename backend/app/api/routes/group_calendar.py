"""Grup takvimi (Seray): üyelerin müsaitlikleri, çakışan saatler ve seçilen etkinlikler.

Veriyi değiştirmez, sadece okur. Müsaitlik kaydı ve etkinlik seçimi groups.py'de.
"""

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.groups import (
    load_group_availability,
    serialize_availability_interval,
    serialize_selected_group_event,
)
from app.database import get_db
from app.models import (
    Event,
    Group,
    GroupEvent,
    GroupMember,
    GroupMemberAvailability,
    User,
)

router = APIRouter(tags=["group-calendar"])


def find_overlaps(participants: list[dict]) -> list[tuple[datetime, datetime, list[int]]]:
    """En az iki kişinin aynı anda müsait olduğu aralıklar ve o aralıktaki kişiler.

    find_common_availability'den farkı: herkesin müsaitlik girmiş olmasını beklemez.
    Kişi listesi değiştikçe yeni aralık başlar.
    """
    edges = sorted({
        edge
        for item in participants
        for interval in item["intervals"]
        for edge in interval
    })

    overlaps = []
    for start, end in zip(edges, edges[1:]):
        available = [
            item["user_id"]
            for item in participants
            if any(s <= start and end <= e for s, e in item["intervals"])
        ]
        if len(available) < 2:
            continue
        if overlaps and overlaps[-1][1] == start and overlaps[-1][2] == available:
            overlaps[-1] = (overlaps[-1][0], end, available)
        else:
            overlaps.append((start, end, available))

    return overlaps


@router.get("/groups/{group_id}/calendar")
def get_group_calendar(
    group_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Grup üyesi değilse 404 GROUP_NOT_FOUND
    participants = load_group_availability(db, group_id, user.id)

    names = dict(
        db.execute(
            select(User.id, User.name)
            .join(GroupMember, GroupMember.user_id == User.id)
            .where(GroupMember.group_id == group_id)
        ).all()
    )

    selections = db.execute(
        select(GroupEvent, Event)
        .join(Event, Event.id == GroupEvent.event_id)
        .where(GroupEvent.group_id == group_id)
        .order_by(Event.start_date, Event.id)
    ).all()

    return {
        "data": {
            "group_id": group_id,
            "members": [
                {
                    "user_id": item["user_id"],
                    "name": names.get(item["user_id"], ""),
                    "is_me": item["user_id"] == user.id,
                    "intervals": [
                        serialize_availability_interval(start, end)
                        for start, end in item["intervals"]
                    ],
                }
                for item in participants
            ],
            "overlaps": [
                {
                    **serialize_availability_interval(start, end),
                    "user_ids": available,
                    "is_everyone": len(available) == len(participants),
                }
                for start, end, available in find_overlaps(participants)
            ],
            "events": [
                serialize_selected_group_event(selection, event)
                for selection, event in selections
            ],
            "timezone": "Europe/Istanbul",
        }
    }


@router.get("/users/me/group-calendar")
def get_my_group_calendar(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Kişinin tüm gruplardaki kendi müsaitlikleri ve bu grupların seçtiği etkinlikler."""
    availability = db.execute(
        select(Group.id, Group.name, GroupMemberAvailability.start_at, GroupMemberAvailability.end_at)
        .join(GroupMember, GroupMember.group_id == Group.id)
        .join(GroupMemberAvailability, GroupMemberAvailability.member_id == GroupMember.id)
        .where(GroupMember.user_id == user.id)
        .order_by(GroupMemberAvailability.start_at, Group.id)
    ).all()

    events = db.execute(
        select(Group.id, Group.name, GroupEvent.event_id)
        .join(GroupMember, GroupMember.group_id == Group.id)
        .join(GroupEvent, GroupEvent.group_id == Group.id)
        .where(GroupMember.user_id == user.id)
        .order_by(Group.id, GroupEvent.event_id)
    ).all()

    return {
        "data": {
            "availability": [
                {
                    "group_id": group_id,
                    "group_name": name,
                    **serialize_availability_interval(start, end),
                }
                for group_id, name, start, end in availability
            ],
            "events": [
                {"group_id": group_id, "group_name": name, "event_id": event_id}
                for group_id, name, event_id in events
            ],
            "timezone": "Europe/Istanbul",
        }
    }
