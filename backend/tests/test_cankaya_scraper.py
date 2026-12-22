
from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Category, Event, Venue
from app.scrapers import cankaya_scraper as api
from app.scrapers import cankaya_kultur_scraper as html
from app.services.cankaya_event_service import (
    normalize_event_text,
    find_cross_source_event,
)


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)

    session = sessionmaker(bind=engine)()

    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def api_item():
    return {
        "name": "Bu Bir Rüyadır",
        "slug": "bu-bir-ruyadir",
        "date": "2099-12-26T17:00:00Z",
        "endDate": "2099-12-26T19:00:00Z",
        "isFree": True,
        "basePrice": 0,
        "totalSeats": 297,
        "availableSeats": 297,
        "description": None,
        "imageUrl": None,
        "eventCategory": {"name": "Tiyatro"},
        "venue": {
            "name": "Yaşar Kemal Kültür Merkezi",
            "city": "Ankara",
        },
    }


def create_html_event(db):
    category = Category(name="Tiyatro")
    venue = Venue(
        name="Yaşar Kemal Kültür Merkezi",
        city="Ankara",
    )

    db.add_all([category, venue])
    db.flush()

    event = Event(
        title="Bu Bir Rüyadır",
        description="HTML etkinlik açıklaması",
        category_id=category.id,
        venue_id=venue.id,
        start_date=datetime(2099, 12, 26, 20, 0),
        end_date=datetime(2099, 12, 26, 22, 0),
        source="Çankaya Belediyesi",
        source_url=(
            "https://www.cankaya.bel.tr/"
            "kultur-sanat/bu-bir-ruyadir"
        ),
        image_url="https://www.cankaya.bel.tr/uploads/event.jpg",
        sold_out=False,
    )

    db.add(event)
    db.commit()

    return event


def test_utc_to_turkey_time():
    result = api.parse_event_datetime(
        "2099-12-26T17:00:00Z"
    )

    assert result == datetime(2099, 12, 26, 20, 0)
    assert result.tzinfo is None


def test_timezone_missing():
    with pytest.raises(ValueError):
        api.parse_event_datetime("2099-12-26T17:00:00")


def test_timezone_offset():
    assert api.parse_event_datetime(
        "2099-12-26T18:00:00+01:00"
    ) == datetime(2099, 12, 26, 20, 0)


def test_turkish_normalization():
    assert normalize_event_text(
        "  BU BİR   RÜYADIR "
    ) == normalize_event_text("Bu Bir Rüyadır")


def test_api_creates_event(db, api_item):
    assert api.save_event(db, api_item) == "eklendi"

    event = db.query(Event).one()

    assert event.start_date == datetime(2099, 12, 26, 20)
    assert event.end_date == datetime(2099, 12, 26, 22)
    assert event.price == Decimal("0.00")
    assert event.sold_out is False


def test_api_repeated_event(db, api_item):
    api.save_event(db, api_item)

    assert api.save_event(db, api_item) == "zaten_kayitli"
    assert db.query(Event).count() == 1


def test_html_first_api_promotion(db, api_item):
    original = create_html_event(db)
    original_id = original.id

    assert api.save_event(db, api_item) == "guncellendi"

    event = db.query(Event).one()

    assert event.id == original_id
    assert event.source_url.startswith(
        "https://bilet.cankaya.bel.tr/events/"
    )
    assert event.description == "HTML etkinlik açıklaması"
    assert event.image_url is not None
    assert event.price == Decimal("0.00")


def test_api_first_html_matching(db, api_item):
    api.save_event(db, api_item)

    match = find_cross_source_event(
        db=db,
        title="BU BİR RÜYADIR",
        start_date=datetime(2099, 12, 26, 20),
        venue_name="Yaşar Kemal Kültür Merkezi",
        city="Ankara",
        source_url=(
            "https://www.cankaya.bel.tr/"
            "kultur-sanat/bu-bir-ruyadir"
        ),
    )

    assert match is not None
    assert match.id == db.query(Event).one().id


def test_different_session_not_merged(db, api_item):
    create_html_event(db)

    api_item["date"] = "2099-12-26T18:00:00Z"
    api_item["endDate"] = "2099-12-26T20:00:00Z"

    assert api.save_event(db, api_item) == "eklendi"
    assert db.query(Event).count() == 2


def test_different_venue_not_merged(db, api_item):
    create_html_event(db)

    api_item["venue"]["name"] = "Farklı Kültür Merkezi"

    assert api.save_event(db, api_item) == "eklendi"
    assert db.query(Event).count() == 2


