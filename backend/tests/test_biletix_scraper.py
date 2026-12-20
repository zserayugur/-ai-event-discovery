
import pytest

from app.scrapers.biletix_scraper import (
    classify_event_category,
    extract_event_tags,
)


@pytest.mark.parametrize(
    "title,description,current_category,expected",
    [
        ("Çizmeli Kedi", "Çocuk tiyatrosu", "Diğer", "Tiyatro"),
        ("Resim Etkinliği", "Yağlıboya resim atölyesi", "Diğer", "Atölye"),
        ("Nurettin Rençber", "Canlı müzik konseri", "Konser", "Konser"),
        ("Bilinmeyen Etkinlik", "Genel etkinlik", "Diğer", "Diğer"),
    ],
)
def test_event_category_classification(
    title, description, current_category, expected
):
    assert classify_event_category(
        title, description, current_category
    ) == expected


def test_concert_venue_does_not_create_theater_tag():
    tags = extract_event_tags(
        "Nurettin Rençber",
        "4 Mevsim Tiyatro Salonu",
    )
    assert "Tiyatro" not in tags


def test_childrens_theater_tags():
    tags = extract_event_tags(
        "Çizmeli Kedi",
        "Çocuk tiyatrosu",
    )
    assert "Çocuk" in tags
    assert "Tiyatro" in tags


def test_theater_tag_is_not_duplicated():
    tags = extract_event_tags(
        "Cyrano de Bergerac",
        "Tiyatro oyunu",
    )
    assert tags.count("Tiyatro") == 1

from datetime import datetime, timezone
from unittest.mock import MagicMock

from app.scrapers import biletix_scraper


@pytest.mark.parametrize(
    "source,expected_source",
    [
        ("Passo", "Passo"),
        (None, "Biletix"),
    ],
)
def test_event_source_is_saved_correctly(
    monkeypatch, source, expected_source
):
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    monkeypatch.setattr(
        biletix_scraper,
        "SessionLocal",
        lambda: db,
    )
    monkeypatch.setattr(
        biletix_scraper,
        "get_or_create_category",
        lambda session, name: 1,
    )

    event_data = {
        "title": "Test Ankara Etkinligi",
        "category": "Konser",
        "start_date": datetime(2027, 1, 15, 20, 0, tzinfo=timezone.utc),
        "source_url": f"https://example.com/{expected_source.lower()}-test",
    }

    if source is not None:
        event_data["source"] = source

    biletix_scraper.save_event_to_database(event_data)

    db.add.assert_called_once()
    saved_event = db.add.call_args.args[0]

    assert saved_event.source == expected_source
    assert saved_event.title == "Test Ankara Etkinligi"
    assert saved_event.source_url == event_data["source_url"]

    db.commit.assert_called_once()
    db.close.assert_called_once()

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Event, Venue


