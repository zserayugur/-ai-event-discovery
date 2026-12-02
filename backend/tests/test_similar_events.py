from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal
from app.models import Category, Event


@pytest.fixture()
def seed(client):
    db = SessionLocal()
    konser, tiyatro = Category(name="konser"), Category(name="tiyatro")
    db.add_all([konser, tiyatro])
    db.flush()
    now = datetime.now(timezone.utc)
    ev = {
        "caz": Event(title="Caz Gecesi", category_id=konser.id, start_date=now + timedelta(days=3)),
        "rock": Event(title="Rock Konseri", category_id=konser.id, start_date=now + timedelta(days=10)),
        "blues": Event(title="Blues Akşamı", category_id=konser.id, start_date=now + timedelta(days=20)),
        "hamlet": Event(title="Hamlet", category_id=tiyatro.id, start_date=now + timedelta(days=5)),
        "gecmis_caz": Event(title="Geçmiş Caz", category_id=konser.id, start_date=now - timedelta(days=5)),
    }
    db.add_all(ev.values())
    db.commit()
    ids = {k: e.id for k, e in ev.items()}
    db.close()
    return ids


def make_user(client, email):
    res = client.post("/api/auth/register", json={"email": email, "password": "gizli1234", "name": "X"})
    return {"Authorization": f"Bearer {res.json()['data']['access_token']}"}


def titles(res):
    return [r["event"]["title"] for r in res.json()["data"]]


def test_unknown_event_returns_404(client, seed):
    res = client.get("/api/events/999999/similar")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "EVENT_NOT_FOUND"


def test_cold_start_falls_back_to_same_category_by_date(client, seed):
    res = client.get(f"/api/events/{seed['caz']}/similar")
    assert titles(res) == ["Rock Konseri", "Blues Akşamı"]
    assert all(r["reason"] == "Konser kategorisinde yaklaşan etkinlik" for r in res.json()["data"])


def test_excludes_past_events_from_fallback(client, seed):
    res = client.get(f"/api/events/{seed['rock']}/similar")
    assert "Geçmiş Caz" not in titles(res)


def test_collaborative_signal_outranks_cold_start(client, seed):
    # Üç kullanıcı hem caz'ı hem hamlet'i favoriliyor -> ortak beğeni sinyali
    for i in range(3):
        h = make_user(client, f"co{i}@x.com")
        client.post(f"/api/users/me/favorites/{seed['caz']}", headers=h)
        client.post(f"/api/users/me/favorites/{seed['hamlet']}", headers=h)

    res = client.get(f"/api/events/{seed['caz']}/similar")
    t = titles(res)
    assert t[0] == "Hamlet"
    assert res.json()["data"][0]["reason"] == "Bunu beğenenler bunu da beğendi"
    assert res.json()["data"][0]["score"] == 1.0


def test_high_rating_counts_as_positive_signal(client, seed):
    h = make_user(client, "seray@x.com")
    client.post(f"/api/users/me/favorites/{seed['caz']}", headers=h)
    client.post(f"/api/events/{seed['blues']}/rating", json={"rating": 5}, headers=h)

    res = client.get(f"/api/events/{seed['caz']}/similar")
    assert "Blues Akşamı" in titles(res)


def test_low_rating_is_not_a_positive_signal(client, seed):
    h = make_user(client, "seray@x.com")
    client.post(f"/api/users/me/favorites/{seed['caz']}", headers=h)
    client.post(f"/api/events/{seed['blues']}/rating", json={"rating": 2}, headers=h)

    res = client.get(f"/api/events/{seed['caz']}/similar")
    assert res.json()["data"][0]["reason"] != "Bunu beğenenler bunu da beğendi"


def test_target_event_itself_is_excluded(client, seed):
    res = client.get(f"/api/events/{seed['caz']}/similar")
    assert "Caz Gecesi" not in titles(res)


def test_limit_is_respected(client, seed):
    res = client.get(f"/api/events/{seed['caz']}/similar", params={"limit": 1})
    assert len(res.json()["data"]) == 1
