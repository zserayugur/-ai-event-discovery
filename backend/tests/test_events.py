
from datetime import datetime, timedelta

import pytest

from app.database import SessionLocal
from app.models import Category, Event, Venue


@pytest.fixture()
def seed_events(client):
    db = SessionLocal()

    try:
        tiyatro = Category(name="Tiyatro")
        atolye = Category(name="Atölye")

        ankara = Venue(name="Test Ankara Sahnesi", city="Ankara")
        istanbul = Venue(name="Test Istanbul Sahnesi", city="İstanbul")

        db.add_all([tiyatro, atolye, ankara, istanbul])
        db.flush()

        now = datetime.now()

        events = {
            "cizmeli": Event(
                title="Çizmeli Kedi",
                description="Çocuk tiyatrosu",
                category_id=tiyatro.id,
                venue_id=ankara.id,
                start_date=now + timedelta(days=3),
                price=400,
                source="biletix",
                source_url="https://www.biletix.com/etkinlik/TEST01",
            ),
            "resim": Event(
                title="Resim Atölyesi",
                category_id=atolye.id,
                venue_id=ankara.id,
                start_date=now + timedelta(days=5),
                price=750,
                source="biletix",
                source_url="https://www.biletix.com/etkinlik/TEST02",
            ),
            "past": Event(
                title="Geçmiş Etkinlik",
                category_id=tiyatro.id,
                venue_id=ankara.id,
                start_date=now - timedelta(days=5),
                end_date=now - timedelta(days=4),
                source="biletix",
                source_url="https://www.biletix.com/etkinlik/TEST03",
            ),
            "outside": Event(
                title="İstanbul Etkinliği",
                category_id=tiyatro.id,
                venue_id=istanbul.id,
                start_date=now + timedelta(days=3),
                source="biletix",
                source_url="https://www.biletix.com/etkinlik/TEST04",
            ),
        }

        db.add_all(events.values())
        db.commit()

        return {key: event.id for key, event in events.items()}

    finally:
        db.close()


def test_event_list(client, seed_events):
    response = client.get("/api/events")

    assert response.status_code == 200
    assert response.json()["pagination"]["total"] == 2

    titles = {
        event["title"] for event in response.json()["data"]
    }

    assert titles == {"Çizmeli Kedi", "Resim Atölyesi"}


@pytest.mark.parametrize(
    "search",
    [
        "Çizmeli Kedi",
        "çizmeli kedi",
        "ÇİZMELİ KEDİ",
        "çizmeli Kedi",
    ],
)
def test_turkish_case_insensitive_search(client, seed_events, search):
    response = client.get(
        "/api/events",
        params={"search": search},
    )

    assert response.status_code == 200
    assert response.json()["pagination"]["total"] == 1
    assert response.json()["data"][0]["id"] == seed_events["cizmeli"]


def test_search_no_results(client, seed_events):
    response = client.get(
        "/api/events",
        params={"search": "xyz123456"},
    )

    assert response.status_code == 200
    assert response.json()["data"] == []
    assert response.json()["pagination"]["total"] == 0


def test_empty_search(client, seed_events):
    response = client.get(
        "/api/events",
        params={"search": "   "},
    )

    assert response.status_code == 200
    assert response.json()["pagination"]["total"] == 2


def test_category_filter(client, seed_events):
    response = client.get(
        "/api/events",
        params={"category": "Atölye"},
    )

    assert response.status_code == 200
    assert response.json()["pagination"]["total"] == 1
    assert response.json()["data"][0]["title"] == "Resim Atölyesi"


def test_event_pagination(client, seed_events):
    first = client.get(
        "/api/events",
        params={"page": 1, "limit": 1},
    )

    second = client.get(
        "/api/events",
        params={"page": 2, "limit": 1},
    )

    assert first.status_code == 200
    assert second.status_code == 200

    first_data = first.json()
    second_data = second.json()

    assert first_data["pagination"]["total"] == 2
    assert first_data["pagination"]["total_pages"] == 2
    assert len(first_data["data"]) == 1
    assert len(second_data["data"]) == 1

    assert first_data["data"][0]["id"] != second_data["data"][0]["id"]


def test_event_detail(client, seed_events):
    event_id = seed_events["cizmeli"]

    response = client.get(f"/api/events/{event_id}")

    assert response.status_code == 200

    event = response.json()["data"]

    assert event["title"] == "Çizmeli Kedi"
    assert event["category"] == "Tiyatro"
    assert event["price"] == 400
    assert event["venue"]["city"] == "Ankara"
    assert event["source_url"] is not None


def test_past_events_excluded(client, seed_events):
    response = client.get("/api/events")

    assert response.status_code == 200

    ids = [event["id"] for event in response.json()["data"]]

    assert seed_events["past"] not in ids


def test_outside_ankara_events_excluded(client, seed_events):
    response = client.get("/api/events")

    assert response.status_code == 200

    ids = [event["id"] for event in response.json()["data"]]

    assert seed_events["outside"] not in ids

