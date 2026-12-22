from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal
from app.models import Category, Event, Venue


@pytest.fixture()
def seed(client):
    db = SessionLocal()
    konser, tiyatro = Category(name="konser"), Category(name="tiyatro")
    db.add_all([konser, tiyatro])
    db.flush()
    now = datetime.now(timezone.utc)
    ev = {
        "caz": Event(
            title="Caz Gecesi",
            description="Akustik caz performansı",
            category_id=konser.id,
            start_date=now + timedelta(days=3),
            price=100,
        ),
        "rock": Event(
            title="Rock Konseri",
            category_id=konser.id,
            start_date=now + timedelta(days=20),
            price=500,
        ),
        "hamlet": Event(
            title="Hamlet",
            category_id=tiyatro.id,
            start_date=now + timedelta(days=1),
            price=None,
        ),
    }
    db.add_all(ev.values())
    db.commit()
    ids = {k: e.id for k, e in ev.items()} | {"konser": konser.id, "tiyatro": tiyatro.id}
    db.close()
    return ids


def titles(res):
    return [r["title"] for r in res.json()["data"]]


def test_search_without_filters_returns_all(client, seed):
    res = client.get("/api/search")
    assert res.status_code == 200
    assert res.json()["meta"]["total"] == 3
    assert set(titles(res)) == {"Caz Gecesi", "Rock Konseri", "Hamlet"}


def test_search_by_keyword_matches_title_and_description(client, seed):
    assert titles(client.get("/api/search", params={"q": "caz"})) == ["Caz Gecesi"]
    assert titles(client.get("/api/search", params={"q": "akustik"})) == ["Caz Gecesi"]


def test_search_filters_by_category(client, seed):
    res = client.get("/api/search", params={"category_id": seed["tiyatro"]})
    assert titles(res) == ["Hamlet"]


def test_search_filters_by_price_range(client, seed):
    res = client.get("/api/search", params={"price_max": 200})
    assert titles(res) == ["Caz Gecesi"]


def test_search_filters_by_date_range(client, seed):
    now = datetime.now(timezone.utc)
    res = client.get(
        "/api/search",
        params={"date_from": now.isoformat(), "date_to": (now + timedelta(days=5)).isoformat()},
    )
    assert set(titles(res)) == {"Caz Gecesi", "Hamlet"}


def test_search_pagination(client, seed):
    res = client.get("/api/search", params={"page": 1, "limit": 2})
    assert res.json()["meta"] == {"total": 3, "page": 1, "limit": 2, "parsed_filters": None, "ranking": None}
    assert len(res.json()["data"]) == 2


# --- Hafta 4: doğal dil sorgusu /search'e bağlandı ---

def test_natural_language_query_applies_parsed_filters(client, seed):
    res = client.get("/api/search", params={"q": "ucuz bir konser"})
    assert titles(res) == ["Caz Gecesi"]


def test_natural_language_meta_shows_parsed_filters(client, seed):
    res = client.get("/api/search", params={"q": "ucuz bir konser"})
    parsed = res.json()["meta"]["parsed_filters"]
    assert parsed["category_id"] == seed["konser"]
    assert parsed["price_max"] == 150
    assert parsed["keywords"] is None


def test_explicit_price_overrides_parsed_price(client, seed):
    res = client.get("/api/search", params={"q": "ucuz bir konser", "price_max": 1000})
    assert set(titles(res)) == {"Caz Gecesi", "Rock Konseri"}
    # Şeffaflık için doğal dilden ne anlaşıldığı hâlâ gösterilir, geçersiz kılınsa da.
    assert res.json()["meta"]["parsed_filters"]["price_max"] == 150


def test_leftover_keywords_still_match_title(client, seed):
    res = client.get("/api/search", params={"q": "caz"})
    assert titles(res) == ["Caz Gecesi"]


# --- Harita görünümü (İrem): mekân koordinatları ---

def test_search_includes_venue_coordinates_for_map(client, seed):
    db = SessionLocal()
    venue = Venue(name="IF Performance Hall", city="Ankara", latitude="39.9040", longitude="32.8610")
    db.add(venue)
    db.flush()
    event = db.get(Event, seed["caz"])
    event.venue_id = venue.id
    db.add(event)
    db.commit()
    db.close()

    res = client.get("/api/search", params={"q": "caz"})
    venue_out = res.json()["data"][0]["venue"]
    assert venue_out["name"] == "IF Performance Hall"
    assert venue_out["latitude"] == 39.9040
    assert venue_out["longitude"] == 32.8610


def test_search_venue_is_null_when_event_has_no_venue(client, seed):
    res = client.get("/api/search", params={"q": "caz"})
    assert res.json()["data"][0]["venue"] is None


