from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal
from app.models import Category, Event, Venue


@pytest.fixture()
def filter_events(client):
    base = (datetime.now() + timedelta(days=10)).replace(
        hour=18, minute=0, second=0, microsecond=0
    )

    with SessionLocal() as db:
        concert = Category(name="Konser")
        theatre = Category(name="Tiyatro")
        venue_a = Venue(name="Filter Venue A", city="Ankara")
        venue_b = Venue(name="Filter Venue B", city="Ankara")

        db.add_all([concert, theatre, venue_a, venue_b])
        db.flush()

        events = [
            Event(
                title="Free Concert",
                category_id=concert.id,
                venue_id=venue_a.id,
                start_date=base,
                end_date=base + timedelta(hours=1),
                price=0,
                source="manual",
            ),
            Event(
                title="Affordable Concert",
                category_id=concert.id,
                venue_id=venue_a.id,
                start_date=base + timedelta(days=1),
                end_date=base + timedelta(days=1, hours=1),
                price=250,
                source="manual",
            ),
            Event(
                title="Premium Theatre",
                category_id=theatre.id,
                venue_id=venue_b.id,
                start_date=base + timedelta(days=2),
                end_date=base + timedelta(days=2, hours=1),
                price=750,
                source="manual",
            ),
            Event(
                title="Unknown Price",
                category_id=theatre.id,
                venue_id=venue_b.id,
                start_date=base + timedelta(days=3),
                end_date=base + timedelta(days=3, hours=1),
                price=None,
                source="manual",
            ),
        ]

        db.add_all(events)
        db.commit()

        return {
            "base": base,
            "venue_a": venue_a.id,
            "venue_b": venue_b.id,
        }


def get_titles(client, params):
    response = client.get("/api/events", params=params)
    assert response.status_code == 200, response.text
    payload = response.json()
    return {item["title"] for item in payload["data"]}


def test_no_filters(client, filter_events):
    assert len(get_titles(client, {})) == 4


def test_date_from(client, filter_events):
    start = filter_events["base"] + timedelta(days=2)
    assert get_titles(client, {
        "date_from": start.isoformat(),
    }) == {"Premium Theatre", "Unknown Price"}


def test_date_to(client, filter_events):
    end = filter_events["base"] + timedelta(days=1)
    assert get_titles(client, {
        "date_to": end.isoformat(),
    }) == {"Free Concert", "Affordable Concert"}


def test_date_range(client, filter_events):
    base = filter_events["base"]
    assert get_titles(client, {
        "date_from": base.isoformat(),
        "date_to": (base + timedelta(days=1)).isoformat(),
    }) == {"Free Concert", "Affordable Concert"}


def test_equal_date_boundaries(client, filter_events):
    base = filter_events["base"].isoformat()
    assert get_titles(client, {
        "date_from": base,
        "date_to": base,
    }) == {"Free Concert"}


def test_date_timezone_conversion(client, filter_events):
    local = filter_events["base"].replace(
        tzinfo=timezone(timedelta(hours=3))
    )
    utc = local.astimezone(timezone.utc)

    assert get_titles(client, {
        "date_from": utc.isoformat(),
        "date_to": utc.isoformat(),
    }) == {"Free Concert"}


def test_reversed_dates(client, filter_events):
    base = filter_events["base"]
    response = client.get("/api/events", params={
        "date_from": (base + timedelta(days=1)).isoformat(),
        "date_to": base.isoformat(),
    })
    assert response.status_code == 422


def test_price_min(client, filter_events):
    assert get_titles(client, {
        "price_min": 250,
    }) == {"Affordable Concert", "Premium Theatre"}


def test_price_max(client, filter_events):
    assert get_titles(client, {
        "price_max": 250,
    }) == {"Free Concert", "Affordable Concert"}


def test_free_events(client, filter_events):
    assert get_titles(client, {
        "price_max": 0,
    }) == {"Free Concert"}


def test_price_range(client, filter_events):
    assert get_titles(client, {
        "price_min": 250,
        "price_max": 750,
    }) == {"Affordable Concert", "Premium Theatre"}


def test_equal_price_boundaries(client, filter_events):
    assert get_titles(client, {
        "price_min": 250,
        "price_max": 250,
    }) == {"Affordable Concert"}


def test_unknown_price_excluded(client, filter_events):
    assert get_titles(client, {
        "price_min": 0,
    }) == {
        "Free Concert",
        "Affordable Concert",
        "Premium Theatre",
    }


def test_venue_filter(client, filter_events):
    assert get_titles(client, {
        "venue_id": filter_events["venue_a"],
    }) == {"Free Concert", "Affordable Concert"}


def test_unknown_venue(client, filter_events):
    assert get_titles(client, {
        "venue_id": 999999,
    }) == set()


@pytest.mark.parametrize("params", [
    {"price_min": -1},
    {"price_max": -1},
    {"price_min": 500, "price_max": 100},
    {"price_min": "invalid"},
    {"price_max": "NaN"},
    {"price_max": "Infinity"},
    {"venue_id": 0},
    {"venue_id": -1},
    {"venue_id": "invalid"},
    {"date_from": "invalid"},
    {"date_to": "invalid"},
])
def test_invalid_filters(client, filter_events, params):
    response = client.get("/api/events", params=params)
    assert response.status_code == 422, response.text


def test_combined_filters(client, filter_events):
    assert get_titles(client, {
        "category": "Konser",
        "search": "Affordable",
        "price_min": 100,
        "price_max": 300,
        "venue_id": filter_events["venue_a"],
    }) == {"Affordable Concert"}


def test_availability_with_price(client, filter_events):
    base = filter_events["base"]

    assert get_titles(client, {
        "available_from": base.isoformat(),
        "available_to": (base + timedelta(days=2)).isoformat(),
        "availability_mode": "strict",
        "price_min": 100,
        "price_max": 300,
    }) == {"Affordable Concert"}


def test_filtered_pagination(client, filter_events):
    params = {"price_max": 250, "limit": 1}

    first = client.get("/api/events", params={
        **params, "page": 1,
    })
    second = client.get("/api/events", params={
        **params, "page": 2,
    })

    assert first.status_code == 200
    assert second.status_code == 200

    a = first.json()
    b = second.json()

    assert a["pagination"]["total"] == 2
    assert b["pagination"]["total"] == 2
    assert a["pagination"]["total_pages"] == 2
    assert len(a["data"]) == 1
    assert len(b["data"]) == 1
    assert a["data"][0]["id"] != b["data"][0]["id"]
