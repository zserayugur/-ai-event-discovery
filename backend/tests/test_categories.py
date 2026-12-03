from app.database import SessionLocal
from app.models import Category


def test_categories_empty(client):
    res = client.get("/api/categories")
    assert res.status_code == 200
    assert res.json() == {"data": []}


def test_categories_sorted_by_name(client):
    db = SessionLocal()
    db.add_all([Category(name="tiyatro"), Category(name="bale"), Category(name="konser")])
    db.commit()
    db.close()

    data = client.get("/api/categories").json()["data"]
    assert [c["name"] for c in data] == ["bale", "konser", "tiyatro"]
    assert all(set(c) == {"id", "name"} for c in data)