@pytest.mark.parametrize(
    "source, source_url, expected_visible",
    [
        ("manual", None, True),
        ("manual", "", True),
        ("demo", None, False),
        ("demo", "https://test.org/event", False),
        ("sentetik", "https://test.org/event", False),
        ("biletix", None, False),
        ("biletix", "", False),
        ("biletix", "   ", False),
        ("biletix", "https://example.com/event", False),
        ("manual", "https://example.com/event", False),
        ("biletix", "https://www.biletix.com/event", True),
        (None, None, False),
    ],
)
def test_event_source_visibility(
    client, seed_events, source, source_url, expected_visible
):
    db = SessionLocal()

    try:
        category = db.query(Category).filter_by(
            name="Tiyatro"
        ).one()

        venue = db.query(Venue).filter_by(
            city="Ankara"
        ).one()

        event = Event(
            title="Source Visibility Test",
            category_id=category.id,
            venue_id=venue.id,
            start_date=datetime.now() + timedelta(days=5),
            source=source,
            source_url=source_url,
        )

        db.add(event)
        db.commit()
        event_id = event.id

    finally:
        db.close()

    response = client.get(
        "/api/events",
        params={"search": "Source Visibility Test"},
    )

    assert response.status_code == 200

    ids = {
        item["id"] for item in response.json()["data"]
    }

    assert (event_id in ids) == expected_visible

# Numeric seat availability API regression tests

def test_numeric_seats_api(client, seed_events):
    event_id = seed_events["cizmeli"]

    with SessionLocal() as db:
        event = db.get(Event, event_id)
        event.total_seats = 297
        event.available_seats = 125
        db.commit()

    response = client.get(f"/api/events/{event_id}")
    assert response.status_code == 200

    data = response.json()["data"]
    assert data["total_seats"] == 297
    assert data["available_seats"] == 125

    response = client.get("/api/events")
    assert response.status_code == 200

    data = next(
        e for e in response.json()["data"]
        if e["id"] == event_id
    )

    assert data["total_seats"] == 297
    assert data["available_seats"] == 125


def test_unknown_numeric_seats_api(client, seed_events):
    event_id = seed_events["resim"]

    response = client.get(f"/api/events/{event_id}")
    assert response.status_code == 200

    data = response.json()["data"]

    assert data["total_seats"] is None
    assert data["available_seats"] is None


# Cross-database Turkish search regression tests

@pytest.mark.parametrize(
    "title, search, expected",
    [
        ("I\u015eIK", "\u0131\u015f\u0131k", True),
        ("I\u015eIK", "i\u015fik", False),
        ("\u0130ZM\u0130R", "izmir", True),
        ("\u0130ZM\u0130R", "\u0131zm\u0131r", False),
        ("\u00c7A\u011eDA\u015e", "\u00e7a\u011fda\u015f", True),
        ("\u00d6ZG\u00dcR", "\u00f6zg\u00fcr", True),
        ("\u015eENL\u0130K", "\u015fenlik", True),
        ("\u00c7izmeli Kedi", "C\u0327izmeli Kedi", True),
        ("C\u0327izmeli Kedi", "\u00c7izmeli Kedi", True),
        ("\u0130stanbul", "I\u0307stanbul", True),
        ("\u0130stanbul", "i\u0307stanbul", True),
        ("Resim At\u00f6lyesi", "AT\u00d6LYE", True),
        ("Resim At\u00f6lyesi", "  resim  ", True),
        ("Resim At\u00f6lyesi", "atolye", False),
    ],
)
def test_extended_turkish_search(
    client, seed_events, title, search, expected
):
    event_id = seed_events["cizmeli"]

    with SessionLocal() as db:
        event = db.get(Event, event_id)
        event.title = title
        db.commit()

    response = client.get(
        "/api/events",
        params={"search": search},
    )

    assert response.status_code == 200

    ids = {
        item["id"]
        for item in response.json()["data"]
    }

    assert (event_id in ids) == expected


@pytest.mark.parametrize(
    "title, search, expected",
    [
        ("100% Etkinlik", "%", True),
        ("100X Etkinlik", "%", False),
        ("Test_Event", "_", True),
        ("TestXEvent", "_", False),
        ("Test/Event", "/", True),
        ("TestXEvent", "/", False),
    ],
)
def test_literal_search_characters(
    client, seed_events, title, search, expected
):
    event_id = seed_events["cizmeli"]

    with SessionLocal() as db:
        event = db.get(Event, event_id)
        event.title = title
        db.commit()

    response = client.get(
        "/api/events",
        params={"search": search},
    )

    assert response.status_code == 200

    payload = response.json()

    expected_ids = {event_id} if expected else set()

    actual_ids = {
        item["id"]
        for item in payload["data"]
    }

    assert actual_ids == expected_ids
    assert payload["pagination"]["total"] == len(expected_ids)