@pytest.fixture
def scraper_test_db(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    test_session = sessionmaker(bind=engine)

    monkeypatch.setattr(
        biletix_scraper,
        "SessionLocal",
        test_session,
    )

    with test_session() as db:
        venue = Venue(
            name="Test Venue",
            city="Ankara",
        )
        db.add(venue)
        db.commit()
        venue_id = venue.id

    yield test_session, venue_id

    engine.dispose()


@pytest.fixture
def sample_biletix_event(scraper_test_db):
    _, venue_id = scraper_test_db

    return {
        "title": "Test Event",
        "category": "Konser",
        "start_date": datetime(2027, 1, 15, 20, 0),
        "end_date": datetime(2027, 1, 15, 22, 0),
        "venue_id": venue_id,
        "source": "Biletix",
        "source_url": (
            "https://www.biletix.com/etkinlik/"
            "TEST01/TURKIYE/tr/original"
        ),
        "price": 250,
    }


def test_changed_url_does_not_create_duplicate(
    scraper_test_db, sample_biletix_event
):
    test_session, _ = scraper_test_db

    first_id = biletix_scraper.save_event_to_database(
        sample_biletix_event
    )

    changed = {
        **sample_biletix_event,
        "source_url": sample_biletix_event[
            "source_url"
        ].replace("original", "changed"),
        "price": None,
    }

    assert biletix_scraper.find_existing_event(
        changed
    ) == first_id

    assert biletix_scraper.save_event_to_database(
        changed
    ) == first_id

    with test_session() as db:
        assert db.query(Event).count() == 1
        assert db.get(Event, first_id).price == 250


@pytest.mark.parametrize(
    "difference",
    ["date", "code", "venue", "source"],
)
def test_distinct_events_are_preserved(
    scraper_test_db,
    sample_biletix_event,
    difference,
):
    test_session, _ = scraper_test_db

    first_id = biletix_scraper.save_event_to_database(
        sample_biletix_event
    )

    changed = {
        **sample_biletix_event,
        "source_url": sample_biletix_event[
            "source_url"
        ].replace("original", "changed"),
    }

    if difference == "date":
        changed["start_date"] = datetime(
            2027, 1, 16, 20, 0
        )
        changed["end_date"] = datetime(
            2027, 1, 16, 22, 0
        )

    elif difference == "code":
        changed["source_url"] = changed[
            "source_url"
        ].replace("TEST01", "TEST02")

    elif difference == "venue":
        with test_session() as db:
            venue = Venue(
                name="Another Venue",
                city="Ankara",
            )
            db.add(venue)
            db.commit()
            changed["venue_id"] = venue.id

    elif difference == "source":
        changed["source"] = "Cankaya"
        changed["source_url"] = (
            "https://www.cankaya.bel.tr/"
            "kultur-sanat/test"
        )

    second_id = biletix_scraper.save_event_to_database(
        changed
    )

    assert first_id != second_id

    with test_session() as db:
        assert db.query(Event).count() == 2


def test_ambiguous_event_match_is_blocked(
    scraper_test_db, sample_biletix_event
):
    test_session, _ = scraper_test_db

    first_id = biletix_scraper.save_event_to_database(
        sample_biletix_event
    )

    with test_session() as db:
        original = db.get(Event, first_id)

        duplicate = Event(
            title=original.title,
            category_id=original.category_id,
            venue_id=original.venue_id,
            start_date=original.start_date,
            end_date=original.end_date,
            source=original.source,
            source_url=original.source_url.replace(
                "original", "duplicate"
            ),
        )

        db.add(duplicate)
        db.commit()

    changed = {
        **sample_biletix_event,
        "source_url": sample_biletix_event[
            "source_url"
        ].replace("original", "new-url"),
    }

    with pytest.raises(
        ValueError,
        match="Ambiguous Biletix event match",
    ):
        biletix_scraper.save_event_to_database(
            changed
        )

    with test_session() as db:
        assert db.query(Event).count() == 2

@pytest.mark.parametrize(
    "name,city",
    [
        ("YAŞAR KEMAL KÜLTÜR MERKEZİ", "ANKARA"),
        ("  Yaşar Kemal Kültür Merkezi  ", "  Ankara  "),
    ],
)
def test_venue_normalization(
    scraper_test_db, name, city
):
    test_session, _ = scraper_test_db

    first_id = biletix_scraper.get_or_create_venue({
        "name": "Yaşar Kemal Kültür Merkezi",
        "city": "Ankara",
    })

    second_id = biletix_scraper.get_or_create_venue({
        "name": name,
        "city": city,
    })

    assert first_id == second_id

    with test_session() as db:
        assert db.query(Venue).count() == 2


def test_existing_venue_coordinates_completed(
    scraper_test_db,
):
    test_session, _ = scraper_test_db

    venue_data = {
        "name": "Yaşar Kemal Kültür Merkezi",
        "city": "Ankara",
    }

    first_id = biletix_scraper.get_or_create_venue(
        venue_data
    )

    second_id = biletix_scraper.get_or_create_venue({
        **venue_data,
        "latitude": 39.92,
        "longitude": 32.85,
    })

    assert first_id == second_id

    with test_session() as db:
        venue = db.get(Venue, first_id)

        assert float(venue.latitude) == 39.92
        assert float(venue.longitude) == 32.85
        assert db.query(Venue).count() == 2


@pytest.mark.parametrize(
    "name,city",
    [
        ("Başka Kültür Merkezi", "Ankara"),
        ("Yaşar Kemal Kültür Merkezi", "İstanbul"),
    ],
)
def test_distinct_venues_are_preserved(
    scraper_test_db, name, city
):
    test_session, _ = scraper_test_db

    first_id = biletix_scraper.get_or_create_venue({
        "name": "Yaşar Kemal Kültür Merkezi",
        "city": "Ankara",
    })

    second_id = biletix_scraper.get_or_create_venue({
        "name": name,
        "city": city,
    })

    assert first_id != second_id

    with test_session() as db:
        assert db.query(Venue).count() == 3

from datetime import timedelta
from sqlalchemy.exc import SQLAlchemyError
import requests


@pytest.fixture
def mock_scraper_pipeline(monkeypatch):
    future = datetime.now(timezone.utc) + timedelta(days=30)

    event = {
        "title": "Test Event",
        "category": "Konser",
        "description": "Test description",
        "location": "Ankara",
        "venue_name": "Test Venue",
        "start_date": future.isoformat(),
        "end_date": (
            future + timedelta(hours=2)
        ).isoformat(),
        "source_url": "https://www.biletix.com/test",
        "price": 250,
    }

    database_event = {
        "title": "Test Event",
        "category": "Konser",
        "description": "Test description",
    }

    monkeypatch.setattr(
        biletix_scraper,
        "is_ankara_event",
        lambda event: True,
    )

    monkeypatch.setattr(
        biletix_scraper,
        "get_event_duration",
        lambda *args: 0.1,
    )

    monkeypatch.setattr(
        biletix_scraper,
        "prepare_event_for_database",
        lambda event: database_event.copy(),
    )

    monkeypatch.setattr(
        biletix_scraper,
        "prepare_venue_for_database",
        lambda event: {
            "name": "Test Venue",
            "city": "Ankara",
        },
    )

    monkeypatch.setattr(
        biletix_scraper,
        "get_or_create_venue",
        lambda venue: 1,
    )

    sleep_mock = MagicMock()

    monkeypatch.setattr(
        biletix_scraper.time,
        "sleep",
        sleep_mock,
    )

    return event, sleep_mock


def test_scraper_success_summary(
    monkeypatch,
    mock_scraper_pipeline,
    capsys,
):
    event, sleep_mock = mock_scraper_pipeline

    past = datetime.now(timezone.utc) - timedelta(days=30)

    past_event = {
        **event,
        "start_date": past.isoformat(),
        "end_date": past.isoformat(),
    }

    monkeypatch.setattr(
        biletix_scraper,
        "get_event_urls",
        lambda **kwargs: [
            "new", "existing", "past", "outside"
        ],
    )

    monkeypatch.setattr(
        biletix_scraper,
        "get_event_details",
        MagicMock(side_effect=[
            event, event, past_event, event
        ]),
    )

    monkeypatch.setattr(
        biletix_scraper,
        "is_ankara_event",
        MagicMock(side_effect=[
            True, True, True, False
        ]),
    )

    monkeypatch.setattr(
        biletix_scraper,
        "find_existing_event",
        MagicMock(side_effect=[None, 10]),
    )

    save_mock = MagicMock(side_effect=[1, 10])

    monkeypatch.setattr(
        biletix_scraper,
        "save_event_to_database",
        save_mock,
    )

    stats = biletix_scraper.main()

    assert stats == {
        "total": 4,
        "created": 1,
        "existing": 1,
        "skipped": 2,
        "failed": 0,
    }

    assert save_mock.call_count == 2
    assert sleep_mock.call_count == 3

    assert all(
        call.args == (2,)
        for call in sleep_mock.call_args_list
    )

    assert "STATUS: SUCCESS" in capsys.readouterr().out


def test_scraper_continues_after_errors(
    monkeypatch,
    mock_scraper_pipeline,
    capsys,
):
    event, sleep_mock = mock_scraper_pipeline

    urls = [
        "network-error",
        "missing-details",
        "ambiguous-event",
        "database-error",
        "save-failed",
        "successful-event",
    ]

    monkeypatch.setattr(
        biletix_scraper,
        "get_event_urls",
        lambda **kwargs: urls,
    )

    details_mock = MagicMock(side_effect=[
        requests.RequestException("Network error"),
        None,
        event,
        event,
        event,
        event,
    ])

    monkeypatch.setattr(
        biletix_scraper,
        "get_event_details",
        details_mock,
    )

    monkeypatch.setattr(
        biletix_scraper,
        "find_existing_event",
        MagicMock(side_effect=[
            ValueError("Ambiguous Biletix event match"),
            None,
            None,
            None,
        ]),
    )

    save_mock = MagicMock(side_effect=[
        SQLAlchemyError("Database error"),
        None,
        99,
    ])

    monkeypatch.setattr(
        biletix_scraper,
        "save_event_to_database",
        save_mock,
    )

    with pytest.raises(
        RuntimeError,
        match=r"5 event\(s\)",
    ):
        biletix_scraper.main()

    log = capsys.readouterr().out

    assert "Total: 6" in log
    assert "Created: 1" in log
    assert "Existing: 0" in log
    assert "Skipped: 0" in log
    assert "Failed: 5" in log

    assert "RequestException" in log
    assert "missing-details" in log
    assert "Ambiguous Biletix event match" in log
    assert "SQLAlchemyError" in log
    assert "save-failed" in log
    assert "Kaydedilen etkinlik ID: 99" in log

    assert details_mock.call_count == 6
    assert save_mock.call_count == 3
    assert sleep_mock.call_count == 5

    assert all(
        call.args == (2,)
        for call in sleep_mock.call_args_list
    )

    assert "STATUS: COMPLETED WITH ERRORS" in log

def test_scraper_empty_sitemap_raises_error(
    monkeypatch,
    capsys,
):
    monkeypatch.setattr(
        biletix_scraper,
        "get_event_urls",
        lambda **kwargs: [],
    )

    details_mock = MagicMock()

    monkeypatch.setattr(
        biletix_scraper,
        "get_event_details",
        details_mock,
    )

    with pytest.raises(
        RuntimeError,
        match="Biletix sitemap returned no Ankara event URLs",
    ):
        biletix_scraper.main()

    assert "STATUS: FAILED" in capsys.readouterr().out
    details_mock.assert_not_called()


def test_scraper_zero_limit_is_allowed(
    monkeypatch,
    capsys,
):
    urls_mock = MagicMock(return_value=[])

    monkeypatch.setattr(
        biletix_scraper,
        "get_event_urls",
        urls_mock,
    )

    details_mock = MagicMock()

    monkeypatch.setattr(
        biletix_scraper,
        "get_event_details",
        details_mock,
    )

    stats = biletix_scraper.main(limit=0)

    assert stats == {
        "total": 0,
        "created": 0,
        "existing": 0,
        "skipped": 0,
        "failed": 0,
    }

    urls_mock.assert_called_once_with(
        limit=0,
        city="ankara",
    )

    details_mock.assert_not_called()

    assert "STATUS: SUCCESS" in capsys.readouterr().out

# Biletix image extraction tests

@pytest.mark.parametrize(
    "value,expected",
    [
        (
            "https://example.com/event.jpg",
            "https://example.com/event.jpg",
        ),
        (
            "  https://example.com/event.jpg  ",
            "https://example.com/event.jpg",
        ),
        (
            [
                "invalid-image",
                "https://example.com/event.jpg",
            ],
            "https://example.com/event.jpg",
        ),
        (
            {"url": "https://example.com/event.jpg"},
            "https://example.com/event.jpg",
        ),
        (
            {"contentUrl": "https://example.com/event.jpg"},
            "https://example.com/event.jpg",
        ),
        (
            [{"url": "https://example.com/event.jpg"}],
            "https://example.com/event.jpg",
        ),
        (
            "HTTPS://example.com/event.jpg",
            "HTTPS://example.com/event.jpg",
        ),
    ],
)
def test_extract_valid_event_image(value, expected):
    assert biletix_scraper._first_image(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        [],
        {},
        "invalid-image",
        "ftp://example.com/event.jpg",
        "javascript:alert(1)",
        {"url": "invalid-image"},
    ],
)
def test_extract_invalid_event_image(value):
    assert not biletix_scraper._first_image(value)

