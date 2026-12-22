from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import Category, Event, GroupEvent


BASE = "/api/groups"
CALENDAR = "/api/users/me/calendar"
FAVORITES = "/api/users/me/favorites"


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
        for name in ("Owner", "Friend", "Outsider")
    }


@pytest.fixture
def events(client):
    with SessionLocal() as db:
        category = Category(name="konser")
        db.add(category)
        db.flush()

        start = datetime(2035, 6, 15, 18, 0)

        rows = [
            Event(
                title=f"Calendar Event {i}",
                category_id=category.id,
                start_date=start + timedelta(hours=i),
                end_date=start + timedelta(hours=i + 1),
                price=100,
                source="manual",
                sold_out=False,
                total_seats=20,
                available_seats=10,
            )
            for i in range(3)
        ]

        db.add_all(rows)
        db.flush()
        ids = [row.id for row in rows]
        db.commit()

    return ids


def create_group(client, owner, name="Calendar Group"):
    response = client.post(
        BASE,
        headers=owner["headers"],
        json={"name": name},
    )

    assert response.status_code == 201, response.text
    return response.json()["data"]["id"]


def invite(client, group_id, owner, friend):
    response = client.post(
        f"{BASE}/{group_id}/invitations",
        headers=owner["headers"],
        json={"email": friend["email"]},
    )

    assert response.status_code == 201, response.text
    return response.json()["data"]


def respond(client, invitation, account, decision):
    response = client.post(
        f"{BASE}/invitations/{invitation['id']}/{decision}",
        headers=account["headers"],
        json={"created_at": invitation["created_at"]},
    )

    assert response.status_code == 200, response.text


@pytest.fixture
def group(client, accounts):
    return create_group(client, accounts["Owner"])


@pytest.fixture
def joined_group(client, accounts, group):
    invitation = invite(
        client, group, accounts["Owner"], accounts["Friend"]
    )

    respond(client, invitation, accounts["Friend"], "accept")
    return group


def select_event(client, group_id, account, event_id):
    return client.post(
        f"{BASE}/{group_id}/events",
        headers=account["headers"],
        json={"event_id": event_id},
    )


def remove_event(client, group_id, account, event_id):
    return client.delete(
        f"{BASE}/{group_id}/events/{event_id}",
        headers=account["headers"],
    )


def selected(client, group_id, account, **params):
    response = client.get(
        f"{BASE}/{group_id}/events",
        headers=account["headers"],
        params=params,
    )

    assert response.status_code == 200, response.text
    return response.json()


def calendar(client, account, **params):
    response = client.get(
        CALENDAR,
        headers=account["headers"],
        params=params,
    )

    assert response.status_code == 200, response.text
    return response.json()


def calendar_ids(client, account, **params):
    return [
        event["id"]
        for event in calendar(client, account, **params)["data"]
    ]


def favorite(client, account, event_id):
    response = client.post(
        f"{FAVORITES}/{event_id}",
        headers=account["headers"],
    )

    assert response.status_code == 201, response.text


def assert_error(response, status, code):
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code


def test_owner_selects_event(client, accounts, group, events):
    owner = accounts["Owner"]

    response = select_event(client, group, owner, events[0])

    assert response.status_code == 201, response.text
    data = response.json()["data"]

    assert data["group_id"] == group
    assert data["event_id"] == events[0]
    assert data["event"]["id"] == events[0]
    assert data["created_at"]
    assert data["event"]["available_seats"] == 10

    with SessionLocal() as db:
        row = db.query(GroupEvent).one()
        assert row.group_id == group
        assert row.event_id == events[0]

        event = db.get(Event, events[0])
        assert event.available_seats == 10


def test_member_lists_selected_events(
    client, accounts, joined_group, events
):
    assert select_event(
        client, joined_group, accounts["Owner"], events[0]
    ).status_code == 201

    result = selected(
        client, joined_group, accounts["Friend"]
    )

    assert result["pagination"]["total"] == 1
    assert result["data"][0]["event_id"] == events[0]


