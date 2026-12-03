"""İş birlikçi filtreleme testleri (app/services/collaborative.py)."""
from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal
from app.models import Category, Event, User
from app.services.collaborative import collaborative_scores, neighbors


@pytest.fixture()
def seed(client):
    db = SessionLocal()
    konser, tiyatro = Category(name="konser"), Category(name="tiyatro")
    db.add_all([konser, tiyatro])
    db.flush()
    now = datetime.now(timezone.utc)
    ev = {
        # Geçmiş etkinlikler de zevk benzerliği için kullanılır
        "gecmis_caz": Event(title="Geçen Ayki Caz", category_id=konser.id, start_date=now - timedelta(days=20)),
        "caz": Event(title="Caz Gecesi", category_id=konser.id, start_date=now + timedelta(days=10)),
        "rock": Event(title="Rock Konseri", category_id=konser.id, start_date=now + timedelta(days=5)),
        "hamlet": Event(title="Hamlet", category_id=tiyatro.id, start_date=now + timedelta(days=12)),
        "bale": Event(title="Kuğu Gölü", category_id=tiyatro.id, start_date=now + timedelta(days=2)),
    }
    db.add_all(ev.values())
    db.commit()
    ids = {k: e.id for k, e in ev.items()} | {"konser": konser.id, "tiyatro": tiyatro.id}
    db.close()
    return ids


def make_user(client, email):
    res = client.post("/api/auth/register", json={"email": email, "password": "gizli1234", "name": "X"})
    data = res.json()["data"]
    return data["user"]["id"], {"Authorization": f"Bearer {data['access_token']}"}


def fav(client, h, event_id):
    client.post(f"/api/users/me/favorites/{event_id}", headers=h)


def scores_for(user_id):
    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        return collaborative_scores(db, user), neighbors(db, user)
    finally:
        db.close()


def test_new_user_has_no_collaborative_signal(client, seed):
    uid, _ = make_user(client, "yeni@x.com")
    scores, nbrs = scores_for(uid)
    assert scores == {} and nbrs == []


def test_similar_users_drive_scores(client, seed):
    # Ayşe ve Can ikisi de geçen ayki caz konserini sevdi; Can ayrıca Hamlet'i sevdi.
    # Deniz ise tamamen farklı zevkte: sadece Kuğu Gölü.
    ayse, ha = make_user(client, "ayse@x.com")
    _, hc = make_user(client, "can@x.com")
    _, hd = make_user(client, "deniz@x.com")
    fav(client, ha, seed["gecmis_caz"])
    fav(client, hc, seed["gecmis_caz"])
    fav(client, hc, seed["hamlet"])
    fav(client, hd, seed["bale"])

    scores, nbrs = scores_for(ayse)
    assert [n for n, _ in nbrs] != [] and all(s > 0 for _, s in nbrs)
    assert scores.get(seed["hamlet"]) == 1.0
    assert seed["bale"] not in scores  # Deniz Ayşe'ye benzemiyor


def test_dismiss_and_low_ratings_are_not_recommended(client, seed):
    ayse, ha = make_user(client, "ayse@x.com")
    _, hc = make_user(client, "can@x.com")
    fav(client, ha, seed["gecmis_caz"])
    fav(client, hc, seed["gecmis_caz"])
    client.post(f"/api/events/{seed['rock']}/rating", json={"rating": 1}, headers=hc)
    client.post("/api/interactions", json={"event_id": seed["bale"], "type": "dismiss"}, headers=hc)

    scores, _ = scores_for(ayse)
    assert seed["rock"] not in scores and seed["bale"] not in scores


def test_recommendations_use_collaborative_reason(client, seed):
    _, ha = make_user(client, "ayse@x.com")
    for i in range(2):
        _, h = make_user(client, f"komsu{i}@x.com")
        fav(client, h, seed["gecmis_caz"])
        fav(client, h, seed["hamlet"])
    fav(client, ha, seed["gecmis_caz"])

    data = client.get("/api/recommendations", headers=ha).json()["data"]
    by_title = {d["event"]["title"]: d for d in data}
    titles = [d["event"]["title"] for d in data]
    # Hamlet Ayşe'nin ilgilendiği kategoride değil ama benzer kullanıcılar sevdiği için
    # aynı kategorideki Kuğu Gölü'nün önüne geçer.
    assert by_title["Hamlet"]["reason"] == "Benzer zevkteki kullanıcılar beğendi"
    assert titles.index("Hamlet") < titles.index("Kuğu Gölü")


def test_interests_only_user_falls_back_to_content(client, seed):
    # Cold start: sadece ilgi alanı seçmiş kullanıcıda iş birlikçi sinyal yok
    _, h = make_user(client, "ayse@x.com")
    client.put("/api/users/me/interests", json={"category_ids": [seed["tiyatro"]]}, headers=h)
    data = client.get("/api/recommendations", headers=h).json()["data"]
    assert {d["event"]["title"] for d in data[:2]} == {"Hamlet", "Kuğu Gölü"}
    assert all(d["reason"] != "Benzer zevkteki kullanıcılar beğendi" for d in data)
