"""Persistent group management and invitation endpoints."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError, OperationalError
from app.models.user import _now
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.errors import ApiError
from app.database import get_db
from app.models import (
    Event,
    GroupEvent,
    Group,
    GroupMember,
    GroupInvitation,
    GroupMemberAvailability,
    User,
)
from app.api.routes.group_availability import (
    AvailabilityInterval,
    match_group_events,
)
from app.services.group_availability import (
    find_common_availability,
    merge_intervals,
    normalize_datetime,
)


router = APIRouter(
    prefix="/groups",
    tags=["groups"],
)

MAX_GROUP_MEMBERS = 50


class GroupNameRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: str = Field(min_length=1, max_length=100)


def iso_datetime(value: datetime | None):
    if value is None:
        return None

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return value.isoformat()


def get_member_group(
    db: Session,
    group_id: int,
    user_id: int,
):
    group = db.scalar(
        select(Group)
        .join(
            GroupMember,
            GroupMember.group_id == Group.id,
        )
        .where(
            Group.id == group_id,
            GroupMember.user_id == user_id,
        )
    )

    if group is None:
        raise ApiError(
            404,
            "GROUP_NOT_FOUND",
            "Group not found.",
        )

    return group


def get_owned_group(
    db: Session,
    group_id: int,
    user_id: int,
):
    group = get_member_group(db, group_id, user_id)

    if group.owner_id != user_id:
        raise ApiError(
            403,
            "GROUP_OWNER_REQUIRED",
            "Only the group owner can perform this action.",
        )

    return group


def serialize_group(
    db: Session,
    group: Group,
    current_user_id: int,
    include_members: bool = False,
):
    member_count = db.scalar(
        select(func.count())
        .select_from(GroupMember)
        .where(GroupMember.group_id == group.id)
    )

    result = {
        "id": group.id,
        "name": group.name,
        "owner_id": group.owner_id,
        "is_owner": group.owner_id == current_user_id,
        "member_count": member_count,
        "max_members": MAX_GROUP_MEMBERS,
        "created_at": iso_datetime(group.created_at),
    }

    if include_members:
        rows = db.execute(
            select(GroupMember, User)
            .join(User, User.id == GroupMember.user_id)
            .where(GroupMember.group_id == group.id)
            .order_by(
                GroupMember.joined_at.asc(),
                GroupMember.id.asc(),
            )
        ).all()

        result["members"] = [
            {
                "user_id": member.user_id,
                "name": user.name,
                "role": (
                    "owner"
                    if member.user_id == group.owner_id
                    else "member"
                ),
                "joined_at": iso_datetime(member.joined_at),
            }
            for member, user in rows
        ]

    return result


@router.post("", status_code=201)
def create_group(
    payload: GroupNameRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    group = Group(
        name=payload.name,
        owner_id=user.id,
    )

    db.add(group)
    db.flush()

    db.add(
        GroupMember(
            group_id=group.id,
            user_id=user.id,
        )
    )

    db.commit()
    db.refresh(group)

    return {
        "data": serialize_group(
            db, group, user.id, include_members=True
        )
    }


@router.get("")
def list_groups(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    groups = db.scalars(
        select(Group)
        .join(
            GroupMember,
            GroupMember.group_id == Group.id,
        )
        .where(GroupMember.user_id == user.id)
        .order_by(Group.created_at.desc(), Group.id.desc())
    ).all()

    return {
        "data": [
            serialize_group(db, group, user.id)
            for group in groups
        ]
    }


@router.get("/{group_id}")
def get_group(
    group_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    group = get_member_group(db, group_id, user.id)

    return {
        "data": serialize_group(
            db, group, user.id, include_members=True
        )
    }


@router.patch("/{group_id}")
def update_group(
    group_id: int,
    payload: GroupNameRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    group = get_owned_group(db, group_id, user.id)

    group.name = payload.name

    db.commit()
    db.refresh(group)

    return {
        "data": serialize_group(
            db, group, user.id, include_members=True
        )
    }


@router.delete("/{group_id}", status_code=204)
def delete_group(
    group_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    group = get_owned_group(db, group_id, user.id)

    db.delete(group)
    db.commit()

    return Response(status_code=204)



class InvitationRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    email: str = Field(min_length=3, max_length=255)


class InvitationResponseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    created_at: AwareDatetime


def invitation_version(value: datetime) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def serialize_invitation(
    db: Session,
    invitation: GroupInvitation,
):
    group = db.get(Group, invitation.group_id)
    inviter = db.get(User, invitation.inviter_id)
    invitee = db.get(User, invitation.invitee_id)

    return {
        "id": invitation.id,
        "group_id": invitation.group_id,
        "group_name": group.name,
        "inviter_id": invitation.inviter_id,
        "inviter_name": inviter.name,
        "invitee_id": invitation.invitee_id,
        "invitee_name": invitee.name,
        "status": invitation.status,
        "created_at": iso_datetime(invitation.created_at),
        "responded_at": iso_datetime(invitation.responded_at),
    }


def lock_group(db: Session, group_id: int):
    result = db.execute(
        update(Group)
        .where(Group.id == group_id)
        .values(name=Group.name)
    )

    if result.rowcount != 1:
        raise ApiError(
            404,
            "GROUP_NOT_FOUND",
            "Group not found.",
        )


def member_count(db: Session, group_id: int):
    return db.scalar(
        select(func.count())
        .select_from(GroupMember)
        .where(GroupMember.group_id == group_id)
    )


def existing_membership(
    db: Session,
    group_id: int,
    user_id: int,
):
    return db.scalar(
        select(GroupMember).where(
            GroupMember.group_id == group_id,
            GroupMember.user_id == user_id,
        )
    )


def handle_write_conflict(db: Session, exc):
    db.rollback()

    raise ApiError(
        409,
        "GROUP_WRITE_CONFLICT",
        "The group changed during this request. Please retry.",
    ) from exc


@router.post("/{group_id}/invitations", status_code=201)
def send_invitation(
    group_id: int,
    payload: InvitationRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_group(db, group_id, user.id)

    email = payload.email.lower()

    if email == user.email.lower():
        raise ApiError(
            422,
            "SELF_INVITATION",
            "You cannot invite yourself.",
        )

    invitee = db.scalar(
        select(User).where(User.email == email)
    )

    if invitee is None:
        raise ApiError(
            404,
            "INVITEE_NOT_FOUND",
            "Registered user not found.",
        )

    try:
        lock_group(db, group_id)

        if existing_membership(db, group_id, invitee.id):
            raise ApiError(
                409,
                "ALREADY_GROUP_MEMBER",
                "This user is already a group member.",
            )

        if member_count(db, group_id) >= MAX_GROUP_MEMBERS:
            raise ApiError(
                409,
                "GROUP_FULL",
                "The group has reached its member limit.",
            )

        invitation = db.scalar(
            select(GroupInvitation).where(
                GroupInvitation.group_id == group_id,
                GroupInvitation.invitee_id == invitee.id,
            )
        )

        if invitation is not None:
            if invitation.status == "pending":
                raise ApiError(
                    409,
                    "INVITATION_ALREADY_PENDING",
                    "An invitation is already pending.",
                )

            invitation.status = "pending"
            invitation.inviter_id = user.id
            previous_version = invitation_version(
                invitation.created_at
            )

            invitation.created_at = max(
                _now(),
                previous_version + timedelta(microseconds=1),
            )
            invitation.responded_at = None

        else:
            invitation = GroupInvitation(
                group_id=group_id,
                inviter_id=user.id,
                invitee_id=invitee.id,
            )

            db.add(invitation)

        db.commit()
        db.refresh(invitation)

    except (IntegrityError, OperationalError) as exc:
        handle_write_conflict(db, exc)

    return {
        "data": serialize_invitation(db, invitation)
    }


@router.get("/{group_id}/invitations")
def list_group_invitations(
    group_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_group(db, group_id, user.id)

    invitations = db.scalars(
        select(GroupInvitation)
        .where(GroupInvitation.group_id == group_id)
        .order_by(
            GroupInvitation.created_at.desc(),
            GroupInvitation.id.desc(),
        )
    ).all()

    return {
        "data": [
            serialize_invitation(db, invitation)
            for invitation in invitations
        ]
    }


@router.get("/invitations/me")
def list_received_invitations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    invitations = db.scalars(
        select(GroupInvitation)
        .where(GroupInvitation.invitee_id == user.id)
        .order_by(
            GroupInvitation.created_at.desc(),
            GroupInvitation.id.desc(),
        )
    ).all()

    return {
        "data": [
            serialize_invitation(db, invitation)
            for invitation in invitations
        ]
    }


def respond_to_invitation(
    db: Session,
    invitation_id: int,
    user_id: int,
    decision: str,
    expected_created_at: datetime,
):
    invitation = db.scalar(
        select(GroupInvitation).where(
            GroupInvitation.id == invitation_id,
            GroupInvitation.invitee_id == user_id,
        )
    )

    if invitation is None:
        raise ApiError(
            404,
            "INVITATION_NOT_FOUND",
            "Invitation not found.",
        )

    group_id = invitation.group_id

    try:
        lock_group(db, group_id)
        db.refresh(invitation)

        if invitation_version(invitation.created_at) != invitation_version(
            expected_created_at
        ):
            raise ApiError(
                409,
                "STALE_INVITATION",
                "This invitation has changed. Refresh and try again.",
            )

        if invitation.status != "pending":
            raise ApiError(
                409,
                "INVITATION_ALREADY_RESPONDED",
                "This invitation has already been answered.",
            )

        if decision == "accepted":
            if existing_membership(db, group_id, user_id):
                raise ApiError(
                    409,
                    "ALREADY_GROUP_MEMBER",
                    "You are already a group member.",
                )

            if member_count(db, group_id) >= MAX_GROUP_MEMBERS:
                raise ApiError(
                    409,
                    "GROUP_FULL",
                    "The group has reached its member limit.",
                )

            db.add(
                GroupMember(
                    group_id=group_id,
                    user_id=user_id,
                )
            )

        invitation.status = decision
        invitation.responded_at = _now()

        db.commit()
        db.refresh(invitation)

    except (IntegrityError, OperationalError) as exc:
        handle_write_conflict(db, exc)

    return {
        "data": serialize_invitation(db, invitation)
    }


@router.post("/invitations/{invitation_id}/accept")
def accept_invitation(
    invitation_id: int,
    payload: InvitationResponseRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return respond_to_invitation(
        db,
        invitation_id,
        user.id,
        "accepted",
        payload.created_at,
    )


@router.post("/invitations/{invitation_id}/reject")
def reject_invitation(
    invitation_id: int,
    payload: InvitationResponseRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return respond_to_invitation(
        db,
        invitation_id,
        user.id,
        "rejected",
        payload.created_at,
    )



class MemberAvailabilityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intervals: list[AvailabilityInterval] = Field(
        max_length=30,
    )


def require_group_membership(
    db: Session,
    group_id: int,
    user_id: int,
):
    membership = existing_membership(
        db, group_id, user_id
    )

    if membership is None:
        raise ApiError(
            404,
            "GROUP_NOT_FOUND",
            "Group not found.",
        )

    return membership


def load_member_availability(
    db: Session,
    member_id: int,
):
    return db.scalars(
        select(GroupMemberAvailability)
        .where(
            GroupMemberAvailability.member_id == member_id
        )
        .order_by(
            GroupMemberAvailability.start_at.asc(),
            GroupMemberAvailability.id.asc(),
        )
    ).all()


def serialize_availability_interval(start, end):
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)

    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)

    start = normalize_datetime(start)
    end = normalize_datetime(end)

    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "duration_minutes": (
            end - start
        ).total_seconds() / 60,
    }


def availability_response(
    group_id: int,
    user_id: int,
    intervals: list,
):
    return {
        "data": {
            "group_id": group_id,
            "user_id": user_id,
            "interval_count": len(intervals),
            "has_availability": bool(intervals),
            "intervals": intervals,
            "timezone": "Europe/Istanbul",
        }
    }


@router.get("/{group_id}/availability/me")
def get_my_availability(
    group_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    membership = require_group_membership(
        db, group_id, user.id
    )

    rows = load_member_availability(
        db, membership.id
    )

    intervals = [
        serialize_availability_interval(
            row.start_at,
            row.end_at,
        )
        for row in rows
    ]

    return availability_response(
        group_id,
        user.id,
        intervals,
    )


@router.put("/{group_id}/availability/me")
def replace_my_availability(
    group_id: int,
    payload: MemberAvailabilityRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user_id = user.id

    require_group_membership(
        db, group_id, user_id
    )

    try:
        merged = merge_intervals([
            (interval.start, interval.end)
            for interval in payload.intervals
        ])

        normalized = [
            (
                start.astimezone(timezone.utc),
                end.astimezone(timezone.utc),
            )
            for start, end in merged
        ]

    except (ValueError, OverflowError) as exc:
        raise ApiError(
            422,
            "INVALID_AVAILABILITY",
            "Invalid availability time interval.",
        ) from exc

    try:
        lock_group(db, group_id)

        membership = require_group_membership(
            db, group_id, user_id
        )

        db.execute(
            delete(GroupMemberAvailability)
            .where(
                GroupMemberAvailability.member_id
                == membership.id
            )
        )

        for start, end in normalized:
            db.add(
                GroupMemberAvailability(
                    member_id=membership.id,
                    start_at=start,
                    end_at=end,
                )
            )

        db.commit()

    except (IntegrityError, OperationalError) as exc:
        handle_write_conflict(db, exc)

    intervals = [
        serialize_availability_interval(start, end)
        for start, end in normalized
    ]

    return availability_response(
        group_id,
        user_id,
        intervals,
    )



def stored_datetime(value: datetime):
    """Restore UTC timezone for naive SQLite values."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def load_group_availability(
    db: Session,
    group_id: int,
    user_id: int,
):
    require_group_membership(
        db, group_id, user_id
    )

    rows = db.execute(
        select(
            GroupMember.id,
            GroupMember.user_id,
            GroupMemberAvailability.start_at,
            GroupMemberAvailability.end_at,
        )
        .outerjoin(
            GroupMemberAvailability,
            GroupMemberAvailability.member_id
            == GroupMember.id,
        )
        .where(
            GroupMember.group_id == group_id
        )
        .order_by(
            GroupMember.id.asc(),
            GroupMemberAvailability.start_at.asc(),
        )
    ).all()

    participants = {}

    for member_id, member_user_id, start, end in rows:
        if member_id not in participants:
            participants[member_id] = {
                "user_id": member_user_id,
                "intervals": [],
            }

        if start is not None and end is not None:
            participants[member_id]["intervals"].append(
                (
                    stored_datetime(start),
                    stored_datetime(end),
                )
            )

    if not any(
        item["user_id"] == user_id
        for item in participants.values()
    ):
        raise ApiError(
            404,
            "GROUP_NOT_FOUND",
            "Group not found.",
        )

    return list(participants.values())


