from datetime import datetime, timedelta

import pytest

from app.database import SessionLocal
from app.models import Category, Event, Venue


@pytest.mark.parametrize(
    "latitude, longitude, expected",
    [
        ("39.93", "32.85", (39.93, 32.85)),
        ("32.70365183693819", "6830", (None, None)),
        (None, "32.85", (None, None)),
        ("39.93", None, (None, None)),
        ("NaN", "32.85", (None, None)),
        ("39.93", "Infinity", (None, None)),
        ("invalid", "32.85", (None, None)),
        ("0", "0", (None, None)),
        ("91", "32.85", (None, None)),
        ("39.93", "-181", (None, None)),
        ("", "32.85", (None, None)),
        (None, None, (None, None)),
    ],
)
def test_venue_coordinates_in_list_and_detail(
    client, latitude, longitude, expected
):
    start = datetime.now() + timedelta(days=10)

    with SessionLocal() as db:
        category = Category(name="Konser")
        venue = Venue(
            name="Coordinate Test Venue",
            city="Ankara",
            latitude=latitude,
            longitude=longitude,
        )

        db.add_all([category, venue])
        db.flush()

        event = Event(
            title="Coordinate Test Event",
            category_id=category.id,
            venue_id=venue.id,
            start_date=start,
            end_date=start + timedelta(hours=1),
            source="manual",
        )

        db.add(event)
        db.commit()

        event_id = event.id
        venue_id = venue.id

    response = client.get("/api/events")

    assert response.status_code == 200, response.text

    events = response.json()["data"]
    assert len(events) == 1
    assert events[0]["id"] == event_id

    list_venue = events[0]["venue"]

    assert list_venue["id"] == venue_id
    assert list_venue["latitude"] == expected[0]
    assert list_venue["longitude"] == expected[1]

    response = client.get(f"/api/events/{event_id}")

    assert response.status_code == 200, response.text

    detail_venue = response.json()["data"]["venue"]

    assert detail_venue["id"] == venue_id
    assert detail_venue["latitude"] == expected[0]
    assert detail_venue["longitude"] == expected[1]

    assert list_venue == detail_venue

    with SessionLocal() as db:
        stored = db.get(Venue, venue_id)

        assert stored.latitude == latitude
        assert stored.longitude == longitude