# Biletix image persistence tests

def test_new_event_image_is_saved(
    scraper_test_db, sample_biletix_event
):
    test_session, _ = scraper_test_db
    image_url = "https://example.com/event.jpg"

    event_data = {
        **sample_biletix_event,
        "image_url": image_url,
    }

    event_id = biletix_scraper.save_event_to_database(
        event_data
    )

    assert event_id is not None

    with test_session() as db:
        event = db.get(Event, event_id)
        assert event.image_url == image_url
        assert db.query(Event).count() == 1


@pytest.mark.parametrize(
    "new_image",
    [
        "https://example.com/new.jpg",
        "http://example.com/new.jpg",
        "HTTPS://example.com/new.jpg",
    ],
)
def test_existing_event_image_is_updated(
    scraper_test_db, sample_biletix_event, new_image
):
    test_session, _ = scraper_test_db

    original = {
        **sample_biletix_event,
        "image_url": "https://example.com/old.jpg",
    }

    first_id = biletix_scraper.save_event_to_database(
        original
    )

    updated = {
        **original,
        "image_url": new_image,
        "price": None,
    }

    second_id = biletix_scraper.save_event_to_database(
        updated
    )

    assert first_id == second_id

    with test_session() as db:
        event = db.get(Event, first_id)
        assert event.image_url == new_image
        assert event.price == 250
        assert db.query(Event).count() == 1


