"""Aramada saat ve ilçe ifadeleri (app/services/query_context.py)."""
from datetime import timedelta

from app.core.timeutil import now_local
from app.database import SessionLocal
from app.models import Category, Event, Venue
from app.services.query_context import district_of, parse_context


def test_time_and_district_phrases_are_parsed():
    c = parse_context("bu akşam Çankaya'da caz")
    assert (c.hours, c.tonight, c.district_id, c.remaining_text) == ((17, 24), True, "cankaya", "caz")

    c = parse_context("hafta içi akşam tiyatro")
    assert c.weekdays_only and c.time_label == "akşam" and c.remaining_text == "tiyatro"

    assert parse_context("çankaya da konser").district_id == "cankaya"
    assert parse_context("Keçiörendeki çocuk etkinlikleri").district_id == "kecioren"
    # etkinlik adı olan "gecesi" ve ilçe adına benzeyen kelimeler eşleşmez
    assert parse_context("caz gecesi").hours is None
    assert parse_context("balayı için romantik").district_id is None


def test_district_is_found_from_coordinates():
    assert district_of(39.9208, 32.8541) == "cankaya"      # Kızılay
    assert district_of("39.9667", "32.8667") == "kecioren"  # metin olarak gelen koordinat
    assert district_of(None, None) is None


def test_search_filters_by_time_of_day_and_district(client):
    db = SessionLocal()
    cat = Category(name="Konser")
    kizilay = Venue(name="Kızılay Sahnesi", city="Ankara", latitude=39.9208, longitude=32.8541)
    kecioren = Venue(name="Keçiören Salonu", city="Ankara", latitude=39.9667, longitude=32.8667)
    db.add_all([cat, kizilay, kecioren])
    db.flush()
    day = (now_local() + timedelta(days=2)).replace(minute=0, second=0, microsecond=0)
    db.add_all([
        Event(title="Akşam Konseri", category_id=cat.id, venue_id=kizilay.id, start_date=day.replace(hour=20)),
        Event(title="Sabah Konseri", category_id=cat.id, venue_id=kizilay.id, start_date=day.replace(hour=10)),
        Event(title="Keçiören Konseri", category_id=cat.id, venue_id=kecioren.id, start_date=day.replace(hour=21)),
    ])
    db.commit()
    db.close()

    def titles(q):
        return {e["title"] for e in client.get("/api/search", params={"q": q}).json()["data"]}

    assert titles("akşam") == {"Akşam Konseri", "Keçiören Konseri"}
    assert titles("sabah") == {"Sabah Konseri"}
    assert titles("Çankaya'da") == {"Akşam Konseri", "Sabah Konseri"}
    assert titles("keçiören akşam") == {"Keçiören Konseri"}
    meta = client.get("/api/search", params={"q": "çankaya akşam"}).json()["meta"]["parsed_filters"]
    assert meta["district"] == "Çankaya" and meta["time_of_day"] == "akşam"
