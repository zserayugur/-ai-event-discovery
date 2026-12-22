"""Integration tests for persistent group availability."""

from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal
from app.models import (
    GroupMemberAvailability,
    Category,
    Event,
    Venue,
)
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


TURKEY_TZ = timezone(timedelta(hours=3))


def interval(start=18, end=22):
    return {
        "start": f"2035-06-15T{start:02d}:00:00+03:00",
        "end": f"2035-06-15T{end:02d}:00:00+03:00",
    }


def url(group, endpoint="me"):
    return (
        f"/api/groups/{group['id']}"
        f"/availability/{endpoint}"
    )


def save(client, group, account, intervals):
    return client.put(
        url(group),
        headers=account["headers"],
        json={"intervals": intervals},
    )


def read(client, group, account, endpoint="me"):
    return client.get(
        url(group, endpoint),
        headers=account["headers"],
    )


def data(response):
    assert response.status_code == 200, response.text
    return response.json()["data"]


@pytest.fixture
def group(client, accounts):
    return create_group(client, accounts["Owner"])


@pytest.fixture
def joined_group(client, accounts, group):
    response = invite(
        client,
        group,
        accounts["Owner"],
        accounts["Friend"],
    )

    assert response.status_code == 201

    invitation = response.json()["data"]

    response = respond(
        client,
        invitation,
        accounts["Friend"],
        "accept",
    )

    assert response.status_code == 200

    return group


def test_empty_availability(client, accounts, group):
    result = data(read(
        client, group, accounts["Owner"]
    ))

    assert result["intervals"] == []
    assert result["interval_count"] == 0
    assert result["has_availability"] is False


def test_save_and_read(client, accounts, group):
    owner = accounts["Owner"]

    saved = data(save(
        client, group, owner, [interval()]
    ))

    loaded = data(read(client, group, owner))

    assert saved == loaded
    assert loaded["interval_count"] == 1
    assert loaded["has_availability"] is True
    assert loaded["intervals"][0]["duration_minutes"] == 240
    assert loaded["timezone"] == "Europe/Istanbul"


def test_utc_storage(client, accounts, group):
    data(save(
        client,
        group,
        accounts["Owner"],
        [interval()],
    ))

    with SessionLocal() as db:
        row = db.query(GroupMemberAvailability).one()

        start = row.start_at
        end = row.end_at

        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)

        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)

        assert start.astimezone(timezone.utc).hour == 15
        assert end.astimezone(timezone.utc).hour == 19


def test_timezone_normalization(client, accounts, group):
    result = data(save(
        client,
        group,
        accounts["Owner"],
        [{
            "start": "2035-06-15T15:00:00Z",
            "end": "2035-06-15T19:00:00Z",
        }],
    ))

    assert result["intervals"][0]["start"] == interval()["start"]
    assert result["intervals"][0]["end"] == interval()["end"]


def test_naive_datetime(client, accounts, group):
    result = data(save(
        client,
        group,
        accounts["Owner"],
        [{
            "start": "2035-06-15T18:00:00",
            "end": "2035-06-15T22:00:00",
        }],
    ))

    assert result["intervals"][0]["start"] == interval()["start"]


def test_merge_intervals(client, accounts, group):
    result = data(save(
        client,
        group,
        accounts["Owner"],
        [
            interval(18, 20),
            interval(19, 21),
            interval(21, 22),
            interval(18, 20),
        ],
    ))

    assert result["interval_count"] == 1
    assert result["intervals"][0]["duration_minutes"] == 240


def test_replace_availability(client, accounts, group):
    owner = accounts["Owner"]

    data(save(client, group, owner, [interval()]))

    result = data(save(
        client, group, owner, [interval(10, 12)]
    ))

    assert result["interval_count"] == 1

    loaded = data(read(client, group, owner))

    assert loaded["intervals"][0]["start"] == interval(10, 12)["start"]

    with SessionLocal() as db:
        assert db.query(GroupMemberAvailability).count() == 1


def test_clear_availability(client, accounts, group):
    owner = accounts["Owner"]

    data(save(client, group, owner, [interval()]))
    data(save(client, group, owner, []))

    assert data(read(
        client, group, owner
    ))["intervals"] == []

    with SessionLocal() as db:
        assert db.query(GroupMemberAvailability).count() == 0


@pytest.mark.parametrize("start,end", [
    (20, 18),
    (18, 18),
])
def test_invalid_interval(client, accounts, group, start, end):
    owner = accounts["Owner"]

    data(save(client, group, owner, [interval()]))

    response = save(
        client, group, owner, [interval(start, end)]
    )

    assert response.status_code == 422

    loaded = data(read(client, group, owner))

    assert loaded["intervals"][0]["start"] == interval()["start"]