@pytest.mark.parametrize(
    "invalid_image",
    [
        None,
        "",
        "invalid-image",
        "ftp://example.com/event.jpg",
        "javascript:alert(1)",
    ],
)
def test_invalid_image_preserves_existing_image(
    scraper_test_db, sample_biletix_event, invalid_image
):
    test_session, _ = scraper_test_db
    original_image = "https://example.com/original.jpg"

    original = {
        **sample_biletix_event,
        "image_url": original_image,
    }

    first_id = biletix_scraper.save_event_to_database(
        original
    )

    updated = {
        **original,
        "image_url": invalid_image,
    }

    second_id = biletix_scraper.save_event_to_database(
        updated
    )

    assert first_id == second_id

    with test_session() as db:
        event = db.get(Event, first_id)
        assert event.image_url == original_image
        assert db.query(Event).count() == 1


def test_changed_event_url_updates_image_without_duplicate(
    scraper_test_db, sample_biletix_event
):
    test_session, _ = scraper_test_db

    original = {
        **sample_biletix_event,
        "image_url": "https://example.com/old.jpg",
    }

    first_id = biletix_scraper.save_event_to_database(
        original
    )

    updated = {
        **original,
        "source_url": original["source_url"].replace(
            "original", "changed"
        ),
        "image_url": "https://example.com/new.jpg",
    }

    second_id = biletix_scraper.save_event_to_database(
        updated
    )

    assert first_id == second_id

    with test_session() as db:
        event = db.get(Event, first_id)
        assert event.image_url == updated["image_url"]
        assert db.query(Event).count() == 1