def test_sold_out_update(db, api_item):
    api.save_event(db, api_item)

    api_item["availableSeats"] = 0

    assert api.save_event(db, api_item) == "guncellendi"

    event = db.query(Event).one()

    assert event.sold_out is True
    assert event.price is None


def test_seats_available_again(db, api_item):
    api_item["availableSeats"] = 0
    api.save_event(db, api_item)

    api_item["availableSeats"] = 20

    assert api.save_event(db, api_item) == "guncellendi"

    event = db.query(Event).one()

    assert event.sold_out is False
    assert event.price == Decimal("0.00")


def test_missing_seat_information(db, api_item):
    api_item["availableSeats"] = 0
    api.save_event(db, api_item)

    api_item.pop("availableSeats")
    api_item.pop("totalSeats")

    api.save_event(db, api_item)

    event = db.query(Event).one()

    assert event.sold_out is True
    assert event.price is None


def test_missing_slug(db, api_item):
    api_item.pop("slug")

    assert api.save_event(db, api_item) == "atlandi"
    assert db.query(Event).count() == 0


def test_invalid_date_range(db, api_item):
    api_item["endDate"] = "2099-12-26T16:00:00Z"

    assert api.save_event(db, api_item) == "atlandi"
    assert db.query(Event).count() == 0


def test_ambiguous_cross_source_match(db, api_item):
    original = create_html_event(db)

    duplicate = Event(
        title=original.title,
        category_id=original.category_id,
        venue_id=original.venue_id,
        start_date=original.start_date,
        end_date=original.end_date,
        source=original.source,
        source_url=(
            "https://www.cankaya.bel.tr/"
            "kultur-sanat/duplicate"
        ),
    )

    db.add(duplicate)
    db.commit()

    with pytest.raises(ValueError):
        api.save_event(db, api_item)

    assert db.query(Event).count() == 2


def test_html_main_enriches_api_event(
    db, api_item, monkeypatch
):
    api.save_event(db, api_item)

    original_id = db.query(Event).one().id

    html_event = {
        "title": "Bu Bir Rüyadır",
        "start_date": datetime(2099, 12, 26, 20),
        "end_date": datetime(2099, 12, 26, 22),
        "venue_name": "Yaşar Kemal Kültür Merkezi",
        "location": "Ankara",
        "description": "Tamamlayıcı HTML açıklaması",
        "image_url": (
            "https://www.cankaya.bel.tr/uploads/event.jpg"
        ),
        "source_url": (
            "https://www.cankaya.bel.tr/"
            "kultur-sanat/bu-bir-ruyadir"
        ),
    }

    monkeypatch.setattr(
        "app.database.SessionLocal",
        lambda: db,
    )

    monkeypatch.setattr(
        html,
        "collect_cankaya_events",
        lambda **kwargs: {
            "valid_events": [html_event],
            "skipped_events": [],
            "failed_events": [],
        },
    )

    html.main()

    event = db.query(Event).one()

    assert event.id == original_id
    assert event.description == html_event["description"]
    assert event.image_url == html_event["image_url"]
    assert event.price == Decimal("0.00")
    assert event.sold_out is False
    assert event.source_url.startswith(
        "https://bilet.cankaya.bel.tr/events/"
    )


def test_api_main_reports_failure(
    db, api_item, monkeypatch
):
    monkeypatch.setattr(api, "SessionLocal", lambda: db)

    monkeypatch.setattr(
        api,
        "fetch_page",
        lambda page: {
            "data": [api_item],
            "meta": {"totalPages": 1},
        },
    )

    def failing_save(*args):
        raise ValueError("Simulated database error")

    monkeypatch.setattr(api, "save_event", failing_save)

    with pytest.raises(RuntimeError):
        api.main()


def configure_html_tag_test(db, monkeypatch, event):
    from app.scrapers import biletix_scraper

    factory = sessionmaker(bind=db.get_bind())

    monkeypatch.setattr(
        "app.database.SessionLocal", factory
    )

    monkeypatch.setattr(
        biletix_scraper, "SessionLocal", factory
    )

    monkeypatch.setattr(
        html,
        "collect_cankaya_events",
        lambda **kwargs: {
            "valid_events": [event],
            "skipped_events": [],
            "failed_events": [],
        },
    )


