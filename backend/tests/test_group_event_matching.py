from datetime import datetime, timedelta

import pytest

from app.database import SessionLocal
from app.models import Category, Event, Venue


URL = "/api/group-availability/events"


@pytest.fixture
def headers(client):
    response = client.post(
        "/api/auth/register",
        json={
            "email": "matching@example.com",
            "password": "test123456",
            "name": "Matching User",
        },
    )

    assert response.status_code == 201

    token = response.json()["data"]["access_token"]

    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def scenario(client):
    base = (datetime.now() + timedelta(days=10)).replace(
        hour=18, minute=0, second=0, microsecond=0
    )

    with SessionLocal() as db:
        category = Category(name="Konser")
        ankara = Venue(name="Ankara Test Venue", city="Ankara")
        other = Venue(name="Other Test Venue", city="Istanbul")

        db.add_all([category, ankara, other])
        db.flush()

        category_id = category.id
        ankara_id = ankara.id
        other_id = other.id

        db.commit()

    def create_event(
        title="Matching Event",
        start=1,
        end=2,
        available=10,
        capacity=20,
        sold_out=False,
        source="manual",
        source_url=None,
        city="Ankara",
    ):
        with SessionLocal() as db:
            event = Event(
                title=title,
                category_id=category_id,
                venue_id=(
                    ankara_id if city == "Ankara" else other_id
                ),
                start_date=base + timedelta(hours=start),
                end_date=(
                    base + timedelta(hours=end)
                    if end is not None else None
                ),
                price=100,
                source=source,
                source_url=source_url,
                sold_out=sold_out,
                total_seats=capacity,
                available_seats=available,
            )

            db.add(event)
            db.commit()
            db.refresh(event)

            return event.id

    def interval(start, end):
        return {
            "start": (base + timedelta(hours=start)).isoformat(),
            "end": (base + timedelta(hours=end)).isoformat(),
        }

    def body(count=3, windows=None):
        if windows is None:
            windows = [(0, 4)]

        return {
            "participants": [
                {
                    "name": f"Participant {i}",
                    "intervals": [
                        interval(start, end)
                        for start, end in windows
                    ],
                }
                for i in range(count)
            ]
        }

    return {
        "create": create_event,
        "body": body,
        "interval": interval,
    }


def request_events(client, headers, body, params=None):
    response = client.post(
        URL,
        json=body,
        headers=headers,
        params=params or {},
    )

    assert response.status_code == 200, response.text

    return response.json()


@pytest.mark.parametrize("start,end,expected", [
    (1, 2, True),
    (0, 4, True),
    (-1, 2, False),
    (3, 5, False),
    (4, 5, False),
    # Bitiş saati bilinmiyorsa (boş ya da başlangıçla aynı) başlangıca bakılır
    (1, None, True),
    (2, 2, True),
    (0, 0, True),
    (-1, None, False),
    (-1, -1, False),
    (4, None, False),
    (4, 4, False),
])
def test_event_time_matching(
    client, headers, scenario, start, end, expected
):
    scenario["create"](start=start, end=end)

    result = request_events(
        client, headers, scenario["body"]()
    )

    assert bool(result["data"]["events"]) is expected


def test_multiple_common_windows(client, headers, scenario):
    first = scenario["create"](
        title="First", start=1, end=2
    )

    second = scenario["create"](
        title="Second", start=25, end=26
    )

    scenario["create"](
        title="Between", start=10, end=11
    )

    result = request_events(
        client,
        headers,
        scenario["body"](windows=[
            (0, 4), (1, 3), (24, 28)
        ]),
    )

    ids = [event["id"] for event in result["data"]["events"]]

    assert ids == [first, second]
    assert result["pagination"]["total"] == 2
    assert len(result["data"]["common_intervals"]) == 2


def test_no_common_window(client, headers, scenario):
    scenario["create"]()

    body = scenario["body"]()

    body["participants"][1]["intervals"] = [
        scenario["interval"](5, 6)
    ]

    result = request_events(client, headers, body)

    assert result["data"]["has_common_availability"] is False
    assert result["data"]["events"] == []
    assert result["pagination"]["total"] == 0


@pytest.mark.parametrize(
    "available,capacity,sold_out,expected",
    [
        (10, 20, False, "sufficient"),
        (3, 20, False, "sufficient"),
        (2, 20, False, None),
        (0, 20, False, None),
        (10, 20, True, None),
        (None, 20, False, "unknown"),
        (None, None, False, "unknown"),
        (-1, 20, False, "unknown"),
        (25, 20, False, "unknown"),
    ],
)
def test_group_seat_status(
    client, headers, scenario,
    available, capacity, sold_out, expected
):
    scenario["create"](
        available=available,
        capacity=capacity,
        sold_out=sold_out,
    )

    result = request_events(
        client, headers, scenario["body"]()
    )

    events = result["data"]["events"]

    if expected is None:
        assert events == []
        assert result["pagination"]["total"] == 0
    else:
        assert len(events) == 1
        assert events[0]["group_seat_status"] == expected
        assert events[0]["required_seats"] == 3