def test_matched_event_source_url_is_refreshed(
    scraper_test_db, sample_biletix_event
):
    session_factory, _ = scraper_test_db

    original = dict(sample_biletix_event)

    original_id = biletix_scraper.save_event_to_database(
        original
    )

    updated = dict(original)
    updated["source_url"] = (
        "https://www.biletix.com/etkinlik/"
        "TEST01/TURKIYE/tr/updated-date"
    )

    updated_id = biletix_scraper.save_event_to_database(
        updated
    )

    assert updated_id == original_id

    with session_factory() as db:
        assert db.query(Event).count() == 1

        saved = db.get(Event, original_id)

        assert saved.source_url == updated["source_url"]
        assert saved.start_date == original["start_date"]
        assert saved.venue_id == original["venue_id"]


def test_repeated_source_url_refresh_preserves_event_id(
    scraper_test_db, sample_biletix_event
):
    session_factory, _ = scraper_test_db

    event = dict(sample_biletix_event)

    original_id = biletix_scraper.save_event_to_database(
        event
    )

    for day in [20, 21, 22, 22]:
        event["source_url"] = (
            "https://www.biletix.com/etkinlik/"
            f"TEST01/TURKIYE/tr/event-{day}-12-2026"
        )

        saved_id = biletix_scraper.save_event_to_database(
            event
        )

        assert saved_id == original_id

    with session_factory() as db:
        assert db.query(Event).count() == 1

        saved = db.get(Event, original_id)

        assert saved.source_url == event["source_url"]


def test_http_url_does_not_replace_https_url(
    scraper_test_db, sample_biletix_event
):
    session_factory, _ = scraper_test_db

    original = dict(sample_biletix_event)

    original_id = biletix_scraper.save_event_to_database(
        original
    )

    updated = dict(original)
    updated["source_url"] = (
        "http://www.biletix.com/etkinlik/"
        "TEST01/TURKIYE/tr/insecure-url"
    )

    saved_id = biletix_scraper.save_event_to_database(
        updated
    )

    assert saved_id == original_id

    with session_factory() as db:
        assert db.query(Event).count() == 1

        saved = db.get(Event, original_id)

        assert saved.source_url == original["source_url"]