def test_duplicate_selection(client, accounts, group, events):
    owner = accounts["Owner"]

    assert select_event(
        client, group, owner, events[0]
    ).status_code == 201

    assert_error(
        select_event(client, group, owner, events[0]),
        409,
        "GROUP_EVENT_ALREADY_SELECTED",
    )

    assert selected(
        client, group, owner
    )["pagination"]["total"] == 1


def test_unknown_event(client, accounts, group):
    assert_error(
        select_event(client, group, accounts["Owner"], 999999),
        404,
        "EVENT_NOT_FOUND",
    )


def test_remove_selection(client, accounts, group, events):
    owner = accounts["Owner"]

    assert select_event(
        client, group, owner, events[0]
    ).status_code == 201

    response = remove_event(client, group, owner, events[0])

    assert response.status_code == 204
    assert response.content == b""
    assert selected(client, group, owner)["data"] == []

    assert_error(
        remove_event(client, group, owner, events[0]),
        404,
        "GROUP_EVENT_NOT_FOUND",
    )

    with SessionLocal() as db:
        assert db.get(Event, events[0]) is not None


@pytest.mark.parametrize("payload", [
    {},
    {"event_id": 0},
    {"event_id": -1},
    {"event_id": "1"},
    {"event_id": True},
    {"event_id": 1.5},
    {"event_id": None},
    {"event_id": 1, "unexpected": True},
])
def test_invalid_selection(client, accounts, group, payload):
    response = client.post(
        f"{BASE}/{group}/events",
        headers=accounts["Owner"]["headers"],
        json=payload,
    )

    assert response.status_code == 422


@pytest.mark.parametrize("method,path", [
    ("POST", "/api/groups/1/events"),
    ("GET", "/api/groups/1/events"),
    ("DELETE", "/api/groups/1/events/1"),
    ("GET", CALENDAR),
])
def test_authentication_required(client, method, path):
    kwargs = {"json": {"event_id": 1}} if method == "POST" else {}

    response = client.request(method, path, **kwargs)
    assert response.status_code == 401


def test_member_cannot_modify(
    client, accounts, joined_group, events
):
    owner = accounts["Owner"]
    friend = accounts["Friend"]

    assert select_event(
        client, joined_group, owner, events[0]
    ).status_code == 201

    assert_error(
        select_event(client, joined_group, friend, events[1]),
        403,
        "GROUP_OWNER_REQUIRED",
    )

    assert_error(
        remove_event(client, joined_group, friend, events[0]),
        403,
        "GROUP_OWNER_REQUIRED",
    )

    assert calendar_ids(client, friend) == [events[0]]


def test_outsider_cannot_access(
    client, accounts, group, events
):
    outsider = accounts["Outsider"]

    assert select_event(
        client, group, accounts["Owner"], events[0]
    ).status_code == 201

    assert_error(
        client.get(
            f"{BASE}/{group}/events",
            headers=outsider["headers"],
        ),
        404,
        "GROUP_NOT_FOUND",
    )

    assert_error(
        select_event(client, group, outsider, events[1]),
        404,
        "GROUP_NOT_FOUND",
    )

    assert_error(
        remove_event(client, group, outsider, events[0]),
        404,
        "GROUP_NOT_FOUND",
    )

    assert calendar_ids(client, outsider) == []


@pytest.mark.parametrize("decision", ["pending", "reject"])
def test_unaccepted_invitation_has_no_access(
    client, accounts, group, events, decision
):
    owner = accounts["Owner"]
    friend = accounts["Friend"]

    invitation = invite(client, group, owner, friend)

    if decision == "reject":
        respond(client, invitation, friend, "reject")

    assert select_event(
        client, group, owner, events[0]
    ).status_code == 201

    assert calendar_ids(client, friend) == []

    assert_error(
        client.get(
            f"{BASE}/{group}/events",
            headers=friend["headers"],
        ),
        404,
        "GROUP_NOT_FOUND",
    )