def test_known_seats_only(client, headers, scenario):
    sufficient = scenario["create"](
        title="Enough", available=5
    )

    scenario["create"](
        title="Unknown", available=None
    )

    scenario["create"](
        title="Insufficient", available=1
    )

    result = request_events(
        client,
        headers,
        scenario["body"](),
        {"require_known_seats": "true"},
    )

    events = result["data"]["events"]

    assert [event["id"] for event in events] == [sufficient]
    assert result["pagination"]["total"] == 1


@pytest.mark.parametrize("kwargs", [
    {"city": "Istanbul"},
    {"source": "demo"},
    {
        "source": "biletix",
        "source_url": "https://example.com/event",
    },
])
def test_discovery_visibility(
    client, headers, scenario, kwargs
):
    scenario["create"](**kwargs)

    result = request_events(
        client, headers, scenario["body"]()
    )

    assert result["data"]["events"] == []


def test_pagination_after_seat_filter(
    client, headers, scenario
):
    scenario["create"](
        title="Excluded", start=0, end=1, available=1
    )

    first = scenario["create"](
        title="First", start=1, end=2
    )

    second = scenario["create"](
        title="Second", start=2, end=3
    )

    a = request_events(
        client, headers, scenario["body"](),
        {"page": 1, "limit": 1},
    )

    b = request_events(
        client, headers, scenario["body"](),
        {"page": 2, "limit": 1},
    )

    assert a["pagination"]["total"] == 2
    assert b["pagination"]["total"] == 2
    assert a["pagination"]["total_pages"] == 2
    assert a["data"]["events"][0]["id"] == first
    assert b["data"]["events"][0]["id"] == second


def test_stable_event_order(client, headers, scenario):
    first = scenario["create"](title="First")
    second = scenario["create"](title="Second")

    result = request_events(
        client, headers, scenario["body"]()
    )

    assert [
        event["id"] for event in result["data"]["events"]
    ] == [first, second]


def test_authentication_required(client, scenario):
    response = client.post(
        URL, json=scenario["body"]()
    )

    assert response.status_code == 401


def test_invalid_token(client, scenario):
    response = client.post(
        URL,
        json=scenario["body"](),
        headers={"Authorization": "Bearer invalid"},
    )

    assert response.status_code == 401


