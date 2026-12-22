from datetime import datetime, timedelta

import pytest

from app.database import SessionLocal
from app.models import Event, Venue
from app.scrapers import cso_scraper, opera_scraper


@pytest.fixture(params=["cso", "opera"])
def event_scenario(client, monkeypatch, request):
    source = request.param
    scraper = (
        cso_scraper if source == "cso"
        else opera_scraper
    )

    offer_state = {"value": None}

    monkeypatch.setattr(
        scraper.biletinial,
        "fetch_offer",
        lambda *args, **kwargs: offer_state["value"],
    )

    with SessionLocal() as db:
        start = datetime.now(scraper.TR_TZ) + timedelta(days=30)

        if source == "cso":
            category_id = scraper.get_or_create_category(
                db, "Konser"
            )

            item = {
                "title": "Caz Konseri",
                "description": "Caz music",
                "source_url": "https://example.com/cso",
                "ticket_url": "https://biletinial.com/test-cso",
                "saloon": "Test Salonu",
                "start_date": start,
                "image_url": None,
            }

            def save():
                return scraper.save_event(
                    db, item, category_id
                )

        else:
            item = {
                "eserAdi": "Opera Gecesi",
                "oyunTarihi": start.replace(
                    tzinfo=None
                ).isoformat(),
                "eserKonu": "Opera",
                "sahneAdi": "Test Sahnesi",
                "seoFullUrl": "https://biletinial.com/test-opera",
                "afisler": [],
            }

            def save():
                return scraper.save_event(db, item)

        assert save() == "eklendi"

        event = db.query(Event).one()

        yield db, event.id, event.venue_id, save, offer_state


@pytest.mark.parametrize(
    "existing, incoming, expected",
    [
        (
            (None, None),
            (39.93, 32.85),
            ("39.93", "32.85"),
        ),
        (
            ("39.93", None),
            (39.95, 32.87),
            ("39.95", "32.87"),
        ),
        (
            ("32.70365183693819", "6830"),
            (39.93, 32.85),
            ("39.93", "32.85"),
        ),
        (
            ("NaN", "32.85"),
            (39.93, 32.85),
            ("39.93", "32.85"),
        ),
        (
            ("39.93", "32.85"),
            (39.95, 32.87),
            ("39.93", "32.85"),
        ),
        (
            ("39.93", "32.85"),
            (39.93, 6830),
            ("39.93", "32.85"),
        ),
        (
            (None, None),
            (39.93, 6830),
            (None, None),
        ),
        (
            (None, None),
            (None, None),
            (None, None),
        ),
    ],
)
def test_existing_event_coordinate_repair(
    event_scenario, existing, incoming, expected
):
    db, event_id, venue_id, save, offer_state = event_scenario

    venue = db.get(Venue, venue_id)
    venue.latitude, venue.longitude = existing
    venue.address = "Original Address"
    db.commit()

    offer_state["value"] = {
        "latitude": incoming[0],
        "longitude": incoming[1],
        "address": "New Address",
    }

    expected_status = (
        "koordinat_guncellendi"
        if existing != expected
        else "zaten_kayitli"
    )

    assert save() == expected_status
    db.expire_all()

    event = db.get(Event, event_id)
    venue = db.get(Venue, venue_id)

    assert event.venue_id == venue_id
    assert (venue.latitude, venue.longitude) == expected
    assert venue.address == "Original Address"
    assert db.query(Event).count() == 1
    assert db.query(Venue).count() == 1

    assert save() == "zaten_kayitli"
    db.expire_all()

    venue = db.get(Venue, venue_id)

    assert (venue.latitude, venue.longitude) == expected
    assert db.query(Event).count() == 1
    assert db.query(Venue).count() == 1


@pytest.mark.parametrize("update_price", [True, False])
def test_combined_event_updates(event_scenario, update_price):
    db, event_id, venue_id, save, offer_state = event_scenario

    event = db.get(Event, event_id)
    venue = db.get(Venue, venue_id)

    original_tags = {tag.name for tag in event.tags}
    assert original_tags

    event.price = None
    event.tags.clear()
    venue.latitude = None
    venue.longitude = None

    db.commit()

    offer_state["value"] = {
        "latitude": 39.93,
        "longitude": 32.85,
        "price": 250 if update_price else None,
        "sold_out": False,
    }

    expected_status = (
        "fiyat_tamamlandi"
        if update_price
        else "koordinat_guncellendi"
    )

    assert save() == expected_status

    db.expire_all()

    event = db.get(Event, event_id)
    venue = db.get(Venue, venue_id)

    assert event.venue_id == venue_id
    assert (venue.latitude, venue.longitude) == ("39.93", "32.85")
    assert {tag.name for tag in event.tags} == original_tags

    if update_price:
        assert event.price == 250
    else:
        assert event.price is None

    assert db.query(Event).count() == 1
    assert db.query(Venue).count() == 1

    assert save() == "zaten_kayitli"
