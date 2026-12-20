
from urllib.parse import urlparse

from app.database import normalize_turkish
from app.models import Event


API_HOST = "bilet.cankaya.bel.tr"
HTML_HOST = "www.cankaya.bel.tr"


def normalize_event_text(value: str | None) -> str:
    return normalize_turkish(" ".join((value or "").split()))


def get_cankaya_source(url: str | None) -> str | None:
    parsed = urlparse(url or "")

    if parsed.scheme != "https":
        return None

    if (
        parsed.hostname == API_HOST
        and parsed.path.startswith("/events/")
    ):
        return "api"

    if (
        parsed.hostname == HTML_HOST
        and parsed.path.startswith("/kultur-sanat/")
    ):
        return "html"

    return None


def find_cross_source_event(
    db,
    title,
    start_date,
    venue_name,
    city,
    source_url,
):
    incoming_source = get_cankaya_source(source_url)

    if incoming_source is None or start_date is None:
        return None

    normalized_title = normalize_event_text(title)
    normalized_venue = normalize_event_text(venue_name)
    normalized_city = normalize_event_text(city)

    if not all((
        normalized_title,
        normalized_venue,
        normalized_city,
    )):
        return None

    candidates = (
        db.query(Event)
        .filter(Event.start_date == start_date)
        .all()
    )

    matches = []

    for event in candidates:
        existing_source = get_cankaya_source(event.source_url)

        if existing_source is None:
            continue

        if existing_source == incoming_source:
            continue

        if event.venue is None:
            continue

        if (
            normalize_event_text(event.title) == normalized_title
            and normalize_event_text(event.venue.name) == normalized_venue
            and normalize_event_text(event.venue.city) == normalized_city
        ):
            matches.append(event)

    if len(matches) > 1:
        raise ValueError(
            "Birden fazla Cankaya etkinligi eslesti."
        )

    return matches[0] if matches else None