def test_invalid_interval(client, headers, scenario):
    response = client.post(
        URL,
        json=scenario["body"](windows=[(4, 0)]),
        headers=headers,
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == (
        "INVALID_AVAILABILITY"
    )


def test_invalid_pagination(client, headers, scenario):
    response = client.post(
        URL,
        json=scenario["body"](),
        headers=headers,
        params={"page": 0, "limit": 101},
    )

    assert response.status_code == 422


def test_past_event_excluded(client, headers, scenario):
    scenario["create"](start=-480, end=-479)

    result = request_events(
        client,
        headers,
        scenario["body"](windows=[(-481, -478)]),
    )

    assert result["data"]["has_common_availability"] is True
    assert result["data"]["events"] == []
    assert result["pagination"]["total"] == 0


def test_matching_with_utc_intervals(
    client, headers, scenario
):
    from datetime import timezone

    event_id = scenario["create"]()
    body = scenario["body"]()

    for person in body["participants"]:
        for interval in person["intervals"]:
            for key in ("start", "end"):
                local = datetime.fromisoformat(
                    interval[key]
                ).replace(
                    tzinfo=timezone(timedelta(hours=3))
                )

                interval[key] = local.astimezone(
                    timezone.utc
                ).isoformat()

    result = request_events(client, headers, body)

    assert [
        event["id"] for event in result["data"]["events"]
    ] == [event_id]


def test_available_seats_without_capacity(
    client, headers, scenario
):
    scenario["create"](available=5, capacity=None)

    result = request_events(
        client, headers, scenario["body"](),
        {"require_known_seats": "true"},
    )

    events = result["data"]["events"]

    assert len(events) == 1
    assert events[0]["group_seat_status"] == "sufficient"


@pytest.mark.parametrize("capacity", [0, -5])
def test_invalid_capacity(
    client, headers, scenario, capacity
):
    scenario["create"](
        available=5,
        capacity=capacity,
    )

    result = request_events(
        client, headers, scenario["body"]()
    )

    assert len(result["data"]["events"]) == 1

    assert result["data"]["events"][0][
        "group_seat_status"
    ] == "unknown"

    strict = request_events(
        client, headers, scenario["body"](),
        {"require_known_seats": "true"},
    )

    assert strict["data"]["events"] == []


def test_group_size_changes_matching(
    client, headers, scenario
):
    scenario["create"](available=3)

    small = request_events(
        client, headers, scenario["body"](count=2)
    )

    large = request_events(
        client, headers, scenario["body"](count=4)
    )

    assert len(small["data"]["events"]) == 1

    assert small["data"]["events"][0][
        "required_seats"
    ] == 2

    assert large["data"]["events"] == []
    assert large["pagination"]["total"] == 0


def test_common_availability_without_events(
    client, headers, scenario
):
    result = request_events(
        client, headers, scenario["body"]()
    )

    assert result["data"]["has_common_availability"] is True
    assert len(result["data"]["common_intervals"]) == 1
    assert result["data"]["total_common_minutes"] == 240
    assert result["data"]["events"] == []
    assert result["pagination"]["total"] == 0
    assert result["pagination"]["total_pages"] == 0


@pytest.mark.parametrize(
    "available,capacity,expected",
    [
        (None, 2, None),
        (5, 2, None),
        (-1, 2, None),
        (None, 3, "unknown"),
        (None, 5, "unknown"),
        (3, 3, "sufficient"),
        (None, 0, "unknown"),
        (None, -1, "unknown"),
    ],
)
def test_group_capacity_boundary(
    client, headers, scenario,
    available, capacity, expected
):
    scenario["create"](
        available=available,
        capacity=capacity,
    )

    result = request_events(
        client, headers, scenario["body"]()
    )

    events = result["data"]["events"]

    if expected is None:
        assert events == []
        assert result["pagination"]["total"] == 0
    else:
        assert len(events) == 1
        assert events[0]["group_seat_status"] == expected
        assert result["pagination"]["total"] == 1

    strict = request_events(
        client,
        headers,
        scenario["body"](),
        {"require_known_seats": "true"},
    )

    if expected == "sufficient":
        assert len(strict["data"]["events"]) == 1
    else:
        assert strict["data"]["events"] == []
        assert strict["pagination"]["total"] == 0


def maximum_group_body(scenario):
    participants = []

    for person in range(50):
        intervals = []
        cursor = 0

        for gap in range(29):
            gap_start = 2 * (person * 29 + gap) + 1
            gap_end = gap_start + 1

            intervals.append(
                scenario["interval"](cursor, gap_start)
            )

            cursor = gap_end

        intervals.append(
            scenario["interval"](cursor, 2901)
        )

        participants.append({
            "name": f"Participant {person + 1}",
            "intervals": intervals,
        })

    return {"participants": participants}


def test_maximum_group_disjoint_windows(
    client, headers, scenario
):
    body = maximum_group_body(scenario)

    assert len(body["participants"]) == 50
    assert all(
        len(person["intervals"]) == 30
        for person in body["participants"]
    )

    result = request_events(client, headers, body)

    data = result["data"]

    assert data["participant_count"] == 50
    assert data["has_common_availability"] is True
    assert len(data["common_intervals"]) == 1451
    assert data["total_common_minutes"] == 1451 * 60
    assert data["events"] == []
    assert result["pagination"]["total"] == 0


def test_maximum_group_event_matching_and_pagination(
    client, headers, scenario
):
    body = maximum_group_body(scenario)

    first = scenario["create"](
        title="First matching event",
        start=0,
        end=1,
        available=50,
        capacity=100,
    )

    second = scenario["create"](
        title="Last matching event",
        start=2900,
        end=2901,
        available=60,
        capacity=100,
    )

    scenario["create"](
        title="Outside common availability",
        start=1,
        end=2,
        available=60,
        capacity=100,
    )

    scenario["create"](
        title="Insufficient seats",
        start=2,
        end=3,
        available=49,
        capacity=100,
    )

    scenario["create"](
        title="Unknown seats",
        start=4,
        end=5,
        available=None,
        capacity=100,
    )

    for page, expected in [(1, first), (2, second)]:
        result = request_events(
            client,
            headers,
            body,
            {
                "page": page,
                "limit": 1,
                "require_known_seats": "true",
            },
        )

        assert result["pagination"]["total"] == 2
        assert result["pagination"]["total_pages"] == 2

        events = result["data"]["events"]

        assert len(events) == 1
        assert events[0]["id"] == expected
        assert events[0]["required_seats"] == 50
        assert events[0]["group_seat_status"] == "sufficient"

    default = request_events(client, headers, body)

    assert default["pagination"]["total"] == 3
    assert len(default["data"]["events"]) == 3
    assert len({
        event["id"]
        for event in default["data"]["events"]
    }) == 3
