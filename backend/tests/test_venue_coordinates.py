import pytest

from app.services.venue_coordinates import (
    validate_coordinates,
    normalize_coordinates,
)


@pytest.mark.parametrize(
    "latitude, longitude, expected",
    [
        (39.93, 32.85, (39.93, 32.85)),
        ("39.93", "32.85", (39.93, 32.85)),
        (" 39.93 ", " 32.85 ", (39.93, 32.85)),
        (-90, -180, (-90.0, -180.0)),
        (90, 180, (90.0, 180.0)),
        (0, 32, (0.0, 32.0)),
        (39, 0, (39.0, 0.0)),
    ],
)
def test_valid_coordinates(latitude, longitude, expected):
    assert validate_coordinates(latitude, longitude) == expected


@pytest.mark.parametrize(
    "latitude, longitude",
    [
        (None, None),
        (None, 32.85),
        (39.93, None),
        ("", 32.85),
        (39.93, ""),
        ("invalid", 32.85),
        (39.93, "invalid"),
        (float("nan"), 32.85),
        (39.93, float("nan")),
        (float("inf"), 32.85),
        (39.93, float("-inf")),
        ("NaN", "32.85"),
        (91, 32.85),
        (-91, 32.85),
        (39.93, 181),
        (39.93, -181),
        (0, 0),
        (True, 32.85),
        (39.93, False),
        ("32.70365183693819", "6830"),
        ([], 32.85),
        (39.93, {}),
    ],
)
def test_invalid_coordinates(latitude, longitude):
    assert validate_coordinates(latitude, longitude) is None


def test_normalize_valid_coordinates():
    assert normalize_coordinates(
        "39.93", 32.85
    ) == ("39.93", "32.85")


def test_normalize_invalid_coordinates():
    assert normalize_coordinates(
        39.93, 6830
    ) == (None, None)


def test_normalize_partial_coordinates():
    assert normalize_coordinates(
        39.93, None
    ) == (None, None)
