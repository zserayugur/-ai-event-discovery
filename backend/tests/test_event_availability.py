from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal
from app.models import Category, Event, Venue


@pytest.fixture()
def availability_events(client):
    start = (datetime.now() + timedelta(days=10)).replace(
        hour=18, minute=0, second=0, microsecond=0
    )
    end = start + timedelta(hours=4)

    with SessionLocal() as db:
        category = Category(name="Tiyatro")
        venue = Venue(name="Availability Test Venue", city="Ankara")

        db.add_all([category, venue])
        db.flush()

        def add_event(title, event_start, event_end):
            event = Event(
                title=title,
                category_id=category.id,
                venue_id=venue.id,
                start_date=event_start,
                end_date=event_end,
                source="manual",
            )
            db.add(event)

        add_event(
            "Fits",
            start + timedelta(hours=1),
            start + timedelta(hours=2),
        )

        add_event(
            "Exact Boundaries",
            start,
            end,
        )

        add_event(
            "Starts Too Early",
            start - timedelta(hours=1),
            start + timedelta(hours=1),
        )

        add_event(
            "Ends Too Late",
            end - timedelta(hours=1),
            end + timedelta(hours=1),
        )

        add_event(
            "Unknown End",
            start + timedelta(hours=1),
            None,
        )

        add_event(
            "Same Start End",
            start + timedelta(hours=2),
            start + timedelta(hours=2),
        )

        add_event(
            "Starts At Window End",
            end,
            end + timedelta(hours=1),
        )

        add_event(
            "Outside Window",
            end + timedelta(hours=1),
            end + timedelta(hours=2),
        )

        db.commit()

    return start, end


def window_params(window, **extra):
    start, end = window

    return {
        "available_from": start.isoformat(),
        "available_to": end.isoformat(),
        **extra,
    }


def titles(response):
    assert response.status_code == 200
    return {item["title"] for item in response.json()["data"]}


def test_strict_availability(client, availability_events):
    response = client.get(
        "/api/events",
        params=window_params(availability_events),
    )

    assert titles(response) == {
        "Fits",
        "Exact Boundaries",
    }


def test_start_only_availability(client, availability_events):
    response = client.get(
        "/api/events",
        params=window_params(
            availability_events,
            availability_mode="start_only",
        ),
    )

    assert titles(response) == {
        "Fits",
        "Exact Boundaries",
        "Ends Too Late",
        "Unknown End",
        "Same Start End",
    }


def test_no_window_preserves_behavior(client, availability_events):
    response = client.get("/api/events")

    assert response.status_code == 200
    assert response.json()["pagination"]["total"] == 8


@pytest.mark.parametrize(
    "parameter",
    ["available_from", "available_to"],
)
def test_missing_boundary(client, availability_events, parameter):
    start, _ = availability_events

    response = client.get(
        "/api/events",
        params={parameter: start.isoformat()},
    )

    assert response.status_code == 422


@pytest.mark.parametrize("equal", [True, False])
def test_invalid_window(client, availability_events, equal):
    start, end = availability_events

    response = client.get(
        "/api/events",
        params={
            "available_from": end.isoformat(),
            "available_to": (
                end if equal else start
            ).isoformat(),
        },
    )

    assert response.status_code == 422


def test_invalid_mode(client, availability_events):
    response = client.get(
        "/api/events",
        params=window_params(
            availability_events,
            availability_mode="invalid",
        ),
    )

    assert response.status_code == 422


def test_invalid_datetime(client, availability_events):
    response = client.get(
        "/api/events",
        params={
            "available_from": "invalid-date",
            "available_to": "invalid-date",
        },
    )

    assert response.status_code == 422


@pytest.mark.parametrize("offset", [0, 3, -5])
def test_timezone_conversion(client, availability_events, offset):
    start, end = availability_events

    turkey = timezone(timedelta(hours=3))
    target = timezone(timedelta(hours=offset))

    response = client.get(
        "/api/events",
        params={
            "available_from": start.replace(
                tzinfo=turkey
            ).astimezone(target).isoformat(),
            "available_to": end.replace(
                tzinfo=turkey
            ).astimezone(target).isoformat(),
        },
    )

    assert titles(response) == {
        "Fits",
        "Exact Boundaries",
    }


def test_availability_with_search(client, availability_events):
    response = client.get(
        "/api/events",
        params=window_params(
            availability_events,
            search="Fits",
        ),
    )

    assert titles(response) == {"Fits"}


def test_availability_with_category(client, availability_events):
    response = client.get(
        "/api/events",
        params=window_params(
            availability_events,
            category="Tiyatro",
        ),
    )

    assert titles(response) == {
        "Fits",
        "Exact Boundaries",
    }


def test_availability_pagination(client, availability_events):
    first = client.get(
        "/api/events",
        params=window_params(
            availability_events,
            page=1,
            limit=1,
        ),
    )

    second = client.get(
        "/api/events",
        params=window_params(
            availability_events,
            page=2,
            limit=1,
        ),
    )

    assert first.status_code == 200
    assert second.status_code == 200

    assert first.json()["pagination"]["total"] == 2
    assert first.json()["pagination"]["total_pages"] == 2

    assert titles(first).isdisjoint(titles(second))
