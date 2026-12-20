
from datetime import datetime
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup


BASE_URL = "https://www.cankaya.bel.tr"
HEADERS = {
    "User-Agent": "EventDiscoveryAcademicProject/1.0"
}


def get_event_urls(limit=50):
    url = f"{BASE_URL}/kultur-sanat"

    response = requests.get(
        url,
        headers=HEADERS,
        timeout=20,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    event_urls = []
    seen_urls = set()

    for link in soup.find_all("a", href=True):
        event_url = urljoin(url, link["href"])
        parsed = urlparse(event_url)

        if (
            parsed.scheme != "https"
            or parsed.hostname != "www.cankaya.bel.tr"
            or not parsed.path.startswith("/kultur-sanat/")
        ):
            continue

        # URL parametrelerini ve fragmentleri kaldir.
        event_url = (
            f"{parsed.scheme}://{parsed.hostname}"
            f"{parsed.path.rstrip('/')}"
        )

        if event_url in seen_urls:
            continue

        seen_urls.add(event_url)
        event_urls.append(event_url)

        if len(event_urls) >= limit:
            break

    return event_urls

def get_event_details(url):
    parsed_url = urlparse(url)

    if (
        parsed_url.scheme != "https"
        or parsed_url.hostname != "www.cankaya.bel.tr"
        or not parsed_url.path.startswith("/kultur-sanat/")
    ):
        raise ValueError("Gecersiz Cankaya etkinlik URL'si.")

    response = requests.get(
        url,
        headers=HEADERS,
        timeout=20,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    heading = soup.find("h1")
    if heading is None:
        raise ValueError("Etkinlik basligi bulunamadi.")

    title = heading.get_text(" ", strip=True)

    image_url = None

    for img in soup.find_all("img"):
        alt = img.get("alt", "").strip()
        src = img.get("src", "").strip()

        if alt.casefold() == title.casefold():
            if src.startswith("https://www.cankaya.bel.tr/uploads/"):
                image_url = src
                break


    details = {}

    container = heading.parent

    if container:
        for item in container.find_all(
            "div", class_=lambda c: c and "items-center" in c
        ):
            icon = item.find("span", class_="material-icons")

            if icon is None:
                continue

            key = icon.get_text(strip=True)
            value = item.get_text(" ", strip=True)
            value = value.replace(key, "", 1).strip()

            details[key] = value

    description_container = soup.find("div", class_="event-body")

    description = None

    if description_container:
        paragraphs = [
            p.get_text(" ", strip=True)
            for p in description_container.find_all("p")
            if p.get_text(" ", strip=True)
        ]

        if paragraphs:
            description = "\n\n".join(paragraphs)


    date_text = details.get("calendar_today")
    time_text = details.get("schedule")

    if not date_text:
        raise ValueError("Etkinlik tarihi eksik.")

    if time_text:
        start_date = datetime.strptime(
            f"{date_text} {time_text}",
            "%d/%m/%Y %H:%M",
        )
    else:
        start_date = datetime.strptime(
            date_text,
            "%d/%m/%Y",
        )



    end_date_text = None
    end_time_text = None

    for row in soup.find_all("div", class_="info-row"):
        label = row.find(
            "div",
            class_=lambda c: c and "uppercase" in c
        )

        if label is None:
            continue

        label_text = label.get_text(" ", strip=True)
        value_div = label.find_next_sibling("div")

        if value_div is None:
            continue

        value_text = value_div.get_text(" ", strip=True)

        if label_text == "Bitiş Tarihi":
            end_date_text = value_text

        elif label_text == "Bitiş Saati":
            end_time_text = value_text

    category = details.get("brush")

    for row in soup.find_all("div", class_="info-row"):
        label = row.find(
            "div",
            class_=lambda c: c and "uppercase" in c
        )

        if label is None:
            continue

        if label.get_text(" ", strip=True) != "Kategoriler":
            continue

        category_tag = row.find(
            "span", class_="tag-category"
        )

        if category_tag:
            icon = category_tag.find(
                "span", class_="material-icons"
            )

            if icon:
                icon.decompose()

            category = category_tag.get_text(
                " ", strip=True
            )
            break

    end_date = None

    if end_date_text:
        if end_time_text:
            end_date = datetime.strptime(
                f"{end_date_text} {end_time_text}",
                "%d/%m/%Y %H:%M"
            )
        else:
            end_date = datetime.strptime(
                end_date_text,
                "%d/%m/%Y"
            )


    return {
        "title": title,
        "description": description,
        "image_url": image_url,
        "category": category or "Diğer",
        "location": "Ankara",
        "venue_name": details.get("location_on"),
        "start_date": start_date,
        "end_date": end_date,
        "source": "Çankaya Belediyesi",
        "source_url": url,
    }

def prepare_event_for_database(event_data):
    from app.scrapers.biletix_scraper import (
        prepare_venue_for_database,
        get_or_create_venue,
    )

    prepared_event = event_data.copy()

    venue_data = prepare_venue_for_database(prepared_event)

    if venue_data:
        prepared_event["venue_id"] = get_or_create_venue(
            venue_data
        )
    else:
        prepared_event["venue_id"] = None

    return prepared_event



def is_upcoming_event(event_data):
    from datetime import date

    start_date = event_data.get("start_date")
    end_date = event_data.get("end_date")

    if start_date is None:
        return False

    today = date.today()

    if end_date is not None:
        # Bitis tarihi baslangictan once olamaz.
        if end_date.date() < start_date.date():
            return False

        # Devam eden veya gelecekteki etkinlik.
        return end_date.date() >= today

    # Bitis tarihi yoksa baslangica bak.
    return start_date.date() >= today

def collect_cankaya_events(limit=10):
    import time

    event_urls = get_event_urls(limit=limit)

    valid_events = []
    skipped_events = []
    failed_events = []

    for index, url in enumerate(event_urls, start=1):
        try:
            event = get_event_details(url)

            if not is_upcoming_event(event):
                skipped_events.append(url)
                print(f"[{index}] ATLANDI: {event['title']}")
                continue

            valid_events.append(event)
            print(f"[{index}] UYGUN: {event['title']}")

        except Exception as error:
            failed_events.append(url)
            print(
                f"[{index}] HATA: "
                f"{type(error).__name__}: {error}"
            )

        finally:
            if index < len(event_urls):
                time.sleep(1)

    return {
        "valid_events": valid_events,
        "skipped_events": skipped_events,
        "failed_events": failed_events,
    }


def main():
    from app.database import SessionLocal
    from app.models.event import Event
    from app.scrapers.biletix_scraper import save_event_to_database
    from app.services.tag_service import (
        enrich_event_tags,
        extract_event_tags,
    )
    from app.services.cankaya_event_service import find_cross_source_event
    print("\n=== CANKAYA SCRAPER STARTED ===")

    results = collect_cankaya_events(limit=10)

    saved = 0
    existing = 0
    failed = 0


    for event in results["valid_events"]:
        try:
            db = SessionLocal()

            try:
                already_saved = db.query(Event).filter(
                    Event.source_url == event["source_url"]
                ).first()

                if already_saved is None:
                    already_saved = find_cross_source_event(
                        db=db,
                        title=event.get("title"),
                        start_date=event.get("start_date"),
                        venue_name=event.get("venue_name"),
                        city=event.get("location") or "Ankara",
                        source_url=event.get("source_url"),
                    )

                if already_saved is not None:
                    changed = False

                    for field in ("description", "image_url"):
                        current_value = getattr(already_saved, field)
                        incoming_value = event.get(field)

                        if (
                            not (current_value or "").strip()
                            and incoming_value
                        ):
                            setattr(already_saved, field, incoming_value)
                            changed = True

                    if enrich_event_tags(db, already_saved):
                        changed = True

                    if changed:
                        db.commit()

            except Exception:
                db.rollback()
                raise

            finally:
                db.close()

            if already_saved is not None:
                existing += 1
                print("ALREADY EXISTS:", event["title"])
                continue

            prepared = prepare_event_for_database(event)

            prepared["tags"] = extract_event_tags(
                prepared.get("title"),
                prepared.get("description"),
            )

            event_id = save_event_to_database(prepared)

            if event_id is not None:
                saved += 1
                print("SAVED:", event["title"])
            else:
                failed += 1
                print("SAVE FAILED:", event["title"])

        except Exception as error:
            failed += 1
            print(
                "ERROR:",
                event.get("title", "Unknown"),
                type(error).__name__,
                str(error)
            )

    scraper_errors = len(results["failed_events"])

    print("\n=== CANKAYA SCRAPER SUMMARY ===")
    print("NEW EVENTS:", saved)
    print("EXISTING EVENTS:", existing)
    print("SAVE ERRORS:", failed)
    print("SCRAPER ERRORS:", scraper_errors)
    print("SKIPPED:", len(results["skipped_events"]))

    if failed > 0 or scraper_errors > 0:
        raise RuntimeError(
            "Cankaya scraper finished with errors"
        )


if __name__ == "__main__":
    main()
