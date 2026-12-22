"""Persistent groups, memberships and invitations."""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.user import _now


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )

    name: Mapped[str] = mapped_column(String(100))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_now,
    )


class GroupMember(Base):
    __tablename__ = "group_members"

    __table_args__ = (
        UniqueConstraint(
            "group_id",
            "user_id",
            name="uq_group_member",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    group_id: Mapped[int] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"),
        index=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )

    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_now,
    )


class GroupInvitation(Base):
    __tablename__ = "group_invitations"

    __table_args__ = (
        UniqueConstraint(
            "group_id",
            "invitee_id",
            name="uq_group_invitation",
        ),
        CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected')",
            name="ck_group_invitation_status",
        ),
        CheckConstraint(
            "inviter_id <> invitee_id",
            name="ck_group_invitation_not_self",
        ),
        CheckConstraint(
            "(status = 'pending' AND responded_at IS NULL) "
            "OR (status IN ('accepted', 'rejected') "
            "AND responded_at IS NOT NULL)",
            name="ck_group_invitation_response",
        ),
        Index(
            "ix_group_invitation_invitee_status",
            "invitee_id",
            "status",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    group_id: Mapped[int] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"),
        index=True,
    )

    inviter_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
    )

    invitee_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_now,
    )

    responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )



class GroupMemberAvailability(Base):
    """Availability intervals submitted by an accepted group member."""

    __tablename__ = "group_member_availability"

    __table_args__ = (
        CheckConstraint(
            "end_at > start_at",
            name="ck_group_member_availability_interval",
        ),
        UniqueConstraint(
            "member_id",
            "start_at",
            "end_at",
            name="uq_group_member_availability_interval",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    member_id: Mapped[int] = mapped_column(
        ForeignKey(
            "group_members.id",
            ondelete="CASCADE",
        ),
        index=True,
    )

    start_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
    )

    end_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_now,
    )


class GroupEvent(Base):
    """An event selected for a persistent group."""

    __tablename__ = "group_events"

    __table_args__ = (
        UniqueConstraint(
            "group_id",
            "event_id",
            name="uq_group_event",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    group_id: Mapped[int] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"),
        index=True,
    )

    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"),
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_now,
    )
