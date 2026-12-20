from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Event, Category, Tag, event_tags
from app.scrapers import (
    opera_scraper,
    cso_scraper,
    cankaya_scraper,
)


@pytest.fixture
def tag_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    try:
        with Session(engine) as db:
            yield db
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    "source",
    ["opera", "cso", "cankaya"],
)
def test_scraper_tag_persistence(
    tag_db, monkeypatch, source
):
    db = tag_db

    def block_external_request(*args, **kwargs):
        raise AssertionError("Unexpected external request")

    monkeypatch.setattr(
        opera_scraper.biletinial,
        "fetch_offer",
        block_external_request,
    )

    if source == "opera":
        item = {
            "eserAdi": "Opera Gecesi",
            "oyunTarihi": (
                datetime.now(opera_scraper.TR_TZ)
                + timedelta(days=30)
            ).replace(tzinfo=None).isoformat(),
            "eserKonu": "Klasik müzik",
            "sahneAdi": "Test Sahnesi",
            "seoFullUrl": "https://example.com/opera",
            "afisler": [],
        }

        expected = {"Opera", "Klasik Müzik"}

        def save():
            return opera_scraper.save_event(db, item)

    elif source == "cso":
        category_id = cso_scraper.get_or_create_category(
            db, "Konser"
        )

        item = {
            "title": "Caz Konseri",
            "description": "Caz müzik",
            "source_url": "https://example.com/cso",
            "ticket_url": "",
            "saloon": "Test Salonu",
            "start_date": (
                datetime.now(cso_scraper.TR_TZ)
                + timedelta(days=30)
            ),
            "image_url": None,
        }

        expected = {"Caz", "Konser"}

        def save():
            return cso_scraper.save_event(
                db, item, category_id
            )

    else:
        start = (
            datetime.now(cankaya_scraper.TURKEY_TZ)
            + timedelta(days=30)
        )

        item = {
            "name": "Seramik Atölyesi",
            "slug": "test-seramik-atolyesi",
            "date": start.isoformat(),
            "endDate": (
                start + timedelta(hours=2)
            ).isoformat(),
            "description": "<p>Seramik atölyesinde sanat</p>",
            "isFree": True,
            "totalSeats": 20,
            "availableSeats": 10,
            "venue": {
                "name": "Test Kültür Merkezi",
                "city": "Ankara",
            },
            "eventCategory": {
                "name": "Atölye",
            },
        }

        expected = {"Seramik", "Atölye", "Sanat"}

        def save():
            return cankaya_scraper.save_event(db, item)

    # 1. New event with automatic tags.
    assert save() == "eklendi"

    event = db.scalars(select(Event)).one()
    event_id = event.id

    assert {tag.name for tag in event.tags} == expected

    # 2. Repeated scrape must not duplicate records.
    assert save() == "zaten_kayitli"

    assert db.scalar(
        select(func.count()).select_from(Event)
    ) == 1

    assert db.scalar(
        select(func.count()).select_from(Tag)
    ) == len(expected)

    assert db.scalar(
        select(func.count()).select_from(event_tags)
    ) == len(expected)

    # 3. Simulate an older event without tags.
    event.tags.clear()
    db.commit()

    assert not event.tags

    # 4. Existing event must be enriched.
    result = save()

    expected_result = (
        "guncellendi"
        if source == "cankaya"
        else "etiket_guncellendi"
    )

    assert result == expected_result

    db.expire_all()

    event = db.get(Event, event_id)

    assert {tag.name for tag in event.tags} == expected

    # 5. Repeated enrichment must be idempotent.
    assert save() == "zaten_kayitli"

    assert db.scalar(
        select(func.count()).select_from(Event)
    ) == 1

    assert db.scalar(
        select(func.count()).select_from(Tag)
    ) == len(expected)

    assert db.scalar(
        select(func.count()).select_from(event_tags)
    ) == len(expected)
