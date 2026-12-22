"""Integration tests for persistent groups and invitations."""

import pytest

from app.database import SessionLocal
from app.models import Group, GroupMember, GroupInvitation, User


BASE = "/api/groups"


def register(client, name):
    email = f"{name.lower()}@example.com"

    response = client.post(
        "/api/auth/register",
        json={
            "name": name,
            "email": email,
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 201, response.text

    data = response.json()["data"]

    return {
        "id": data["user"]["id"],
        "email": email,
        "headers": {
            "Authorization": f"Bearer {data['access_token']}"
        },
    }


@pytest.fixture
def accounts(client):
    return {
        name: register(client, name)
        for name in ["Owner", "Friend", "Outsider"]
    }


def create_group(client, account, name="Weekend Group"):
    response = client.post(
        BASE,
        headers=account["headers"],
        json={"name": name},
    )

    assert response.status_code == 201, response.text
    return response.json()["data"]


def invite(client, group, owner, friend):
    return client.post(
        f"{BASE}/{group['id']}/invitations",
        headers=owner["headers"],
        json={"email": friend["email"]},
    )


def respond(client, invitation, account, decision):
    return client.post(
        f"{BASE}/invitations/{invitation['id']}/{decision}",
        headers=account["headers"],
        json={"created_at": invitation["created_at"]},
    )


def test_create_group(client, accounts):
    owner = accounts["Owner"]
    group = create_group(client, owner, "  Weekend Group  ")

    assert group["name"] == "Weekend Group"
    assert group["owner_id"] == owner["id"]
    assert group["is_owner"] is True
    assert group["member_count"] == 1
    assert group["max_members"] == 50
    assert group["members"][0]["user_id"] == owner["id"]
    assert group["members"][0]["role"] == "owner"


@pytest.mark.parametrize("name", ["", "   ", "x" * 101])
def test_invalid_group_name(client, accounts, name):
    response = client.post(
        BASE,
        headers=accounts["Owner"]["headers"],
        json={"name": name},
    )

    assert response.status_code == 422


def test_list_own_groups(client, accounts):
    owner = accounts["Owner"]
    friend = accounts["Friend"]

    group = create_group(client, owner)
    create_group(client, friend, "Private Group")

    response = client.get(BASE, headers=owner["headers"])

    assert response.status_code == 200
    assert [g["id"] for g in response.json()["data"]] == [group["id"]]


def test_private_group_access(client, accounts):
    group = create_group(client, accounts["Owner"])

    response = client.get(
        f"{BASE}/{group['id']}",
        headers=accounts["Outsider"]["headers"],
    )

    assert response.status_code == 404


def test_update_group(client, accounts):
    owner = accounts["Owner"]
    group = create_group(client, owner)

    response = client.patch(
        f"{BASE}/{group['id']}",
        headers=owner["headers"],
        json={"name": "New Name"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["name"] == "New Name"


def test_delete_group(client, accounts):
    owner = accounts["Owner"]
    group = create_group(client, owner)

    response = client.delete(
        f"{BASE}/{group['id']}",
        headers=owner["headers"],
    )

    assert response.status_code == 204

    response = client.get(
        f"{BASE}/{group['id']}",
        headers=owner["headers"],
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", ""),
        ("POST", ""),
        ("GET", "/1"),
        ("PATCH", "/1"),
        ("DELETE", "/1"),
        ("POST", "/1/invitations"),
        ("GET", "/1/invitations"),
        ("GET", "/invitations/me"),
        ("POST", "/invitations/1/accept"),
        ("POST", "/invitations/1/reject"),
    ],
)
def test_authentication_required(client, method, path):
    kwargs = {}

    if method == "POST" and path == "":
        kwargs["json"] = {"name": "Test"}

    elif method == "PATCH":
        kwargs["json"] = {"name": "Test"}

    elif method == "POST" and path == "/1/invitations":
        kwargs["json"] = {"email": "friend@example.com"}

    elif method == "POST" and path.endswith(
        ("/accept", "/reject")
    ):
        kwargs["json"] = {
            "created_at": "2026-12-22T12:00:00+00:00"
        }

    response = client.request(
        method, BASE + path, **kwargs
    )

    assert response.status_code == 401


def test_send_invitation(client, accounts):
    owner = accounts["Owner"]
    friend = accounts["Friend"]
    group = create_group(client, owner)

    response = invite(client, group, owner, friend)

    assert response.status_code == 201, response.text

    invitation = response.json()["data"]

    assert invitation["status"] == "pending"
    assert invitation["invitee_id"] == friend["id"]
    assert invitation["inviter_id"] == owner["id"]
    assert invitation["responded_at"] is None

    response = client.get(
        f"{BASE}/{group['id']}",
        headers=friend["headers"],
    )

    assert response.status_code == 404


def test_invitation_lists(client, accounts):
    owner = accounts["Owner"]
    friend = accounts["Friend"]
    outsider = accounts["Outsider"]

    group = create_group(client, owner)

    invitation = invite(
        client, group, owner, friend
    ).json()["data"]

    sent = client.get(
        f"{BASE}/{group['id']}/invitations",
        headers=owner["headers"],
    )

    received = client.get(
        f"{BASE}/invitations/me",
        headers=friend["headers"],
    )

    unrelated = client.get(
        f"{BASE}/invitations/me",
        headers=outsider["headers"],
    )

    assert sent.status_code == 200
    assert received.status_code == 200
    assert unrelated.status_code == 200

    assert sent.json()["data"][0]["id"] == invitation["id"]
    assert received.json()["data"][0]["id"] == invitation["id"]
    assert unrelated.json()["data"] == []


def test_accept_invitation(client, accounts):
    owner = accounts["Owner"]
    friend = accounts["Friend"]
    group = create_group(client, owner)

    invitation = invite(
        client, group, owner, friend
    ).json()["data"]

    response = respond(
        client, invitation, friend, "accept"
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"]["status"] == "accepted"
    assert response.json()["data"]["responded_at"] is not None

    detail = client.get(
        f"{BASE}/{group['id']}",
        headers=friend["headers"],
    )

    assert detail.status_code == 200

    data = detail.json()["data"]

    assert data["member_count"] == 2
    assert data["is_owner"] is False
    assert {m["user_id"] for m in data["members"]} == {
        owner["id"], friend["id"]
    }

    groups = client.get(BASE, headers=friend["headers"])

    assert groups.json()["data"][0]["id"] == group["id"]


def test_reject_and_reinvite(client, accounts):
    owner = accounts["Owner"]
    friend = accounts["Friend"]
    group = create_group(client, owner)

    invitation = invite(
        client, group, owner, friend
    ).json()["data"]

    response = respond(
        client, invitation, friend, "reject"
    )

    assert response.status_code == 200
    assert response.json()["data"]["status"] == "rejected"

    groups = client.get(BASE, headers=friend["headers"])

    assert groups.json()["data"] == []

    repeated = invite(client, group, owner, friend)

    assert repeated.status_code == 201

    data = repeated.json()["data"]

    assert data["id"] == invitation["id"]
    assert data["status"] == "pending"
    assert data["responded_at"] is None


def test_duplicate_pending_invitation(client, accounts):
    owner = accounts["Owner"]
    friend = accounts["Friend"]
    group = create_group(client, owner)

    assert invite(client, group, owner, friend).status_code == 201

    response = invite(client, group, owner, friend)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVITATION_ALREADY_PENDING"


def test_self_invitation(client, accounts):
    owner = accounts["Owner"]
    group = create_group(client, owner)

    response = invite(client, group, owner, owner)

    assert response.status_code == 422


def test_unknown_invitee(client, accounts):
    owner = accounts["Owner"]
    group = create_group(client, owner)

    response = client.post(
        f"{BASE}/{group['id']}/invitations",
        headers=owner["headers"],
        json={"email": "unknown@example.com"},
    )

    assert response.status_code == 404


@pytest.mark.parametrize("decision", ["accept", "reject"])
def test_other_users_cannot_respond(client, accounts, decision):
    owner = accounts["Owner"]
    friend = accounts["Friend"]
    outsider = accounts["Outsider"]
    group = create_group(client, owner)

    invitation = invite(
        client, group, owner, friend
    ).json()["data"]

    for account in [owner, outsider]:
        response = respond(
            client, invitation, account, decision
        )

        assert response.status_code == 404


@pytest.mark.parametrize("decision", ["accept", "reject"])
def test_repeated_response(client, accounts, decision):
    owner = accounts["Owner"]
    friend = accounts["Friend"]
    group = create_group(client, owner)

    invitation = invite(
        client, group, owner, friend
    ).json()["data"]

    assert respond(
        client, invitation, friend, decision
    ).status_code == 200

    assert respond(
        client, invitation, friend, decision
    ).status_code == 409


def test_member_permissions(client, accounts):
    owner = accounts["Owner"]
    friend = accounts["Friend"]
    outsider = accounts["Outsider"]
    group = create_group(client, owner)

    invitation = invite(
        client, group, owner, friend
    ).json()["data"]

    assert respond(
        client, invitation, friend, "accept"
    ).status_code == 200

    url = f"{BASE}/{group['id']}"

    assert client.patch(
        url,
        headers=friend["headers"],
        json={"name": "Unauthorized"},
    ).status_code == 403

    assert client.delete(
        url, headers=friend["headers"]
    ).status_code == 403

    assert invite(
        client, group, friend, outsider
    ).status_code == 403

    assert client.get(
        url + "/invitations",
        headers=friend["headers"],
    ).status_code == 403

    assert invite(
        client, group, owner, friend
    ).status_code == 409


def test_case_insensitive_invitation_email(client, accounts):
    owner = accounts["Owner"]
    friend = accounts["Friend"]
    group = create_group(client, owner)

    response = client.post(
        f"{BASE}/{group['id']}/invitations",
        headers=owner["headers"],
        json={"email": "  " + friend["email"].upper() + "  "},
    )

    assert response.status_code == 201


def test_group_capacity(client, accounts):
    owner = accounts["Owner"]
    friend = accounts["Friend"]
    outsider = accounts["Outsider"]
    group = create_group(client, owner)

    invitation = invite(
        client, group, owner, friend
    ).json()["data"]

    with SessionLocal() as db:
        for i in range(49):
            user = User(
                name=f"Capacity User {i}",
                email=f"capacity{i}@example.com",
                password_hash="test",
            )

            db.add(user)
            db.flush()

            db.add(
                GroupMember(
                    group_id=group["id"],
                    user_id=user.id,
                )
            )

        db.commit()

    response = respond(
        client, invitation, friend, "accept"
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "GROUP_FULL"

    response = invite(client, group, owner, outsider)

    assert response.status_code == 409

    with SessionLocal() as db:
        assert db.query(GroupMember).filter_by(
            group_id=group["id"]
        ).count() == 50

        assert db.get(
            GroupInvitation, invitation["id"]
        ).status == "pending"


def test_delete_group_cascades(client, accounts):
    owner = accounts["Owner"]
    friend = accounts["Friend"]
    group = create_group(client, owner)

    invitation = invite(
        client, group, owner, friend
    ).json()["data"]

    assert respond(
        client, invitation, friend, "accept"
    ).status_code == 200

    assert client.delete(
        f"{BASE}/{group['id']}",
        headers=owner["headers"],
    ).status_code == 204

    with SessionLocal() as db:
        assert db.get(Group, group["id"]) is None

        assert db.query(GroupMember).filter_by(
            group_id=group["id"]
        ).count() == 0

        assert db.query(GroupInvitation).filter_by(
            group_id=group["id"]
        ).count() == 0

        assert db.get(User, friend["id"]) is not None
        assert db.get(User, owner["id"]) is not None



@pytest.mark.parametrize(
    "decisions",
    [
        ("accept", "accept"),
        ("accept", "reject"),
    ],
)
def test_concurrent_invitation_response(
    client, accounts, decisions
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    owner = accounts["Owner"]
    friend = accounts["Friend"]
    group = create_group(client, owner)

    invitation = invite(
        client, group, owner, friend
    ).json()["data"]

    barrier = Barrier(2)

    def worker(decision):
        barrier.wait(timeout=10)
        return respond(
            client,
            invitation,
            friend,
            decision,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(worker, decision)
            for decision in decisions
        ]
        responses = [
            future.result(timeout=30)
            for future in futures
        ]

    assert sorted(
        response.status_code for response in responses
    ) == [200, 409]

    with SessionLocal() as db:
        saved = db.get(
            GroupInvitation, invitation["id"]
        )

        assert saved.status in {"accepted", "rejected"}
        assert saved.responded_at is not None

        count = db.query(GroupMember).filter_by(
            group_id=group["id"],
            user_id=friend["id"],
        ).count()

        assert count == (
            1 if saved.status == "accepted" else 0
        )


def test_concurrent_duplicate_invitation(client, accounts):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    owner = accounts["Owner"]
    friend = accounts["Friend"]
    group = create_group(client, owner)

    barrier = Barrier(2)

    def worker():
        barrier.wait(timeout=10)
        return invite(client, group, owner, friend)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(worker)
            for _ in range(2)
        ]
        responses = [
            future.result(timeout=30)
            for future in futures
        ]

    assert sorted(
        response.status_code for response in responses
    ) == [201, 409]

    with SessionLocal() as db:
        assert db.query(GroupInvitation).filter_by(
            group_id=group["id"],
            invitee_id=friend["id"],
        ).count() == 1


def test_concurrent_last_group_seat(client, accounts):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    owner = accounts["Owner"]
    friend = accounts["Friend"]
    outsider = accounts["Outsider"]

    group = create_group(client, owner)

    first = invite(
        client, group, owner, friend
    ).json()["data"]

    second = invite(
        client, group, owner, outsider
    ).json()["data"]

    with SessionLocal() as db:
        for i in range(48):
            user = User(
                name=f"Concurrent User {i}",
                email=f"concurrent{i}@example.com",
                password_hash="test",
            )

            db.add(user)
            db.flush()

            db.add(
                GroupMember(
                    group_id=group["id"],
                    user_id=user.id,
                )
            )

        db.commit()

    barrier = Barrier(2)

    def worker(invitation_id, account):
        barrier.wait(timeout=10)

        invitation = next(
            item for item in (first, second)
            if item["id"] == invitation_id
        )

        return respond(
            client,
            invitation,
            account,
            "accept",
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(worker, first["id"], friend),
            pool.submit(worker, second["id"], outsider),
        ]

        responses = [
            future.result(timeout=30)
            for future in futures
        ]

    assert sorted(
        response.status_code for response in responses
    ) == [200, 409]

    with SessionLocal() as db:
        assert db.query(GroupMember).filter_by(
            group_id=group["id"]
        ).count() == 50

        invitations = db.query(GroupInvitation).filter_by(
            group_id=group["id"]
        ).all()

        assert sorted(
            item.status for item in invitations
        ) == ["accepted", "pending"]

@pytest.mark.parametrize("decision", ["accept", "reject"])
def test_stale_invitation_response(client, accounts, decision):
    owner = accounts["Owner"]
    friend = accounts["Friend"]

    group = create_group(client, owner)

    first = invite(
        client, group, owner, friend
    ).json()["data"]

    assert respond(
        client, first, friend, "reject"
    ).status_code == 200

    repeated = invite(
        client, group, owner, friend
    )

    assert repeated.status_code == 201

    current = repeated.json()["data"]

    assert current["id"] == first["id"]
    assert current["status"] == "pending"
    assert current["created_at"] != first["created_at"]

    stale = respond(
        client, first, friend, decision
    )

    assert stale.status_code == 409, (
        "A stale invitation response modified a reissued invitation."
    )

    assert stale.json()["error"]["code"] == "STALE_INVITATION"

    received = client.get(
        f"{BASE}/invitations/me",
        headers=friend["headers"],
    )

    assert received.status_code == 200

    invitations = received.json()["data"]

    saved = next(
        item for item in invitations
        if item["id"] == current["id"]
    )

    assert saved["status"] == "pending"
    assert saved["responded_at"] is None

    groups = client.get(
        BASE, headers=friend["headers"]
    )

    assert groups.status_code == 200
    assert groups.json()["data"] == []


@pytest.mark.parametrize("decision", ["accept", "reject"])
@pytest.mark.parametrize(
    "payload",
    [
        None,
        {},
        {"created_at": "invalid"},
        {"created_at": "2026-12-22T12:00:00"},
        {
            "created_at": "2026-12-22T12:00:00+00:00",
            "unexpected": True,
        },
    ],
)
def test_invalid_invitation_version_payload(
    client, accounts, decision, payload
):
    owner = accounts["Owner"]
    friend = accounts["Friend"]
    group = create_group(client, owner)

    invitation = invite(
        client, group, owner, friend
    ).json()["data"]

    kwargs = {"headers": friend["headers"]}

    if payload is not None:
        kwargs["json"] = payload

    response = client.post(
        f"{BASE}/invitations/{invitation['id']}/{decision}",
        **kwargs,
    )

    assert response.status_code == 422, response.text

    received = client.get(
        f"{BASE}/invitations/me",
        headers=friend["headers"],
    )

    assert received.status_code == 200

    saved = received.json()["data"][0]

    assert saved["status"] == "pending"
    assert saved["responded_at"] is None
    assert saved["created_at"] == invitation["created_at"]

    groups = client.get(
        BASE, headers=friend["headers"]
    )

    assert groups.status_code == 200
    assert groups.json()["data"] == []


@pytest.mark.parametrize("decision", ["accept", "reject"])
def test_current_reissued_invitation_response(
    client, accounts, decision
):
    owner = accounts["Owner"]
    friend = accounts["Friend"]
    group = create_group(client, owner)

    first = invite(
        client, group, owner, friend
    ).json()["data"]

    assert respond(
        client, first, friend, "reject"
    ).status_code == 200

    current = invite(
        client, group, owner, friend
    ).json()["data"]

    assert current["id"] == first["id"]
    assert current["created_at"] != first["created_at"]

    response = respond(
        client, current, friend, decision
    )

    assert response.status_code == 200, response.text

    expected = (
        "accepted" if decision == "accept" else "rejected"
    )

    assert response.json()["data"]["status"] == expected
    assert response.json()["data"]["responded_at"] is not None

    groups = client.get(
        BASE, headers=friend["headers"]
    )

    assert groups.status_code == 200

    expected_ids = (
        [group["id"]] if decision == "accept" else []
    )

    assert [
        item["id"] for item in groups.json()["data"]
    ] == expected_ids


def test_invitation_version_timezone_equivalence(
    client, accounts
):
    from datetime import datetime, timedelta, timezone

    owner = accounts["Owner"]
    friend = accounts["Friend"]
    group = create_group(client, owner)

    invitation = invite(
        client, group, owner, friend
    ).json()["data"]

    original = datetime.fromisoformat(
        invitation["created_at"]
    )

    equivalent = original.astimezone(
        timezone(timedelta(hours=3))
    )

    assert equivalent == original

    response = client.post(
        f"{BASE}/invitations/{invitation['id']}/accept",
        headers=friend["headers"],
        json={"created_at": equivalent.isoformat()},
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"]["status"] == "accepted"


def test_reissued_invitation_version_is_monotonic(
    client, accounts, monkeypatch
):
    from datetime import datetime, timedelta
    from app.api.routes import groups as groups_router

    owner = accounts["Owner"]
    friend = accounts["Friend"]
    group = create_group(client, owner)

    first = invite(
        client, group, owner, friend
    ).json()["data"]

    assert respond(
        client, first, friend, "reject"
    ).status_code == 200

    previous = datetime.fromisoformat(
        first["created_at"]
    )

    monkeypatch.setattr(
        groups_router,
        "_now",
        lambda: previous - timedelta(days=1),
    )

    response = invite(
        client, group, owner, friend
    )

    assert response.status_code == 201, response.text

    current = response.json()["data"]

    version = datetime.fromisoformat(
        current["created_at"]
    )

    assert current["id"] == first["id"]
    assert version > previous
    assert current["status"] == "pending"
    assert current["responded_at"] is None