def test_empty_calendar(client, accounts):
    result = calendar(client, accounts["Owner"])

    assert result["data"] == []
    assert result["meta"]["total"] == 0


def test_favorites_preserved(client, accounts, events):
    owner = accounts["Owner"]

    favorite(client, owner, events[0])

    result = calendar(client, owner)

    assert result["meta"]["total"] == 1
    assert result["data"][0]["id"] == events[0]

    favorites = client.get(
        FAVORITES, headers=owner["headers"]
    ).json()

    assert result["data"] == favorites["data"]


def test_selected_events_reach_members(
    client, accounts, joined_group, events
):
    assert select_event(
        client, joined_group, accounts["Owner"], events[0]
    ).status_code == 201

    for name in ("Owner", "Friend"):
        assert calendar_ids(
            client, accounts[name]
        ) == [events[0]]

    assert calendar_ids(client, accounts["Outsider"]) == []


def test_new_member_receives_existing_selection(
    client, accounts, group, events
):
    owner = accounts["Owner"]
    friend = accounts["Friend"]

    assert select_event(
        client, group, owner, events[0]
    ).status_code == 201

    invitation = invite(client, group, owner, friend)

    assert calendar_ids(client, friend) == []

    respond(client, invitation, friend, "accept")

    assert calendar_ids(client, friend) == [events[0]]


def test_favorite_and_group_deduplication(
    client, accounts, joined_group, events
):
    friend = accounts["Friend"]

    favorite(client, friend, events[0])

    assert select_event(
        client, joined_group, accounts["Owner"], events[0]
    ).status_code == 201

    result = calendar(client, friend)

    assert result["meta"]["total"] == 1
    assert len(result["data"]) == 1
    assert result["data"][0]["id"] == events[0]


def test_multiple_groups_deduplication(
    client, accounts, group, events
):
    owner = accounts["Owner"]
    second = create_group(client, owner, "Second Group")

    for group_id in (group, second):
        assert select_event(
            client, group_id, owner, events[0]
        ).status_code == 201

    assert calendar_ids(client, owner) == [events[0]]

    assert remove_event(
        client, group, owner, events[0]
    ).status_code == 204

    assert calendar_ids(client, owner) == [events[0]]

    assert remove_event(
        client, second, owner, events[0]
    ).status_code == 204

    assert calendar_ids(client, owner) == []


def test_removal_updates_all_calendars(
    client, accounts, joined_group, events
):
    owner = accounts["Owner"]
    friend = accounts["Friend"]

    assert select_event(
        client, joined_group, owner, events[0]
    ).status_code == 201

    assert calendar_ids(client, friend) == [events[0]]

    assert remove_event(
        client, joined_group, owner, events[0]
    ).status_code == 204

    assert calendar_ids(client, owner) == []
    assert calendar_ids(client, friend) == []


def test_favorite_survives_group_removal(
    client, accounts, joined_group, events
):
    owner = accounts["Owner"]
    friend = accounts["Friend"]

    favorite(client, friend, events[0])

    assert select_event(
        client, joined_group, owner, events[0]
    ).status_code == 201

    assert remove_event(
        client, joined_group, owner, events[0]
    ).status_code == 204

    assert calendar_ids(client, friend) == [events[0]]
    assert calendar_ids(client, owner) == []


def test_group_event_survives_unfavorite(
    client, accounts, group, events
):
    owner = accounts["Owner"]

    favorite(client, owner, events[0])

    assert select_event(
        client, group, owner, events[0]
    ).status_code == 201

    response = client.delete(
        f"{FAVORITES}/{events[0]}",
        headers=owner["headers"],
    )

    assert response.status_code == 204
    assert calendar_ids(client, owner) == [events[0]]