def build_common_availability(
    db: Session,
    group_id: int,
    user_id: int,
):
    participants = load_group_availability(
        db, group_id, user_id
    )

    participant_count = len(participants)

    ready_count = sum(
        bool(item["intervals"])
        for item in participants
    )

    missing_count = participant_count - ready_count

    common = []

    if participant_count < 2:
        status = "insufficient_members"

    elif missing_count:
        status = "waiting_for_members"

    else:
        try:
            common = find_common_availability([
                item["intervals"]
                for item in participants
            ])

        except (ValueError, OverflowError) as exc:
            raise ApiError(
                422,
                "INVALID_AVAILABILITY",
                "Invalid stored availability interval.",
            ) from exc

        status = (
            "available"
            if common
            else "no_common_availability"
        )

    intervals = [
        serialize_availability_interval(start, end)
        for start, end in common
    ]

    return {
        "group_id": group_id,
        "participant_count": participant_count,
        "ready_member_count": ready_count,
        "missing_member_count": missing_count,
        "all_members_ready": missing_count == 0,
        "status": status,
        "has_common_availability": bool(common),
        "common_intervals": intervals,
        "total_common_minutes": sum(
            item["duration_minutes"]
            for item in intervals
        ),
        "timezone": "Europe/Istanbul",
    }


