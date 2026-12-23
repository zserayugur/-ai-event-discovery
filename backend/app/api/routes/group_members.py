"""Grup üyeliğini sonradan değiştirme (Seray): üye çıkarma ve gruptan ayrılma.

Üye eklemek için groups.py'deki davet akışı kullanılır.
"""

from fastapi import APIRouter, Depends, Response
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.groups import (
    existing_membership,
    get_member_group,
    handle_write_conflict,
    lock_group,
)
from app.core.errors import ApiError
from app.database import get_db
from app.models import GroupInvitation, User

router = APIRouter(prefix="/groups", tags=["groups"])


@router.delete("/{group_id}/members/{member_user_id}", status_code=204)
def remove_group_member(
    group_id: int,
    member_user_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Grup sahibi başkasını çıkarabilir; diğer üyeler yalnızca kendileri ayrılabilir."""
    group = get_member_group(db, group_id, user.id)

    if member_user_id != user.id and group.owner_id != user.id:
        raise ApiError(403, "GROUP_OWNER_REQUIRED", "Only the group owner can remove other members.")

    if member_user_id == group.owner_id:
        raise ApiError(409, "GROUP_OWNER_CANNOT_LEAVE", "The owner cannot leave; delete the group instead.")

    try:
        lock_group(db, group_id)

        membership = existing_membership(db, group_id, member_user_id)
        if membership is None:
            raise ApiError(404, "GROUP_MEMBER_NOT_FOUND", "Group member not found.")

        # Müsaitlikleri üyelikle birlikte silinir (ON DELETE CASCADE)
        db.delete(membership)
        # Eski davet "kabul edildi" görünmesin; kişi yeniden davet edilebilir
        db.execute(
            delete(GroupInvitation).where(
                GroupInvitation.group_id == group_id,
                GroupInvitation.invitee_id == member_user_id,
            )
        )
        db.commit()
    except (IntegrityError, OperationalError) as exc:
        handle_write_conflict(db, exc)

    return Response(status_code=204)
