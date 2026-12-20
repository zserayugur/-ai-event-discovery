from datetime import datetime, timedelta

import pytest

from app.database import SessionLocal
from app.models import Category, Event, Venue, Tag
from app.api.deps import require_admin
from app.main import app


@pytest.fixture
def tagged_events(client):
    with SessionLocal() as db:
        category = Category(name="Konser")
        venue = Venue(
            name="Test Ankara Sahnesi",
            city="Ankara",
        )

        db.add_all([category, venue])
        db.flush()

        tagged = Event(
            title="Caz Gecesi",
            category_id=category.id,
            venue_id=venue.id,
            start_date=datetime.now() + timedelta(days=5),
            source="manual",
        )

        untagged = Event(
            title="Madrigal",
            category_id=category.id,
            venue_id=venue.id,
            start_date=datetime.now() + timedelta(days=6),
            source="manual",
        )

        tagged.tags = [
            Tag(name="Konser"),
            Tag(name="Caz"),
        ]

        db.add_all([tagged, untagged])
        db.commit()

        return {
            "tagged": tagged.id,
            "untagged": untagged.id,
            "category": category.id,
            "venue": venue.id,
        }


@pytest.fixture
def admin_client(client):
    previous = app.dependency_overrides.copy()

    app.dependency_overrides[require_admin] = lambda: None

    try:
        yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


@pytest.mark.parametrize(
    "endpoint",
    ["/api/events", "/api/search"],
)
def test_list_and_search_tags(
    client, tagged_events, endpoint
):
    response = client.get(endpoint)

    assert response.status_code == 200

    items = {
        item["id"]: item
        for item in response.json()["data"]
    }

    assert items[tagged_events["tagged"]]["tags"] == [
        "Caz", "Konser"
    ]

    assert items[tagged_events["untagged"]]["tags"] == []


@pytest.mark.parametrize(
    "key,expected",
    [
        ("tagged", ["Caz", "Konser"]),
        ("untagged", []),
    ],
)
def test_detail_tags(
    client, tagged_events, key, expected
):
    event_id = tagged_events[key]

    response = client.get(
        f"/api/events/{event_id}"
    )

    assert response.status_code == 200
    assert response.json()["data"]["tags"] == expected


def test_admin_create_automatic_tags(
    admin_client, tagged_events
):
    response = admin_client.post(
        "/api/events",
        json={
            "title": "Nurettin Rençber",
            "category_id": tagged_events["category"],
            "venue_id": tagged_events["venue"],
            "start_date": (
                datetime.now() + timedelta(days=10)
            ).isoformat(),
        },
    )

    assert response.status_code == 201, response.text

    event = response.json()

    assert event["tags"] == ["Konser"]

    detail = admin_client.get(
        f"/api/events/{event['id']}"
    )

    assert detail.json()["data"]["tags"] == ["Konser"]


def test_admin_update_automatic_tags(
    admin_client, tagged_events
):
    event_id = tagged_events["tagged"]

    for _ in range(2):
        response = admin_client.patch(
            f"/api/events/{event_id}",
            json={"title": "Rock Konseri"},
        )

        assert response.status_code == 200, response.text

        assert response.json()["tags"] == [
            "Caz", "Konser", "Rock"
        ]

    with SessionLocal() as db:
        event = db.get(Event, event_id)

        assert len(event.tags) == 3
        assert {tag.name for tag in event.tags} == {
            "Caz", "Konser", "Rock"
        }


def test_unauthenticated_create_rejected(
    client, tagged_events
):
    response = client.post(
        "/api/events",
        json={
            "title": "Test Konseri",
            "category_id": tagged_events["category"],
            "start_date": (
                datetime.now() + timedelta(days=10)
            ).isoformat(),
        },
    )

    assert response.status_code in (401, 403)