def test_ambiguous_source_url_refresh_preserves_records(
    scraper_test_db, sample_biletix_event
):
    session_factory, _ = scraper_test_db

    original = dict(sample_biletix_event)

    original_id = biletix_scraper.save_event_to_database(
        original
    )

    duplicate_url = (
        "https://www.biletix.com/etkinlik/"
        "TEST01/TURKIYE/tr/duplicate"
    )

    with session_factory() as db:
        saved = db.get(Event, original_id)

        duplicate = Event(
            title=saved.title,
            description=saved.description,
            category_id=saved.category_id,
            start_date=saved.start_date,
            end_date=saved.end_date,
            venue_id=saved.venue_id,
            source="Biletix",
            source_url=duplicate_url,
            price=saved.price,
        )

        db.add(duplicate)
        db.commit()

    updated = dict(original)
    updated["source_url"] = (
        "https://www.biletix.com/etkinlik/"
        "TEST01/TURKIYE/tr/new-url"
    )

    with pytest.raises(
        ValueError,
        match="Ambiguous Biletix event match"
    ):
        biletix_scraper.save_event_to_database(updated)

    with session_factory() as db:
        records = db.query(Event).all()

        assert len(records) == 2

        assert {e.source_url for e in records} == {
            original["source_url"],
            duplicate_url,
        }


def test_biletix_new_event_tags(
    scraper_test_db, sample_biletix_event
):
    test_session, _ = scraper_test_db

    data = {
        **sample_biletix_event,
        "title": "Caz Konseri",
        "description": "Caz müzik",
        "tags": extract_event_tags(
            "Caz Konseri", "Caz müzik"
        ),
    }

    event_id = biletix_scraper.save_event_to_database(data)

    with test_session() as db:
        event = db.get(Event, event_id)

        assert {tag.name for tag in event.tags} == {
            "Caz", "Konser"
        }

        assert db.query(Event).count() == 1


def test_biletix_existing_event_tag_enrichment(
    scraper_test_db, sample_biletix_event
):
    test_session, _ = scraper_test_db

    data = {
        **sample_biletix_event,
        "title": "Rock Konseri",
    }

    original_id = biletix_scraper.save_event_to_database(data)

    data["tags"] = extract_event_tags(data["title"], None)

    updated_id = biletix_scraper.save_event_to_database(data)

    assert original_id == updated_id

    with test_session() as db:
        event = db.get(Event, original_id)

        assert {tag.name for tag in event.tags} == {
            "Rock", "Konser"
        }

        assert db.query(Event).count() == 1


def test_biletix_repeated_tags_are_unique(
    scraper_test_db, sample_biletix_event
):
    from app.models import Tag, event_tags

    test_session, _ = scraper_test_db

    data = {
        **sample_biletix_event,
        "tags": ["Konser", "Caz", "Konser", "Caz"],
    }

    first_id = biletix_scraper.save_event_to_database(data)
    second_id = biletix_scraper.save_event_to_database(data)

    assert first_id == second_id

    with test_session() as db:
        assert db.query(Event).count() == 1
        assert db.query(Tag).count() == 2
        assert db.query(event_tags).count() == 2


def test_biletix_category_only_tagging(
    scraper_test_db, sample_biletix_event
):
    test_session, _ = scraper_test_db

    data = {
        **sample_biletix_event,
        "title": "Nurettin Rençber",
        "category": "Konser",
        "description": None,
        "tags": [],
    }

    first_id = biletix_scraper.save_event_to_database(data)
    second_id = biletix_scraper.save_event_to_database(data)

    assert first_id == second_id

    with test_session() as db:
        event = db.get(Event, first_id)

        assert {tag.name for tag in event.tags} == {"Konser"}
        assert db.query(Event).count() == 1


def test_biletix_existing_category_tag_enrichment(
    scraper_test_db, sample_biletix_event
):
    from app.models import Tag, event_tags

    test_session, _ = scraper_test_db

    data = {
        **sample_biletix_event,
        "title": "Madrigal",
        "category": "Konser",
        "description": None,
        "tags": [],
    }

    event_id = biletix_scraper.save_event_to_database(data)

    with test_session() as db:
        event = db.get(Event, event_id)
        event.tags.clear()
        db.commit()

    assert (
        biletix_scraper.save_event_to_database(data)
        == event_id
    )

    assert (
        biletix_scraper.save_event_to_database(data)
        == event_id
    )

    with test_session() as db:
        event = db.get(Event, event_id)

        assert {tag.name for tag in event.tags} == {"Konser"}
        assert db.query(Event).count() == 1
        assert db.query(Tag).count() == 1
        assert db.query(event_tags).count() == 1