def test_html_new_event_tags(db, monkeypatch):
    venue = Venue(
        name="Test Kültür Merkezi",
        city="Ankara",
    )

    db.add(venue)
    db.commit()

    event = {
        "title": "Seramik Atölyesi",
        "description": "Sanat atölyesinde seramik",
        "category": "Atölye",
        "start_date": datetime(2099, 12, 26, 20),
        "end_date": datetime(2099, 12, 26, 22),
        "venue_name": venue.name,
        "venue_id": venue.id,
        "location": "Ankara",
        "source": "Çankaya Belediyesi",
        "source_url": (
            "https://www.cankaya.bel.tr/"
            "kultur-sanat/seramik-atolyesi"
        ),
    }

    configure_html_tag_test(db, monkeypatch, event)

    monkeypatch.setattr(
        html,
        "prepare_event_for_database",
        lambda data: data.copy(),
    )

    html.main()
    html.main()

    db.expire_all()

    saved = db.query(Event).one()

    assert {tag.name for tag in saved.tags} == {
        "Seramik", "Atölye", "Sanat"
    }


def test_html_existing_event_tags(db, monkeypatch):
    from app.models import Tag, event_tags

    original = create_html_event(db)
    original.title = "Çocuk Tiyatrosu"
    original.description = "Çocuk oyunu"
    db.commit()

    original_id = original.id

    event = {
        "title": original.title,
        "description": original.description,
        "source_url": original.source_url,
        "start_date": original.start_date,
        "end_date": original.end_date,
    }

    configure_html_tag_test(db, monkeypatch, event)

    html.main()
    html.main()

    db.expire_all()

    saved = db.query(Event).one()

    assert saved.id == original_id

    assert {tag.name for tag in saved.tags} == {
        "Çocuk", "Tiyatro"
    }

    assert db.query(Tag).count() == 2
    assert db.query(event_tags).count() == 2


def test_html_cross_source_tag_enrichment(
    db, api_item, monkeypatch
):
    api.save_event(db, api_item)

    original_id = db.query(Event).one().id

    event = {
        "title": "Bu Bir Rüyadır",
        "description": "Bir tiyatro oyunu",
        "start_date": datetime(2099, 12, 26, 20),
        "end_date": datetime(2099, 12, 26, 22),
        "venue_name": "Yaşar Kemal Kültür Merkezi",
        "location": "Ankara",
        "source_url": (
            "https://www.cankaya.bel.tr/"
            "kultur-sanat/bu-bir-ruyadir"
        ),
    }

    configure_html_tag_test(db, monkeypatch, event)

    html.main()
    html.main()

    db.expire_all()

    saved = db.query(Event).one()

    assert saved.id == original_id
    assert saved.description == event["description"]
    assert {tag.name for tag in saved.tags} == {"Tiyatro"}
    assert saved.price == Decimal("0.00")
    assert saved.sold_out is False

    assert saved.source_url.startswith(
        "https://bilet.cankaya.bel.tr/events/"
    )

# Numeric seat availability regression tests

def test_numeric_seats_created(db, api_item):
    assert api.save_event(db, api_item) == "eklendi"
    event = db.query(Event).one()

    assert event.total_seats == 297
    assert event.available_seats == 297
    assert event.sold_out is False


def test_numeric_seats_updated(db, api_item):
    api.save_event(db, api_item)

    api_item["totalSeats"] = 300
    api_item["availableSeats"] = 125

    assert api.save_event(db, api_item) == "guncellendi"

    event = db.query(Event).one()
    assert event.total_seats == 300
    assert event.available_seats == 125
    assert event.sold_out is False

    assert api.save_event(db, api_item) == "zaten_kayitli"


def test_numeric_seats_sold_out_and_reopened(db, api_item):
    api_item["availableSeats"] = 0
    api.save_event(db, api_item)

    event = db.query(Event).one()

    assert event.total_seats == 297
    assert event.available_seats == 0
    assert event.sold_out is True
    assert event.price is None

    api_item["availableSeats"] = 20
    api.save_event(db, api_item)

    db.refresh(event)

    assert event.available_seats == 20
    assert event.sold_out is False
    assert event.price == Decimal("0.00")


@pytest.mark.parametrize("total,available", [
    (None, None),
    (297, -1),
    (297, 298),
    (0, 0),
    (-1, 0),
    (True, 0),
    (297, False),
    ("297", 20),
    (297, "20"),
    (297.0, 20),
])
def test_invalid_numeric_seats_preserve_existing(
    db, api_item, total, available
):
    api_item["availableSeats"] = 125
    api.save_event(db, api_item)

    api_item["totalSeats"] = total
    api_item["availableSeats"] = available

    api.save_event(db, api_item)

    event = db.query(Event).one()

    assert event.total_seats == 297
    assert event.available_seats == 125
    assert event.sold_out is False


def test_unknown_numeric_seats_on_new_event(db, api_item):
    api_item.pop("totalSeats")
    api_item.pop("availableSeats")

    api.save_event(db, api_item)

    event = db.query(Event).one()

    assert event.total_seats is None
    assert event.available_seats is None
    assert event.sold_out is False