def test_calendar_pagination_and_order(
    client, accounts, group, events
):
    owner = accounts["Owner"]

    for event_id in reversed(events):
        assert select_event(
            client, group, owner, event_id
        ).status_code == 201

    first = calendar(client, owner, page=1, limit=2)
    second = calendar(client, owner, page=2, limit=2)
    third = calendar(client, owner, page=3, limit=2)

    assert first["meta"] == {
        "total": 3, "page": 1, "limit": 2
    }

    assert [e["id"] for e in first["data"]] == events[:2]
    assert [e["id"] for e in second["data"]] == events[2:]
    assert third["data"] == []

    assert first["data"][0]["category"]["name"] == "konser"
    assert "venue" in first["data"][0]
    assert "start_date" in first["data"][0]


def test_group_event_pagination(
    client, accounts, group, events
):
    owner = accounts["Owner"]

    for event_id in reversed(events):
        assert select_event(
            client, group, owner, event_id
        ).status_code == 201

    first = selected(client, group, owner, page=1, limit=2)
    second = selected(client, group, owner, page=2, limit=2)

    assert first["pagination"]["total"] == 3
    assert first["pagination"]["total_pages"] == 2

    assert [
        e["event_id"] for e in first["data"]
    ] == events[:2]

    assert [
        e["event_id"] for e in second["data"]
    ] == events[2:]


@pytest.mark.parametrize("params", [
    {"page": 0},
    {"page": -1},
    {"limit": 0},
    {"limit": 101},
])
def test_invalid_calendar_pagination(client, accounts, params):
    response = client.get(
        CALENDAR,
        headers=accounts["Owner"]["headers"],
        params=params,
    )

    assert response.status_code == 422


def test_cross_group_isolation(client, accounts, group, events):
    owner = accounts["Owner"]
    outsider = accounts["Outsider"]

    other_group = create_group(client, outsider, "Private Group")

    assert select_event(
        client, group, owner, events[0]
    ).status_code == 201

    assert select_event(
        client, other_group, outsider, events[1]
    ).status_code == 201

    assert calendar_ids(client, owner) == [events[0]]
    assert calendar_ids(client, outsider) == [events[1]]


def test_database_unique_constraint(
    client, accounts, group, events
):
    assert select_event(
        client, group, accounts["Owner"], events[0]
    ).status_code == 201

    with SessionLocal() as db:
        db.add(GroupEvent(group_id=group, event_id=events[0]))

        with pytest.raises(IntegrityError):
            db.commit()

        db.rollback()
        assert db.query(GroupEvent).count() == 1


@pytest.mark.parametrize("missing", ["group", "event"])
def test_database_foreign_key(
    client, accounts, group, events, missing
):
    with SessionLocal() as db:
        db.add(GroupEvent(
            group_id=999999 if missing == "group" else group,
            event_id=999999 if missing == "event" else events[0],
        ))

        with pytest.raises(IntegrityError):
            db.commit()

        db.rollback()


def test_group_deletion_cascade(
    client, accounts, joined_group, events
):
    owner = accounts["Owner"]

    assert select_event(
        client, joined_group, owner, events[0]
    ).status_code == 201

    response = client.delete(
        f"{BASE}/{joined_group}",
        headers=owner["headers"],
    )

    assert response.status_code == 204

    with SessionLocal() as db:
        assert db.query(GroupEvent).count() == 0
        assert db.get(Event, events[0]) is not None

    assert calendar_ids(client, owner) == []
    assert calendar_ids(client, accounts["Friend"]) == []


def test_event_deletion_cascade(
    client, accounts, group, events
):
    owner = accounts["Owner"]

    assert select_event(
        client, group, owner, events[0]
    ).status_code == 201

    favorite(client, owner, events[0])

    with SessionLocal() as db:
        db.delete(db.get(Event, events[0]))
        db.commit()

        assert db.query(GroupEvent).count() == 0

    assert calendar_ids(client, owner) == []


def test_concurrent_duplicate_selection(
    client, accounts, group, events
):
    owner = accounts["Owner"]

    def request():
        return select_event(
            client, group, owner, events[0]
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: request(), range(2)))

    assert sorted(results) == [201, 409]

    with SessionLocal() as db:
        assert db.query(GroupEvent).count() == 1