@router.get("/{group_id}/availability/common")
def get_common_group_availability(
    group_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {
        "data": build_common_availability(
            db,
            group_id,
            user.id,
        )
    }



@router.get("/{group_id}/availability/events")
def get_available_group_events(
    group_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    require_known_seats: bool = False,
    require_known_end: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    availability = build_common_availability(
        db,
        group_id,
        user.id,
    )

    common = [
        (
            datetime.fromisoformat(interval["start"]),
            datetime.fromisoformat(interval["end"]),
        )
        for interval in availability["common_intervals"]
    ]

    result = match_group_events(
        db=db,
        common=common,
        participant_count=availability["participant_count"],
        page=page,
        limit=limit,
        require_known_seats=require_known_seats,
        allow_unknown_end=not require_known_end,
    )

    result["data"].update(availability)

    return result


# --- Persistent group event selection ---


class GroupEventRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: int = Field(gt=0, strict=True)


def serialize_selected_group_event(
    selection: GroupEvent,
    event: Event,
):
    return {
        "id": selection.id,
        "group_id": selection.group_id,
        "event_id": event.id,
        "created_at": iso_datetime(selection.created_at),
        "event": {
            "id": event.id,
            "title": event.title,
            "description": event.description,
            "category_id": event.category_id,
            "category": (
                event.category.name
                if event.category else None
            ),
            "start_date": event.start_date.isoformat(),
            "end_date": (
                event.end_date.isoformat()
                if event.end_date else None
            ),
            "price": (
                float(event.price)
                if event.price is not None else None
            ),
            "sold_out": event.sold_out,
            "total_seats": event.total_seats,
            "available_seats": event.available_seats,
            "venue_id": event.venue_id,
            "venue_name": (
                event.venue.name
                if event.venue else None
            ),
            "image_url": event.image_url,
            "source": event.source,
            "source_url": event.source_url,
            "tags": [tag.name for tag in event.tags],
        },
    }


@router.post("/{group_id}/events", status_code=201)
def select_group_event(
    group_id: int,
    payload: GroupEventRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_group(db, group_id, user.id)

    try:
        lock_group(db, group_id)
        get_owned_group(db, group_id, user.id)

        event = db.get(Event, payload.event_id)

        if event is None:
            raise ApiError(
                404,
                "EVENT_NOT_FOUND",
                "Event not found.",
            )

        existing = db.scalar(
            select(GroupEvent).where(
                GroupEvent.group_id == group_id,
                GroupEvent.event_id == payload.event_id,
            )
        )

        if existing is not None:
            raise ApiError(
                409,
                "GROUP_EVENT_ALREADY_SELECTED",
                "This event is already selected for the group.",
            )

        selection = GroupEvent(
            group_id=group_id,
            event_id=payload.event_id,
        )

        db.add(selection)
        db.flush()

        result = serialize_selected_group_event(
            selection,
            event,
        )

        db.commit()

    except (IntegrityError, OperationalError) as exc:
        handle_write_conflict(db, exc)

    return {"data": result}


@router.get("/{group_id}/events")
def list_selected_group_events(
    group_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_member_group(db, group_id, user.id)

    total = db.scalar(
        select(func.count())
        .select_from(GroupEvent)
        .where(GroupEvent.group_id == group_id)
    ) or 0

    rows = db.execute(
        select(GroupEvent, Event)
        .join(Event, Event.id == GroupEvent.event_id)
        .where(GroupEvent.group_id == group_id)
        .order_by(Event.start_date, Event.id)
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    return {
        "data": [
            serialize_selected_group_event(selection, event)
            for selection, event in rows
        ],
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "total_pages": (total + limit - 1) // limit,
        },
    }


@router.delete(
    "/{group_id}/events/{event_id}",
    status_code=204,
)
def remove_selected_group_event(
    group_id: int,
    event_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_group(db, group_id, user.id)

    try:
        lock_group(db, group_id)
        get_owned_group(db, group_id, user.id)

        result = db.execute(
            delete(GroupEvent).where(
                GroupEvent.group_id == group_id,
                GroupEvent.event_id == event_id,
            )
        )

        if result.rowcount != 1:
            raise ApiError(
                404,
                "GROUP_EVENT_NOT_FOUND",
                "Selected group event not found.",
            )

        db.commit()

    except (IntegrityError, OperationalError) as exc:
        handle_write_conflict(db, exc)

    return Response(status_code=204)
