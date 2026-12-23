"""Üye çıkarma ve gruptan ayrılma: DELETE /groups/{id}/members/{user_id}."""

import pytest

from app.database import SessionLocal
from app.models import GroupMemberAvailability
from tests.test_group_calendar_view import calendar, join, register, save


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


def remove(client, group_id, actor, target):
    return client.delete(f"/api/groups/{group_id}/members/{target['id']}", headers=actor["headers"])


def names(client, group_id, account):
    return [member["name"] for member in calendar(client, group_id, account)["members"]]


def test_owner_removes_member_with_their_availability(client, people, group):
    owner, friend, _ = people
    save(client, group, owner, ("18", "22"))
    save(client, group, friend, ("18", "22"))

    assert remove(client, group, owner, friend).status_code == 204

    assert names(client, group, owner) == ["Seray", "Irem"]
    assert calendar(client, group, owner)["overlaps"] == []
    assert client.get(f"/api/groups/{group}", headers=friend["headers"]).status_code == 404
    with SessionLocal() as db:
        assert db.query(GroupMemberAvailability).count() == 1


def test_member_can_leave(client, people, group):
    assert remove(client, group, people[1], people[1]).status_code == 204
    assert names(client, group, people[0]) == ["Seray", "Irem"]


def test_member_cannot_remove_others(client, people, group):
    res = remove(client, group, people[1], people[2])

    assert res.status_code == 403
    assert res.json()["error"]["code"] == "GROUP_OWNER_REQUIRED"
    assert len(names(client, group, people[0])) == 3


def test_owner_cannot_leave(client, people, group):
    res = remove(client, group, people[0], people[0])

    assert res.status_code == 409
    assert res.json()["error"]["code"] == "GROUP_OWNER_CANNOT_LEAVE"


def test_removed_member_can_be_added_again(client, people, group):
    owner, friend, _ = people
    remove(client, group, owner, friend)

    invitations = client.get(f"/api/groups/{group}/invitations", headers=owner["headers"]).json()["data"]
    assert [invite["invitee_name"] for invite in invitations] == ["Irem"]

    join(client, group, owner, friend)
    assert "Elifnaz" in names(client, group, owner)


def test_unknown_member_outsider_and_guest(client, people, group):
    outsider = register(client, "Yabanci")

    assert remove(client, group, people[0], outsider).json()["error"]["code"] == "GROUP_MEMBER_NOT_FOUND"
    assert remove(client, group, outsider, people[1]).json()["error"]["code"] == "GROUP_NOT_FOUND"
    assert client.delete(f"/api/groups/{group}/members/{people[1]['id']}").status_code == 401