def test_interval_limit(client, accounts, group):
    response = save(
        client,
        group,
        accounts["Owner"],
        [interval()] * 31,
    )

    assert response.status_code == 422


@pytest.mark.parametrize("endpoint", [
    "me",
    "common",
    "events",
])
def test_unauthenticated_read(client, group, endpoint):
    response = client.get(url(group, endpoint))
    assert response.status_code == 401


def test_unauthenticated_write(client, group):
    response = client.put(
        url(group),
        json={"intervals": [interval()]},
    )

    assert response.status_code == 401


@pytest.mark.parametrize("endpoint", [
    "me",
    "common",
    "events",
])
def test_outsider_read(client, accounts, group, endpoint):
    response = read(
        client,
        group,
        accounts["Outsider"],
        endpoint,
    )

    assert response.status_code == 404


def test_outsider_write(client, accounts, group):
    response = save(
        client,
        group,
        accounts["Outsider"],
        [interval()],
    )

    assert response.status_code == 404


def test_pending_invitation_excluded(client, accounts, group):
    response = invite(
        client,
        group,
        accounts["Owner"],
        accounts["Friend"],
    )

    assert response.status_code == 201

    result = data(read(
        client,
        group,
        accounts["Owner"],
        "common",
    ))

    assert result["participant_count"] == 1
    assert result["status"] == "insufficient_members"

    response = save(
        client,
        group,
        accounts["Friend"],
        [interval()],
    )

    assert response.status_code == 404


def test_single_member(client, accounts, group):
    owner = accounts["Owner"]

    data(save(client, group, owner, [interval()]))

    result = data(read(
        client, group, owner, "common"
    ))

    assert result["participant_count"] == 1
    assert result["status"] == "insufficient_members"
    assert result["common_intervals"] == []


def test_missing_member(client, accounts, joined_group):
    owner = accounts["Owner"]

    data(save(
        client, joined_group, owner, [interval()]
    ))

    result = data(read(
        client, joined_group, owner, "common"
    ))

    assert result["participant_count"] == 2
    assert result["ready_member_count"] == 1
    assert result["missing_member_count"] == 1
    assert result["status"] == "waiting_for_members"
    assert result["has_common_availability"] is False


def test_common_availability(client, accounts, joined_group):
    owner = accounts["Owner"]
    friend = accounts["Friend"]

    data(save(
        client, joined_group, owner, [interval(18, 22)]
    ))

    data(save(
        client, joined_group, friend, [interval(19, 23)]
    ))

    result = data(read(
        client, joined_group, owner, "common"
    ))

    assert result["status"] == "available"
    assert result["participant_count"] == 2
    assert result["ready_member_count"] == 2
    assert result["all_members_ready"] is True
    assert result["total_common_minutes"] == 180

    common = result["common_intervals"]

    assert len(common) == 1
    assert common[0]["start"] == interval(19, 22)["start"]
    assert common[0]["end"] == interval(19, 22)["end"]

    assert result == data(read(
        client, joined_group, friend, "common"
    ))


def test_no_common_availability(client, accounts, joined_group):
    data(save(
        client,
        joined_group,
        accounts["Owner"],
        [interval(10, 12)],
    ))

    data(save(
        client,
        joined_group,
        accounts["Friend"],
        [interval(18, 22)],
    ))

    result = data(read(
        client,
        joined_group,
        accounts["Owner"],
        "common",
    ))

    assert result["all_members_ready"] is True
    assert result["status"] == "no_common_availability"
    assert result["common_intervals"] == []


def test_member_availability_isolation(client, accounts, joined_group):
    owner = accounts["Owner"]
    friend = accounts["Friend"]

    data(save(
        client, joined_group, owner, [interval(18, 22)]
    ))

    data(save(
        client, joined_group, friend, [interval(19, 23)]
    ))

    own = data(read(client, joined_group, owner))
    other = data(read(client, joined_group, friend))

    assert own["user_id"] == owner["id"]
    assert other["user_id"] == friend["id"]

    assert own["intervals"][0]["start"] == interval(18, 22)["start"]
    assert other["intervals"][0]["start"] == interval(19, 23)["start"]


def test_group_availability_isolation(client, accounts, group):
    owner = accounts["Owner"]

    second = create_group(client, owner, "Second Group")

    data(save(client, group, owner, [interval()]))

    assert data(read(
        client, second, owner
    ))["intervals"] == []


def test_group_delete_cascade(client, accounts, joined_group):
    owner = accounts["Owner"]
    friend = accounts["Friend"]

    data(save(client, joined_group, owner, [interval()]))
    data(save(client, joined_group, friend, [interval()]))

    response = client.delete(
        f"/api/groups/{joined_group['id']}",
        headers=owner["headers"],
    )

    assert response.status_code == 204

    with SessionLocal() as db:
        assert db.query(GroupMemberAvailability).count() == 0



