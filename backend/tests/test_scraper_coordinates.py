import pytest

from app.database import SessionLocal
from app.models import Venue
from app.scrapers import biletix_scraper, cso_scraper, opera_scraper


@pytest.mark.parametrize(
    "latitude, longitude, expected",
    [
        ("39.93", "32.85", ("39.93", "32.85")),
        (39.93, 32.85, ("39.93", "32.85")),
        ("32.70365183693819", "6830", (None, None)),
        ("39.93", None, (None, None)),
        (None, "32.85", (None, None)),
        ("NaN", "32.85", (None, None)),
        ("39.93", "Infinity", (None, None)),
        (0, 0, (None, None)),
        (None, None, (None, None)),
    ],
)
def test_biletix_new_venue_coordinates(
    client, latitude, longitude, expected
):
    venue_id = biletix_scraper.get_or_create_venue({
        "name": "Coordinate Test Venue",
        "city": "Ankara",
        "latitude": latitude,
        "longitude": longitude,
    })

    with SessionLocal() as db:
        venue = db.get(Venue, venue_id)

        assert venue is not None
        assert (venue.latitude, venue.longitude) == expected
        assert db.query(Venue).count() == 1


@pytest.mark.parametrize(
    "existing, incoming, expected",
    [
        (
            ("39.93", "32.85"),
            ("39.95", "32.87"),
            ("39.93", "32.85"),
        ),
        (
            ("39.93", "32.85"),
            ("39.93", "6830"),
            ("39.93", "32.85"),
        ),
        (
            ("39.93", "32.85"),
            (None, None),
            ("39.93", "32.85"),
        ),
        (
            (None, None),
            ("39.93", "32.85"),
            ("39.93", "32.85"),
        ),
        (
            ("39.93", None),
            ("39.95", "32.87"),
            ("39.95", "32.87"),
        ),
        (
            ("32.70365183693819", "6830"),
            ("39.93", "32.85"),
            ("39.93", "32.85"),
        ),
        (
            (None, None),
            ("39.93", "6830"),
            (None, None),
        ),
        (
            ("NaN", "32.85"),
            ("39.93", "32.85"),
            ("39.93", "32.85"),
        ),
    ],
)
def test_biletix_existing_venue_coordinates(
    client, existing, incoming, expected
):
    with SessionLocal() as db:
        venue = Venue(
            name="Coordinate Test Venue",
            city="Ankara",
            latitude=existing[0],
            longitude=existing[1],
        )

        db.add(venue)
        db.commit()
        original_id = venue.id

    updated_id = biletix_scraper.get_or_create_venue({
        "name": "Coordinate Test Venue",
        "city": "Ankara",
        "latitude": incoming[0],
        "longitude": incoming[1],
    })

    assert updated_id == original_id

    with SessionLocal() as db:
        venue = db.get(Venue, original_id)

        assert (venue.latitude, venue.longitude) == expected
        assert db.query(Venue).count() == 1


@pytest.fixture(params=[cso_scraper, opera_scraper])
def offer_scraper(request):
    return request.param


@pytest.mark.parametrize(
    "offer, expected",
    [
        (
            {"latitude": 39.93, "longitude": 32.85},
            ("39.93", "32.85"),
        ),
        (
            {"latitude": "39.93", "longitude": "6830"},
            (None, None),
        ),
        (
            {"latitude": 39.93},
            (None, None),
        ),
        (
            {"longitude": 32.85},
            (None, None),
        ),
        (
            {"latitude": "NaN", "longitude": 32.85},
            (None, None),
        ),
        (
            {"latitude": 39.93, "longitude": "Infinity"},
            (None, None),
        ),
        (
            {"latitude": 0, "longitude": 0},
            (None, None),
        ),
        (None, (None, None)),
        ({}, (None, None)),
    ],
)
def test_offer_scraper_new_venue(
    client, offer_scraper, offer, expected
):
    with SessionLocal() as db:
        venue_id = offer_scraper.get_or_create_venue(
            db, "Coordinate Test Venue", "Ankara", offer
        )
        db.commit()

        venue = db.get(Venue, venue_id)

        assert venue is not None
        assert (venue.latitude, venue.longitude) == expected
        assert db.query(Venue).count() == 1


@pytest.mark.parametrize(
    "existing, incoming, expected",
    [
        (
            ("39.93", "32.85"),
            ("39.95", "32.87"),
            ("39.93", "32.85"),
        ),
        (
            ("39.93", "32.85"),
            ("39.93", "6830"),
            ("39.93", "32.85"),
        ),
        (
            ("39.93", "32.85"),
            (None, None),
            ("39.93", "32.85"),
        ),
        (
            (None, None),
            ("39.93", "32.85"),
            ("39.93", "32.85"),
        ),
        (
            ("39.93", None),
            ("39.95", "32.87"),
            ("39.95", "32.87"),
        ),
        (
            ("32.70365183693819", "6830"),
            ("39.93", "32.85"),
            ("39.93", "32.85"),
        ),
        (
            (None, None),
            ("39.93", "6830"),
            (None, None),
        ),
        (
            ("NaN", "32.85"),
            ("39.93", "32.85"),
            ("39.93", "32.85"),
        ),
    ],
)
def test_offer_scraper_existing_venue(
    client, offer_scraper, existing, incoming, expected
):
    with SessionLocal() as db:
        venue = Venue(
            name="Coordinate Test Venue",
            city="Ankara",
            address="Original Address",
            latitude=existing[0],
            longitude=existing[1],
        )

        db.add(venue)
        db.commit()
        original_id = venue.id

        updated_id = offer_scraper.get_or_create_venue(
            db,
            "Coordinate Test Venue",
            "Ankara",
            {
                "latitude": incoming[0],
                "longitude": incoming[1],
                "address": "New Address",
            },
        )

        db.commit()
        db.refresh(venue)

        assert updated_id == original_id
        assert (venue.latitude, venue.longitude) == expected
        assert venue.address == "Original Address"
        assert db.query(Venue).count() == 1
