"""Öneri listesinin çeşitliliği: tek bir kategori listenin tamamını kaplamamalı."""
from collections import Counter
from datetime import timedelta

from app.core.timeutil import now_local
from app.database import SessionLocal
from app.models import Category, Event


def _seed():
    db = SessionLocal()
    cats = {n: Category(name=n) for n in ("Konser", "Tiyatro", "Müze / Sergi", "Opera")}
    db.add_all(cats.values())
    db.flush()
    now = now_local()
    ids = {}
    for name, n in (("Konser", 15), ("Tiyatro", 15), ("Müze / Sergi", 5), ("Opera", 5)):
        for i in range(n):
            e = Event(title=f"{name} {i}", category_id=cats[name].id, start_date=now + timedelta(days=1 + i))
            db.add(e)
            db.flush()
            ids.setdefault(name, []).append(e.id)
    db.commit()
    cat_ids = {n: c.id for n, c in cats.items()}
    db.close()
    return cat_ids, ids


def _user(client):
    res = client.post("/api/auth/register", json={"email": "d@x.com", "password": "gizli1234", "name": "D"})
    return {"Authorization": f"Bearer {res.json()['data']['access_token']}"}


def test_list_follows_interest_proportions_instead_of_one_category(client):
    cat_ids, ids = _seed()
    h = _user(client)
    client.put("/api/users/me/interests", json={"category_ids": [cat_ids["Konser"], cat_ids["Tiyatro"]]}, headers=h)
    for eid in ids["Konser"][:4]:  # konser ilgisi tiyatrodan güçlü
        client.post(f"/api/users/me/favorites/{eid}", headers=h)

    data = client.get("/api/recommendations?limit=10", headers=h).json()["data"]
    counts = Counter(r["event"]["category"]["name"] for r in data)
    assert len(data) == 10
    assert counts["Konser"] > counts["Tiyatro"] >= 2   # oran korunur ama tiyatro da yer alır
    assert set(counts) - {"Konser", "Tiyatro"}          # en az bir keşif önerisi


def test_interest_in_category_without_events_maps_to_similar_name(client):
    cat_ids, ids = _seed()
    db = SessionLocal()
    sergi = Category(name="sergi")  # etkinliği olmayan eski kategori
    db.add(sergi)
    db.commit()
    sergi_id = sergi.id
    db.close()
    h = _user(client)
    client.put("/api/users/me/interests", json={"category_ids": [sergi_id, cat_ids["Konser"]]}, headers=h)

    data = client.get("/api/recommendations?limit=10", headers=h).json()["data"]
    counts = Counter(r["event"]["category"]["name"] for r in data)
    assert counts["Müze / Sergi"] >= 3
