"""Yönetici yetkisi: etkinlik ekleme/düzenleme/silme sadece is_admin kullanıcıya açık."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, inspect, text

from app.core.schema_upgrade import upgrade_schema
from app.database import SessionLocal
from app.models import Category, Event, User, Venue
from scripts import make_admin

START = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()


def register(client, email):
    res = client.post("/api/auth/register", json={"email": email, "password": "gizli1234", "name": "Test"})
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['data']['access_token']}"}


def set_admin(email, value=True):
    db = SessionLocal()
    user = db.query(User).filter_by(email=email).one()
    user.is_admin = value
    db.commit()
    db.close()


@pytest.fixture()
def category_id(client):
    db = SessionLocal()
    cat = Category(name="konser")
    db.add(cat)
    db.commit()
    cid = cat.id
    db.close()
    return cid


@pytest.fixture()
def event_id(client, category_id):
    db = SessionLocal()
    ev = Event(title="Caz Gecesi", category_id=category_id, start_date=datetime.now(timezone.utc) + timedelta(days=3))
    db.add(ev)
    db.commit()
    eid = ev.id
    db.close()
    return eid


def test_new_user_is_not_admin(client):
    headers = register(client, "uye@example.com")
    me = client.get("/api/users/me", headers=headers).json()["data"]
    assert me["is_admin"] is False


def test_create_event_requires_login(client, category_id):
    res = client.post("/api/events", json={"title": "X", "category_id": category_id, "start_date": START})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"


def test_write_endpoints_forbidden_for_normal_user(client, event_id, category_id):
    headers = register(client, "uye@example.com")
    body = {"title": "X", "category_id": category_id, "start_date": START}
    assert client.post("/api/events", json=body, headers=headers).status_code == 403
    assert client.patch(f"/api/events/{event_id}", json={"title": "Y"}, headers=headers).status_code == 403
    res = client.delete(f"/api/events/{event_id}", headers=headers)
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "FORBIDDEN"
    # etkinlik yerinde duruyor
    assert client.get(f"/api/events/{event_id}").status_code == 200


def test_admin_can_create_update_delete(client, category_id):
    headers = register(client, "admin@example.com")
    set_admin("admin@example.com")

    created = client.post(
        "/api/events", json={"title": "Yeni Konser", "category_id": category_id, "start_date": START}, headers=headers
    )
    assert created.status_code == 201
    eid = created.json()["id"]

    updated = client.patch(f"/api/events/{eid}", json={"title": "Güncel Konser"}, headers=headers)
    assert updated.status_code == 200
    assert updated.json()["title"] == "Güncel Konser"

    assert client.delete(f"/api/events/{eid}", headers=headers).status_code == 204
    assert client.get(f"/api/events/{eid}").status_code == 404


def test_revoked_admin_loses_access_immediately(client, category_id):
    headers = register(client, "admin@example.com")
    set_admin("admin@example.com")
    set_admin("admin@example.com", False)
    res = client.post("/api/events", json={"title": "X", "category_id": category_id, "start_date": START}, headers=headers)
    assert res.status_code == 403


def test_reading_events_stays_public(client, event_id):
    assert client.get("/api/events").status_code == 200
    assert client.get(f"/api/events/{event_id}").status_code == 200


def test_make_admin_script(client, capsys):
    register(client, "Seray@Example.com")
    assert make_admin.main(["seray@example.com"]) == 0
    db = SessionLocal()
    assert db.query(User).filter_by(email="seray@example.com").one().is_admin is True
    db.close()
    assert make_admin.main(["seray@example.com", "--remove"]) == 0
    assert make_admin.main(["yok@example.com"]) == 1


def test_upgrade_schema_adds_column_to_old_db(tmp_path):
    """Eski dev.db'de is_admin sütunu yok: veri silinmeden eklenmeli, ikinci çalıştırmada bir şey yapmamalı."""
    engine = create_engine(f"sqlite:///{tmp_path / 'eski.db'}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, email VARCHAR(255))"))
        conn.execute(text("INSERT INTO users (email) VALUES ('eski@example.com')"))

    assert upgrade_schema(engine) == ["users.is_admin"]
    assert upgrade_schema(engine) == []

    cols = {c["name"] for c in inspect(engine).get_columns("users")}
    assert "is_admin" in cols
    with engine.connect() as conn:
        assert conn.execute(text("SELECT email, is_admin FROM users")).one() == ("eski@example.com", 0)

def test_admin_manual_event_visible_without_source_url(
    client, category_id
):
    headers = register(client, "admin@example.com")
    set_admin("admin@example.com")

    db = SessionLocal()

    try:
        venue = Venue(
            name="Test Ankara Mekani",
            city="Ankara",
        )

        db.add(venue)
        db.commit()
        venue_id = venue.id

    finally:
        db.close()

    created = client.post(
        "/api/events",
        json={
            "title": "Manual Event Test",
            "category_id": category_id,
            "venue_id": venue_id,
            "start_date": START,
        },
        headers=headers,
    )

    assert created.status_code == 201

    event = created.json()

    assert event["source"] == "manual"
    assert event["source_url"] is None

    response = client.get(
        "/api/events",
        params={"search": "Manual Event Test"},
    )

    assert response.status_code == 200

    ids = {
        item["id"] for item in response.json()["data"]
    }

    assert event["id"] in ids