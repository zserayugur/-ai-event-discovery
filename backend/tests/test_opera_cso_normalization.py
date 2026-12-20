import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Category, Venue
from app.scrapers import opera_scraper, cso_scraper


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)

    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture(params=[opera_scraper, cso_scraper])
def scraper(request):
    return request.param


def test_turkish_venue_normalization(db, scraper):
    first = scraper.get_or_create_venue(
        db, "ATAT\u00dcRK SANAT MERKEZ\u0130", "ANKARA"
    )

    second = scraper.get_or_create_venue(
        db, "Atat\u00fcrk Sanat Merkezi", "Ankara"
    )

    assert first == second
    assert db.query(Venue).count() == 1


def test_venue_whitespace_normalization(db, scraper):
    first = scraper.get_or_create_venue(
        db, "Kultur Merkezi", "Ankara"
    )

    second = scraper.get_or_create_venue(
        db, "  Kultur   Merkezi  ", "  Ankara  "
    )

    assert first == second
    assert db.query(Venue).count() == 1


def test_unicode_venue_normalization(db, scraper):
    first = scraper.get_or_create_venue(
        db, "Sanat Merkezi\u0307", "Ankara"
    )

    second = scraper.get_or_create_venue(
        db, "Sanat Merkezi", "Ankara"
    )

    assert first == second
    assert db.query(Venue).count() == 1


def test_distinct_halls_are_preserved(db, scraper):
    first = scraper.get_or_create_venue(
        db, "Kirmizi Salon", "Ankara"
    )

    second = scraper.get_or_create_venue(
        db, "Mavi Salon", "Ankara"
    )

    assert first != second
    assert db.query(Venue).count() == 2


def test_distinct_cities_are_preserved(db, scraper):
    first = scraper.get_or_create_venue(
        db, "Sanat Merkezi", "Ankara"
    )

    second = scraper.get_or_create_venue(
        db, "Sanat Merkezi", "Istanbul"
    )

    assert first != second
    assert db.query(Venue).count() == 2


def test_existing_duplicate_uses_lowest_id(db, scraper):
    first = Venue(name="Sanat Merkezi", city="Ankara")
    second = Venue(name="Sanat Merkezi", city="Ankara")

    db.add_all([first, second])
    db.flush()

    expected_id = min(first.id, second.id)

    result = scraper.get_or_create_venue(
        db, "Sanat Merkezi", "Ankara"
    )

    assert result == expected_id
    assert db.query(Venue).count() == 2


def test_existing_venue_coordinates_completed(db, scraper):
    venue_id = scraper.get_or_create_venue(
        db, "Sanat Merkezi", "Ankara"
    )

    offer = {
        "latitude": 39.92,
        "longitude": 32.85,
        "address": "Ankara Test Address",
    }

    result = scraper.get_or_create_venue(
        db, "Sanat Merkezi", "Ankara", offer
    )

    venue = db.get(Venue, venue_id)

    assert result == venue_id
    assert float(venue.latitude) == 39.92
    assert float(venue.longitude) == 32.85
    assert venue.address == offer["address"]
    assert db.query(Venue).count() == 1


def test_turkish_category_normalization(db, scraper):
    first = scraper.get_or_create_category(
        db, "D\u0130\u011eER"
    )

    second = scraper.get_or_create_category(
        db, "Di\u011fer"
    )

    assert first == second
    assert db.query(Category).count() == 1


def test_category_whitespace_normalization(db, scraper):
    first = scraper.get_or_create_category(
        db, "Klasik Muzik"
    )

    second = scraper.get_or_create_category(
        db, "  Klasik   Muzik  "
    )

    assert first == second
    assert db.query(Category).count() == 1


def test_distinct_categories_are_preserved(db, scraper):
    first = scraper.get_or_create_category(db, "Opera")
    second = scraper.get_or_create_category(db, "Bale")

    assert first != second
    assert db.query(Category).count() == 2
