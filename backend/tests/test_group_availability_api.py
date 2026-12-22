import pytest


URL = "/api/group-availability"


def slot(start=18, end=22):
    return {
        "start": f"2027-01-25T{start:02d}:00:00+03:00",
        "end": f"2027-01-25T{end:02d}:00:00+03:00",
    }


def participant(name, intervals):
    return {
        "name": name,
        "intervals": intervals,
    }


def payload():
    return {
        "participants": [
            participant("Elifnaz", [slot(18, 22)]),
            participant("Friend", [slot(19, 21)]),
        ]
    }


@pytest.fixture
def headers(client):
    response = client.post(
        "/api/auth/register",
        json={
            "email": "group@example.com",
            "password": "test123456",
            "name": "Group User",
        },
    )

    assert response.status_code == 201

    token = response.json()["data"]["access_token"]

    return {"Authorization": f"Bearer {token}"}


def test_two_participants(client, headers):
    response = client.post(
        URL, json=payload(), headers=headers
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["participant_count"] == 2
    assert data["has_common_availability"] is True
    assert data["total_common_minutes"] == 120
    assert data["timezone"] == "Europe/Istanbul"

    assert data["common_intervals"] == [{
        "start": "2027-01-25T19:00:00+03:00",
        "end": "2027-01-25T21:00:00+03:00",
        "duration_minutes": 120,
    }]


def test_three_participants(client, headers):
    body = payload()

    body["participants"].append(
        participant("Friend 2", [slot(20, 23)])
    )

    response = client.post(
        URL, json=body, headers=headers
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["participant_count"] == 3
    assert data["total_common_minutes"] == 60


def test_multiple_intervals(client, headers):
    body = {
        "participants": [
            participant("A", [
                slot(10, 14), slot(17, 22)
            ]),
            participant("B", [
                slot(12, 15), slot(19, 21)
            ]),
        ]
    }

    response = client.post(
        URL, json=body, headers=headers
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert len(data["common_intervals"]) == 2
    assert data["total_common_minutes"] == 240


def test_no_common_availability(client, headers):
    body = {
        "participants": [
            participant("A", [slot(10, 12)]),
            participant("B", [slot(14, 16)]),
        ]
    }

    response = client.post(
        URL, json=body, headers=headers
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["has_common_availability"] is False
    assert data["common_intervals"] == []
    assert data["total_common_minutes"] == 0


def test_empty_availability(client, headers):
    body = payload()
    body["participants"][1]["intervals"] = []

    response = client.post(
        URL, json=body, headers=headers
    )

    assert response.status_code == 200
    assert response.json()["data"]["common_intervals"] == []


def test_timezone_normalization(client, headers):
    body = payload()

    body["participants"][1]["intervals"] = [{
        "start": "2027-01-25T16:00:00Z",
        "end": "2027-01-25T18:00:00Z",
    }]

    response = client.post(
        URL, json=body, headers=headers
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["total_common_minutes"] == 120
    assert data["common_intervals"][0]["start"] == (
        "2027-01-25T19:00:00+03:00"
    )


def test_cross_midnight(client, headers):
    body = {
        "participants": [
            participant("A", [{
                "start": "2027-01-25T22:00:00+03:00",
                "end": "2027-01-26T02:00:00+03:00",
            }]),
            participant("B", [{
                "start": "2027-01-25T23:00:00+03:00",
                "end": "2027-01-26T01:00:00+03:00",
            }]),
        ]
    }

    response = client.post(
        URL, json=body, headers=headers
    )

    assert response.status_code == 200
    assert response.json()["data"]["total_common_minutes"] == 120


def test_requires_authentication(client):
    response = client.post(URL, json=payload())

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_invalid_token(client):
    response = client.post(
        URL,
        json=payload(),
        headers={"Authorization": "Bearer invalid"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_TOKEN"


@pytest.mark.parametrize("start,end", [
    (22, 18),
    (18, 18),
])
def test_invalid_time_range(client, headers, start, end):
    body = payload()

    body["participants"][0]["intervals"] = [
        slot(start, end)
    ]

    response = client.post(
        URL, json=body, headers=headers
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == (
        "INVALID_AVAILABILITY"
    )


@pytest.mark.parametrize("case", [
    "no_participants",
    "one_participant",
    "too_many_participants",
    "too_many_intervals",
    "empty_name",
    "blank_name",
    "long_name",
    "invalid_datetime",
    "unexpected_field",
])
def test_request_validation(client, headers, case):
    body = payload()

    if case == "no_participants":
        body["participants"] = []

    elif case == "one_participant":
        body["participants"] = body["participants"][:1]

    elif case == "too_many_participants":
        body["participants"] = [
            participant(f"Person {i}", [slot()])
            for i in range(51)
        ]

    elif case == "too_many_intervals":
        body["participants"][0]["intervals"] = [
            slot() for _ in range(31)
        ]

    elif case == "empty_name":
        body["participants"][0]["name"] = ""

    elif case == "blank_name":
        body["participants"][0]["name"] = "   "

    elif case == "long_name":
        body["participants"][0]["name"] = "A" * 101

    elif case == "invalid_datetime":
        body["participants"][0]["intervals"][0]["start"] = (
            "invalid-date"
        )

    elif case == "unexpected_field":
        body["unexpected"] = True

    response = client.post(
        URL, json=body, headers=headers
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == (
        "VALIDATION_ERROR"
    )
