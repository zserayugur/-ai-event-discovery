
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
