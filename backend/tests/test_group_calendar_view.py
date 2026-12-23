"""Grup takvimi uçları: GET /groups/{id}/calendar ve GET /users/me/group-calendar."""

from datetime import datetime

import pytest

from app.database import SessionLocal
from app.models import Category, Event


def register(client, name):
    res = client.post(
        "/api/auth/register",
        json={"name": name, "email": f"{name.lower()}@example.com", "password": "TestPassword123!"},
    )
    assert res.status_code == 201, res.text
    data = res.json()["data"]
    return {
        "id": data["user"]["id"],
        "email": data["user"]["email"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }


def join(client, group_id, owner, friend):
    invite = client.post(
        f"/api/groups/{group_id}/invitations", headers=owner["headers"], json={"email": friend["email"]}
    ).json()["data"]
    res = client.post(
        f"/api/groups/invitations/{invite['id']}/accept",
        headers=friend["headers"],
        json={"created_at": invite["created_at"]},
    )
    assert res.status_code == 200, res.text


def save(client, group_id, account, *hours):
    res = client.put(
        f"/api/groups/{group_id}/availability/me",
        headers=account["headers"],
        json={
            "intervals": [
                {"start": f"2035-06-15T{start}:00:00+03:00", "end": f"2035-06-15T{end}:00:00+03:00"}
                for start, end in hours
            ]
        },
    )
    assert res.status_code == 200, res.text


def calendar(client, group_id, account):
    res = client.get(f"/api/groups/{group_id}/calendar", headers=account["headers"])
    assert res.status_code == 200, res.text
    return res.json()["data"]


@pytest.fixture
def people(client):
    return [register(client, name) for name in ("Seray", "Elifnaz", "Irem")]


@pytest.fixture
def group(client, people):
    res = client.post("/api/groups", headers=people[0]["headers"], json={"name": "Ekip"})
    group_id = res.json()["data"]["id"]
    join(client, group_id, people[0], people[1])
    join(client, group_id, people[0], people[2])
    return group_id


def test_one_member_can_save_before_the_others(client, people, group):
    save(client, group, people[0], ("18", "22"))

    # Diğer üye, kendisi bir şey girmeden de bunu görür
    data = calendar(client, group, people[1])
    by_name = {member["name"]: member for member in data["members"]}

    assert by_name["Seray"]["intervals"][0]["start"] == "2035-06-15T18:00:00+03:00"
    assert by_name["Seray"]["is_me"] is False
    assert by_name["Elifnaz"]["intervals"] == []
    assert by_name["Elifnaz"]["is_me"] is True
    assert data["overlaps"] == []


def test_overlaps_do_not_wait_for_everyone(client, people, group):
    save(client, group, people[0], ("18", "22"))
    save(client, group, people[1], ("20", "23"))

    overlaps = calendar(client, group, people[0])["overlaps"]

    assert len(overlaps) == 1
    assert overlaps[0]["start"] == "2035-06-15T20:00:00+03:00"
    assert overlaps[0]["end"] == "2035-06-15T22:00:00+03:00"
    assert overlaps[0]["user_ids"] == [people[0]["id"], people[1]["id"]]
    assert overlaps[0]["is_everyone"] is False


def test_overlaps_split_when_people_change(client, people, group):
    save(client, group, people[0], ("17", "22"))
    save(client, group, people[1], ("18", "22"))
    save(client, group, people[2], ("19", "21"))

    overlaps = calendar(client, group, people[0])["overlaps"]

    assert [(o["start"][11:13], o["end"][11:13], o["is_everyone"]) for o in overlaps] == [
        ("18", "19", False),
        ("19", "21", True),
        ("21", "22", False),
    ]


def test_touching_intervals_do_not_overlap(client, people, group):
    save(client, group, people[0], ("18", "20"))
    save(client, group, people[1], ("20", "22"))

    assert calendar(client, group, people[0])["overlaps"] == []


def test_calendar_is_only_for_members(client, group):
    outsider = register(client, "Yabanci")

    res = client.get(f"/api/groups/{group}/calendar", headers=outsider["headers"])

    assert res.status_code == 404
    assert res.json()["error"]["code"] == "GROUP_NOT_FOUND"
    assert client.get(f"/api/groups/{group}/calendar").status_code == 401


def test_selected_event_reaches_group_and_personal_calendar(client, people, group):
    with SessionLocal() as db:
        event = Event(
            title="Ortak konser",
            category=Category(name="konser"),
            start_date=datetime(2035, 6, 15, 20, 0),
            source="manual",
        )
        db.add(event)
        db.commit()
        event_id = event.id

    res = client.post(f"/api/groups/{group}/events", headers=people[0]["headers"], json={"event_id": event_id})
    assert res.status_code == 201, res.text

    assert [e["event_id"] for e in calendar(client, group, people[1])["events"]] == [event_id]

    mine = client.get("/api/users/me/group-calendar", headers=people[1]["headers"]).json()["data"]
    assert mine["events"] == [{"group_id": group, "group_name": "Ekip", "event_id": event_id}]


def test_personal_calendar_has_only_my_availability(client, people, group):
    save(client, group, people[0], ("18", "22"))
    save(client, group, people[1], ("10", "12"))

    mine = client.get("/api/users/me/group-calendar", headers=people[0]["headers"]).json()["data"]

    assert [(a["group_name"], a["start"]) for a in mine["availability"]] == [("Ekip", "2035-06-15T18:00:00+03:00")]
    assert client.get("/api/users/me/group-calendar").status_code == 401
