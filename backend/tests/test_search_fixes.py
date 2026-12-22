"""Doğal dil aramasında noktalama/Türkçe ek, pazar günü "hafta sonu" ve çift kategoriler."""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.category_merge import merge_duplicate_categories
from app.core.timeutil import now_local
from app.database import SessionLocal, engine
from app.models import Category, Event, Interest, User
from app.services.query_parser import parse_query

CATEGORIES = {"konser": 1, "Konser": 8, "Tiyatro": 7, "Müze / Sergi": 9, "Opera": 10}
MONDAY = datetime(2026, 3, 2, 10, 0)
SUNDAY = datetime(2026, 12, 20, 14, 0)


# --- Ayrıştırıcı ---

@pytest.mark.parametrize("text", ["hafta sonu,", "Hafta sonu!", "bu hafta sonu, ne var?", "haftasonu"])
def test_weekend_survives_punctuation(text):
    r = parse_query(text, MONDAY, CATEGORIES)
    assert (r.date_from, r.date_to) == (datetime(2026, 3, 7), datetime(2026, 3, 8, 23, 59, 59, 999999))
    assert "sonu" not in (r.keywords or "")


@pytest.mark.parametrize("word", ["konser", "Konser", "konserler", "konsere", "konserde", "KONSERLERİ"])
def test_category_word_with_turkish_suffix(word):
    r = parse_query(f"{word}, ucuz olsun", MONDAY, CATEGORIES)
    assert r.category_ids == [1, 8]
    assert r.price_max == 150
    assert r.keywords == "olsun"


def test_category_word_inside_multi_word_category():
    assert parse_query("sergiler", MONDAY, CATEGORIES).category_ids == [9]
    assert parse_query("tiyatroya gidelim", MONDAY, CATEGORIES).category_ids == [7]


def test_longer_unrelated_word_is_not_a_category():
    r = parse_query("operasyon", MONDAY, CATEGORIES)
    assert r.category_ids == [] and r.category_id is None
    assert r.keywords == "operasyon"


def test_weekend_on_sunday_is_today():
    r = parse_query("bu hafta sonu konser", SUNDAY, CATEGORIES)
    assert (r.date_from, r.date_to) == (datetime(2026, 12, 20), datetime(2026, 12, 20, 23, 59, 59, 999999))


def test_weekend_on_saturday_is_today_and_tomorrow():
    saturday = SUNDAY - timedelta(days=1)
    r = parse_query("hafta sonu", saturday, CATEGORIES)
    assert (r.date_from.date(), r.date_to.date()) == (saturday.date(), SUNDAY.date())


# --- Çift kategoriler ---

@pytest.fixture()
def duplicate_categories(client):
    """Eski veritabanı durumu: demo "konser", scraper "Konser" eklemiş."""
    db = SessionLocal()
    lower, upper = Category(name="konser"), Category(name="Konser")
    db.add_all([lower, upper])
    db.flush()
    soon = now_local() + timedelta(days=2)
    db.add_all([
        Event(title="Demo Caz", category_id=lower.id, start_date=soon),
        Event(title="Senfoni", category_id=upper.id, start_date=soon),
        Event(title="Rock Gecesi", category_id=upper.id, start_date=soon),
    ])
    user = User(email="a@b.com", password_hash="x", name="A")
    other = User(email="c@d.com", password_hash="x", name="C")
    db.add_all([user, other])
    db.flush()
    db.add_all([
        Interest(user_id=user.id, category_id=lower.id, weight=2.0),
        Interest(user_id=user.id, category_id=upper.id, weight=1.0),
        Interest(user_id=other.id, category_id=lower.id, weight=1.0),
    ])
    db.commit()
    ids = {"lower": lower.id, "upper": upper.id, "user": user.id, "other": other.id}
    db.close()
    return ids


def test_search_finds_events_in_both_duplicate_categories(client, duplicate_categories):
    res = client.get("/api/search", params={"q": "konserler"})
    assert {e["title"] for e in res.json()["data"]} == {"Demo Caz", "Senfoni", "Rock Gecesi"}


def test_merge_moves_events_and_interests(client, duplicate_categories):
    ids = duplicate_categories
    assert merge_duplicate_categories(engine) == ["konser -> Konser"]

    db = SessionLocal()
    assert [c.name for c in db.scalars(select(Category))] == ["Konser"]
    assert {e.category_id for e in db.scalars(select(Event))} == {ids["upper"]}
    interests = {(i.user_id, i.category_id, i.weight) for i in db.scalars(select(Interest))}
    assert interests == {(ids["user"], ids["upper"], 2.0), (ids["other"], ids["upper"], 1.0)}
    db.close()

    assert merge_duplicate_categories(engine) == []  # tekrar çalışınca bir şey yapmaz
    assert [c["name"] for c in client.get("/api/categories").json()["data"]] == ["Konser"]
