"""Shared validation for venue coordinate pairs."""

import math


def validate_coordinates(latitude, longitude):
    """Return a valid numeric coordinate pair or None."""

    if latitude is None or longitude is None:
        return None

    if isinstance(latitude, bool) or isinstance(longitude, bool):
        return None

    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError, OverflowError):
        return None

    if not math.isfinite(lat) or not math.isfinite(lon):
        return None

    if not -90 <= lat <= 90:
        return None

    if not -180 <= lon <= 180:
        return None

    if (lat, lon) == (0, 0):
        return None

    return lat, lon


def normalize_coordinates(latitude, longitude):
    """Return validated coordinates for string-based storage."""

    coordinates = validate_coordinates(latitude, longitude)

    if coordinates is None:
        return None, None

    return str(coordinates[0]), str(coordinates[1])


def repair_venue_coordinates(venue, offer):
    """Repair an existing venue without replacing valid coordinates."""
    if venue is None or not offer:
        return False

    if validate_coordinates(
        venue.latitude, venue.longitude
    ) is not None:
        return False

    latitude, longitude = normalize_coordinates(
        offer.get("latitude"),
        offer.get("longitude"),
    )

    if latitude is None or longitude is None:
        return False

    venue.latitude = latitude
    venue.longitude = longitude

    if not venue.address:
        venue.address = offer.get("address")

    return True
