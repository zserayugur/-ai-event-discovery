"""Etkinlik saatleri Ankara yerel saatiyle saklanır (app/core/timeutil.py)."""
from datetime import datetime, timedelta, timezone

import pytest

from app.core.timeutil import TR_TZ, now_local, to_local
from app.database import SessionLocal
from app.models import Category, Event, Venue


def test_to_local_converts_aware_and_keeps_naive():
    assert to_local(datetime(2026, 12, 26, 17, 0, tzinfo=timezone.utc)) == datetime(2026, 12, 26, 20, 0)
    assert to_local(datetime(2026, 12, 26, 20, 0, tzinfo=TR_TZ)) == datetime(2026, 12, 26, 20, 0)
    assert to_local(datetime(2026, 12, 26, 20, 0)) == datetime(2026, 12, 26, 20, 0)
    assert to_local(None) is None


@pytest.fixture()
def category_id(client):
    db = SessionLocal()
    cat = Category(name="tiyatro")
    db.add(cat)
    db.commit()
    cid = cat.id
    db.close()
    return cid


def _add(category_id, title, start):
    db = SessionLocal()
    # /events yalnızca Ankara'daki, kaynağı belli etkinlikleri listeler
    venue = Venue(name=f"{title} sahnesi", city="Ankara")
    db.add(venue)
    db.flush()
    ev = Event(title=title, category_id=category_id, start_date=start, venue_id=venue.id, source="manual")
    db.add(ev)
    db.commit()
    eid = ev.id
    db.close()
    return eid


def test_utc_source_time_is_shown_in_ankara_time(client, category_id):
    # Çankaya API'si gibi UTC veren bir kaynak: 17:00Z sahnede 20:00'dır.
    eid = _add(category_id, "UTC kaynak", datetime(2030, 1, 5, 17, 0, tzinfo=timezone.utc))
    res = client.get(f"/api/events/{eid}")
    assert res.json()["data"]["start_date"] == "2030-01-05T20:00:00"


def test_started_event_is_not_listed_as_upcoming(client, category_id):
    # Bir saat önce (Ankara saatiyle) başlamış etkinlik artık "yaklaşan" değil.
    _add(category_id, "Başladı", now_local() - timedelta(hours=1))
    _add(category_id, "Yaklaşıyor", now_local() + timedelta(hours=1))

    titles = [e["title"] for e in client.get("/api/events").json()["data"]]
    assert titles == ["Yaklaşıyor"]

    recs = [r["event"]["title"] for r in client.get("/api/recommendations").json()["data"]]
    assert recs == ["Yaklaşıyor"]


def test_search_date_filter_accepts_utc_from_browser(client, category_id):
    # Tarayıcı Ankara'da gece yarısını "...T21:00:00Z" (önceki gün) olarak yollar.
    today = now_local().replace(hour=0, minute=0, second=0, microsecond=0)
    _add(category_id, "Dün gece", today - timedelta(hours=1))
    _add(category_id, "Bugün", today + timedelta(hours=23))
    date_from = today.replace(tzinfo=TR_TZ).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

    res = client.get("/api/search", params={"date_from": date_from})
    assert [e["title"] for e in res.json()["data"]] == ["Bugün"]
