from datetime import datetime

import pytest
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Event, Category, Tag, event_tags
from app.scrapers.biletix_scraper import (
    classify_event_category,
    extract_event_tags,
)
from app.services.tag_service import assign_event_tags


FAMILY_URL = (
    "https://www.biletix.com/etkinlik/TEST01/"
    "TURKIYE/tr/family-rapunzel-ankara"
)


@pytest.mark.parametrize(
    "title, description, current, expected",
    [
        ("PARFÜM ATÖLYESİ", "", "Diğer", "Atölye"),
        ("Seramik Workshop", "", "Diğer", "Atölye"),
        ("Ankara Mum Atölyesi", "", "Diğer", "Atölye"),
        ("Heykel - Groot", "Bir deneyim atölyesi", "Diğer", "Atölye"),
        ("Hisleri Harika", None, "Diğer", "Atölye"),
        ("Vision Board Atölyesi", "", "Diğer", "Atölye"),
        ("Fındıkkıran Bale Gösterisi", "", "Diğer", "Bale"),
        ("Hayal Adası Müzikali", "Çocuk tiyatrosu", "Diğer", "Müzikal"),
        ("Opera Gecesi", "", "Diğer", "Opera"),
        ("Kids Zone", "Sanat atölyesi", "Diğer", "Çocuk Etkinliği"),
        ("Wonderluma", "Konser ve stand-up", "Diğer", "Aile / Eğlence"),
        ("Elsa", "Tiyatro macerasıyla", "Diğer", "Tiyatro"),
        ("Kübik Prens", "Tiyatral çocuk gösterisi", "Diğer", "Tiyatro"),
        ("Küçük Prens", "Sahne uyarlamasıyla", "Diğer", "Tiyatro"),
        ("Nasreddin Hoca", "Kukla oyunu", "Diğer", "Tiyatro"),
        ("Bilim Show", "", "Diğer", "Çocuk Etkinliği"),
        ("Sanat Buluşması", "Söyleşide yerinizi alın", "Diğer", "Panel"),
        ("Akvaryum Gezisi", "", "Diğer", "Aile / Eğlence"),
        ("Sergi", "", "Diğer", "Müze / Sergi"),
        ("Skyview", "", "Diğer", "Gezi / Deneyim"),
        ("Rapunzel", "", "Diğer", "Diğer"),
        ("Eşleşmeli Kış Tadımı", "", "Diğer", "Diğer"),
        ("Konser", "Sanat atölyesi", "Konser", "Konser"),
        ("Bale", "Tiyatro oyunu", "Bale", "Bale"),
        ("Parfüm Atölyesi", "", "Di?er", "Atölye"),
        (None, None, "Diğer", "Diğer"),
    ],
)
def test_category_rules(title, description, current, expected):
    assert classify_event_category(
        title, description, current
    ) == expected


@pytest.mark.parametrize(
    "title, description, current, url, expected",
    [
        ("Rapunzel", "Masalsı macera", "Diğer", FAMILY_URL, "Çocuk Etkinliği"),
        ("Rapunzel", "Masalsı macera", "Diğer", None, "Diğer"),
        ("Fındıkkıran", None, "Diğer", FAMILY_URL, "Diğer"),
        ("Çocuk Tiyatrosu", "", "Diğer", FAMILY_URL, "Tiyatro"),
        ("Konser", "Aile etkinliği", "Konser", FAMILY_URL, "Konser"),
        (
            "Rapunzel", "Masalsı macera", "Diğer",
            FAMILY_URL.replace("www.biletix.com", "example.com"),
            "Diğer",
        ),
        (
            "Rapunzel", "Masalsı macera", "Diğer",
            FAMILY_URL.replace("https://", "http://"),
            "Diğer",
        ),
        (
            "Rapunzel", "Masalsı macera", "Diğer",
            FAMILY_URL.replace("family-", "other-"),
            "Diğer",
        ),
    ],
)
def test_source_url_classification(
    title, description, current, url, expected
):
    assert classify_event_category(
        title, description, current, source_url=url
    ) == expected


@pytest.mark.parametrize(
    "title, description, expected",
    [
        ("Nurettin Rençber", "4 Mevsim Tiyatro Salonu", False),
        ("Canlı Konser", "Tiyatro Sahnesi", False),
        ("Müzik Gecesi", "Tiyatro salonunda gerçekleşecek", False),
        ("Çocuk Tiyatrosu", "4 Mevsim Tiyatro Salonu", True),
        ("Çizmeli Kedi", "Çocuk oyunu", True),
        ("Hamlet", "Tiyatro oyunu tiyatro salonunda", True),
    ],
)
def test_theater_context(title, description, expected):
    assert (
        "Tiyatro" in extract_event_tags(title, description)
    ) == expected


def test_tag_database_persistence():
    engine = create_engine("sqlite:///:memory:")

    try:
        Base.metadata.create_all(engine)

        with Session(engine) as db:
            category = Category(name="Atölye")
            db.add(category)
            db.flush()

            first = Event(
                title="Parfüm Atölyesi",
                category_id=category.id,
                start_date=datetime(2099, 1, 1, 14),
            )

            second = Event(
                title="Seramik Atölyesi",
                category_id=category.id,
                start_date=datetime(2099, 1, 2, 15),
            )

            db.add_all([first, second])
            db.flush()

            assert assign_event_tags(
                db, first, ["Parfüm", "Atölye"]
            ) is True

            assert assign_event_tags(
                db, first, ["Parfüm", "Atölye", "Parfüm"]
            ) is False

            assert assign_event_tags(
                db, second, ["Seramik", "Atölye"]
            ) is True

            assert assign_event_tags(
                db, first, ["Sanat"]
            ) is True

            assert assign_event_tags(
                db, first, ["", " ", "   "]
            ) is False

            db.commit()

            first_id = first.id
            second_id = second.id

        with Session(engine) as db:
            first = db.get(Event, first_id)
            second = db.get(Event, second_id)

            assert {t.name for t in first.tags} == {
                "Parfüm", "Atölye", "Sanat"
            }

            assert {t.name for t in second.tags} == {
                "Seramik", "Atölye"
            }

            assert db.scalar(
                select(func.count()).select_from(Tag)
            ) == 4

            assert db.scalar(
                select(func.count()).select_from(event_tags)
            ) == 5

            assert db.scalar(
                select(func.count()).select_from(Event)
            ) == 2

    finally:
        engine.dispose()