def test_search_results_include_source_and_venue_coordinates(client):
    """Harita, demo veriyi işaretlemek ve mekânı yerleştirmek için bu alanları kullanır."""
    db = SessionLocal()
    cat = Category(name="sergi")
    venue = Venue(name="Test Galeri", city="Ankara", latitude="39.92", longitude="32.85")
    db.add_all([cat, venue])
    db.flush()
    db.add(
        Event(
            title="Demo Sergi",
            category_id=cat.id,
            start_date=datetime.now(timezone.utc) + timedelta(days=2),
            source="demo",
            venue_id=venue.id,
        )
    )
    db.commit()
    db.close()

    item = client.get("/api/search").json()["data"][0]
    assert item["source"] == "demo"
    assert item["venue"]["latitude"] == 39.92
    assert item["venue"]["longitude"] == 32.85

# --- Turkish search and active event regression tests ---

@pytest.fixture()
def seed_active_events(seed):
    db = SessionLocal()
    now = datetime.now(timezone.utc)

    db.add_all([
        Event(
            title="Çizmeli Kedi",
            category_id=seed["tiyatro"],
            start_date=now + timedelta(days=3),
        ),
        Event(
            title="Devam Eden Parfüm Atölyesi",
            category_id=seed["tiyatro"],
            start_date=now - timedelta(days=5),
            end_date=now + timedelta(days=5),
        ),
        Event(
            title="Bitmiş Parfüm Atölyesi",
            category_id=seed["tiyatro"],
            start_date=now - timedelta(days=10),
            end_date=now - timedelta(days=5),
        ),
        Event(
            title="Geçmiş Etkinlik",
            category_id=seed["tiyatro"],
            start_date=now - timedelta(days=3),
        ),
    ])

    db.commit()
    db.close()


@pytest.mark.parametrize("keyword", [
    "çizmeli kedi",
    "Çizmeli Kedi",
    "ÇİZMELİ KEDİ",
    "çizmeli",
])
def test_search_turkish_case_insensitive(
    client, seed_active_events, keyword
):
    res = client.get(
        "/api/search",
        params={"q": keyword},
    )

    assert res.status_code == 200
    assert titles(res) == ["Çizmeli Kedi"]


def test_active_search_includes_ongoing_events(
    client, seed_active_events
):
    res = client.get(
        "/api/search",
        params={"active_only": True},
    )

    assert res.status_code == 200
    assert "Devam Eden Parfüm Atölyesi" in titles(res)


def test_active_search_excludes_past_events(
    client, seed_active_events
):
    res = client.get(
        "/api/search",
        params={"active_only": True},
    )

    assert res.status_code == 200
    assert "Bitmiş Parfüm Atölyesi" not in titles(res)
    assert "Geçmiş Etkinlik" not in titles(res)


def test_active_search_includes_future_events(
    client, seed_active_events
):
    res = client.get(
        "/api/search",
        params={"active_only": True},
    )

    assert res.status_code == 200
    assert "Çizmeli Kedi" in titles(res)


def test_active_search_combines_keyword_filter(
    client, seed_active_events
):
    res = client.get(
        "/api/search",
        params={"q": "parfüm", "active_only": True},
    )

    assert res.status_code == 200
    assert titles(res) == ["Devam Eden Parfüm Atölyesi"]
    assert res.json()["meta"]["total"] == 1


def test_default_search_excludes_finished_events(
    client, seed_active_events
):
    """/events gibi: date_from/date_to verilmeden arama yapılınca bitmiş etkinlikler
    (ör. geçmişte kalan bir "Hamlet" seansı) sonuca karışmaz; `active_only` ile aynı
    "bitmemiş" tanımı kullanılır, bu yüzden hâlâ devam eden çok günlük etkinlik kalır."""
    res = client.get(
        "/api/search",
        params={"q": "parfüm"},
    )

    assert res.status_code == 200
    assert titles(res) == ["Devam Eden Parfüm Atölyesi"]


def test_search_include_past_restores_old_behavior(
    client, seed_active_events
):
    res = client.get(
        "/api/search",
        params={"q": "parfüm", "include_past": True},
    )

    assert res.status_code == 200
    assert set(titles(res)) == {
        "Devam Eden Parfüm Atölyesi",
        "Bitmiş Parfüm Atölyesi",
    }


def test_default_search_respects_explicit_date_range(
    client, seed_active_events
):
    """Kullanıcı açıkça bir tarih aralığı istediyse (ör. geçmiş bir haftayı), varsayılan
    "bitmemiş" filtresi araya girmez."""
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    res = client.get(
        "/api/search",
        params={
            "q": "parfüm",
            # Yalnızca "Bitmiş Parfüm Atölyesi"nin başlangıcını (-10g) kapsar;
            # "Devam Eden"inki (-5g) aralığın dışında kalır.
            "date_from": (now - timedelta(days=12)).isoformat(),
            "date_to": (now - timedelta(days=8)).isoformat(),
        },
    )

    assert res.status_code == 200
    assert titles(res) == ["Bitmiş Parfüm Atölyesi"]