@pytest.fixture
def event_scenario(client, accounts, joined_group):
    group = joined_group
    owner = accounts["Owner"]
    friend = accounts["Friend"]

    base = (
        datetime.now(TURKEY_TZ) + timedelta(days=10)
    ).replace(
        hour=18,
        minute=0,
        second=0,
        microsecond=0,
    )

    def window(start, end):
        return {
            "start": (
                base + timedelta(hours=start)
            ).isoformat(),
            "end": (
                base + timedelta(hours=end)
            ).isoformat(),
        }

    data(save(
        client, group, owner, [window(0, 4)]
    ))

    data(save(
        client, group, friend, [window(1, 5)]
    ))

    with SessionLocal() as db:
        category = Category(name="Konser")
        venue = Venue(
            name="Persistent Group Test Venue",
            city="Ankara",
        )
        other = Venue(
            name="Other City Venue",
            city="Istanbul",
        )

        db.add_all([category, venue, other])
        db.flush()

        category_id = category.id
        venue_id = venue.id
        other_id = other.id

        db.commit()

    def create_event(
        title="Group Event",
        start=1,
        end=2,
        available=10,
        capacity=20,
        sold_out=False,
        city="Ankara",
        source="manual",
    ):
        with SessionLocal() as db:
            event = Event(
                title=title,
                category_id=category_id,
                venue_id=(
                    venue_id
                    if city == "Ankara"
                    else other_id
                ),
                start_date=base + timedelta(hours=start),
                end_date=(
                    base + timedelta(hours=end)
                    if end is not None else None
                ),
                price=100,
                source=source,
                sold_out=sold_out,
                total_seats=capacity,
                available_seats=available,
            )

            db.add(event)
            db.commit()
            db.refresh(event)

            return event.id

    def request(params=None):
        response = client.get(
            url(group, "events"),
            headers=owner["headers"],
            params=params or {},
        )

        assert response.status_code == 200, response.text

        return response.json()

    return {
        "create": create_event,
        "request": request,
        "window": window,
        "group": group,
    }


def test_persistent_event_matching(event_scenario):
    create = event_scenario["create"]

    expected = create(
        title="Matching",
        start=1,
        end=3,
    )

    create(title="Too Early", start=0, end=2)
    create(title="Too Late", start=3, end=5)
    create(title="Sold Out", sold_out=True)
    create(title="Insufficient Seats", available=1)
    create(title="Unknown Duration", end=None)
    create(title="Invalid Duration", start=2, end=2)
    create(title="Other City", city="Istanbul")
    create(title="Past Event", start=-500, end=-499)

    result = event_scenario["request"]({"require_known_end": "true"})

    events = result["data"]["events"]

    assert [event["id"] for event in events] == [expected]
    assert events[0]["required_seats"] == 2
    assert events[0]["group_seat_status"] == "sufficient"
    assert result["data"]["participant_count"] == 2
    assert result["data"]["total_common_minutes"] == 180
    assert result["pagination"]["total"] == 1


def test_unknown_seats_option(event_scenario):
    create = event_scenario["create"]

    known = create(title="Known Seats")

    unknown = create(
        title="Unknown Seats",
        available=None,
        capacity=None,
    )

    result = event_scenario["request"]()

    statuses = {
        event["id"]: event["group_seat_status"]
        for event in result["data"]["events"]
    }

    assert statuses == {
        known: "sufficient",
        unknown: "unknown",
    }

    strict = event_scenario["request"]({
        "require_known_seats": True,
    })

    assert [
        event["id"]
        for event in strict["data"]["events"]
    ] == [known]


def test_persistent_event_pagination(event_scenario):
    create = event_scenario["create"]

    expected = [
        create(title=f"Event {i}")
        for i in range(5)
    ]

    actual = []

    for page in range(1, 4):
        result = event_scenario["request"]({
            "page": page,
            "limit": 2,
        })

        assert result["pagination"]["total"] == 5
        assert result["pagination"]["total_pages"] == 3

        actual.extend(
            event["id"]
            for event in result["data"]["events"]
        )

    assert actual == expected


def test_events_wait_for_members(
    client, accounts, event_scenario
):
    event_scenario["create"]()

    data(save(
        client,
        event_scenario["group"],
        accounts["Friend"],
        [],
    ))

    result = event_scenario["request"]()

    assert result["data"]["status"] == "waiting_for_members"
    assert result["data"]["events"] == []
    assert result["pagination"]["total"] == 0


def test_events_without_common_time(
    client, accounts, event_scenario
):
    event_scenario["create"]()

    data(save(
        client,
        event_scenario["group"],
        accounts["Friend"],
        [event_scenario["window"](6, 8)],
    ))

    result = event_scenario["request"]()

    assert result["data"]["status"] == "no_common_availability"
    assert result["data"]["events"] == []
    assert result["pagination"]["total"] == 0


def test_events_single_member(client, accounts, group):
    owner = accounts["Owner"]

    data(save(client, group, owner, [interval()]))

    result = data(read(
        client, group, owner, "events"
    ))

    assert result["status"] == "insufficient_members"
    assert result["events"] == []


@pytest.mark.parametrize("params", [
    {"page": 0},
    {"limit": 0},
    {"limit": 101},
])
def test_invalid_event_pagination(
    client, accounts, joined_group, params
):
    response = client.get(
        url(joined_group, "events"),
        headers=accounts["Owner"]["headers"],
        params=params,
    )

    assert response.status_code == 422



def test_concurrent_same_member_update(
    client, accounts, group
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    owner = accounts["Owner"]
    barrier = Barrier(2)

    first = [
        interval(10, 12),
        interval(14, 16),
    ]

    second = [
        interval(18, 20),
        interval(21, 23),
    ]

    def worker(intervals):
        barrier.wait(timeout=15)

        return save(
            client,
            group,
            owner,
            intervals,
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(worker, first),
            executor.submit(worker, second),
        ]

        responses = [
            future.result(timeout=30)
            for future in futures
        ]

    codes = sorted(
        response.status_code
        for response in responses
    )

    assert codes in ([200, 200], [200, 409]), codes

    result = data(read(client, group, owner))

    actual = [
        {
            "start": item["start"],
            "end": item["end"],
        }
        for item in result["intervals"]
    ]

    successful = [
        [
            {
                "start": item["start"],
                "end": item["end"],
            }
            for item in response.json()["data"]["intervals"]
        ]
        for response in responses
        if response.status_code == 200
    ]

    assert actual in successful
    assert actual in (first, second)
    assert result["interval_count"] == 2

    with SessionLocal() as db:
        assert db.query(GroupMemberAvailability).count() == 2


def test_concurrent_different_member_updates(
    client, accounts, joined_group
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    owner = accounts["Owner"]
    friend = accounts["Friend"]
    barrier = Barrier(2)

    def worker(account, intervals):
        barrier.wait(timeout=15)

        return save(
            client,
            joined_group,
            account,
            intervals,
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(
            worker,
            owner,
            [interval(18, 22)],
        )

        second = executor.submit(
            worker,
            friend,
            [interval(19, 23)],
        )

        responses = [
            first.result(timeout=30),
            second.result(timeout=30),
        ]

    assert [
        response.status_code
        for response in responses
    ] == [200, 200]

    owner_result = data(read(
        client, joined_group, owner
    ))

    friend_result = data(read(
        client, joined_group, friend
    ))

    assert owner_result["intervals"][0]["start"] == interval(18, 22)["start"]
    assert friend_result["intervals"][0]["start"] == interval(19, 23)["start"]

    common = data(read(
        client,
        joined_group,
        owner,
        "common",
    ))

    assert common["participant_count"] == 2
    assert common["ready_member_count"] == 2
    assert common["total_common_minutes"] == 180
    assert common["status"] == "available"

    with SessionLocal() as db:
        assert db.query(GroupMemberAvailability).count() == 2


def test_persistent_unknown_end_matching(event_scenario):
    create = event_scenario["create"]

    known = create(
        title="Known duration", start=1, end=3
    )

    missing = create(
        title="Missing end", start=1, end=None
    )

    equal = create(
        title="Equal end", start=2, end=2
    )

    create(title="Too early", start=0, end=None)
    create(title="Too late", start=4, end=None)
    create(title="Overruns window", start=3, end=5)
    create(title="Sold out", end=None, sold_out=True)
    create(title="Insufficient seats", end=None, available=1)

    result = event_scenario["request"]()

    events = result["data"]["events"]

    assert [event["id"] for event in events] == [
        known, missing, equal
    ]

    assert [
        event["group_time_status"] for event in events
    ] == [
        "confirmed",
        "unknown_end",
        "unknown_end",
    ]

    assert result["pagination"]["total"] == 3


def test_persistent_strict_duration_filter(event_scenario):
    create = event_scenario["create"]

    known = create(title="Known duration", start=1, end=3)

    create(title="Missing end", end=None)
    create(title="Equal end", start=2, end=2)

    result = event_scenario["request"](
        {"require_known_end": "true"}
    )

    events = result["data"]["events"]

    assert [event["id"] for event in events] == [known]
    assert events[0]["group_time_status"] == "confirmed"
    assert result["pagination"]["total"] == 1
