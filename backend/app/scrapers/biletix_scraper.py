import re
import json
import time
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timezone
from app.database import SessionLocal, normalize_turkish
from app.services.tag_service import (
    assign_event_tags,
    extract_event_tags,
    extract_category_supported_tags,
)
from app.models import Venue, Event, Category
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

EVENT_URL = (
    "https://www.biletix.com/etkinlik/45G63/"
    "TURKIYE/tr/art-paris-the-show-21-12-2026-istanbul"
)

def get_event_urls(limit=3, city=None):
    """Sitemap'teki etkinlik URL'lerini döner.

    Biletix URL'leri her zaman şehir adıyla biter (ör. ".../20-12-2026-ankara").
    `city` verilirse, her sayfayı tek tek açıp şehrini kontrol etmek yerine
    (sitemap'te 5800+ URL var) bu bilgi URL'den okunarak önceden filtrelenir
    — böylece sadece ilgili şehrin sayfalarına istek atılır. `limit`,
    filtrelemeden SONRA uygulanır; tüm eşleşenleri almak için `limit=None` ver.
    """
    sitemap_url = (
        "https://www.biletix.com/wbtxapi/api/v1/siteMap/event"
    )

    response = requests.get(
        sitemap_url,
        timeout=20,
        headers={
            "User-Agent": "EventDiscoveryAcademicProject/1.0"
        }
    )

    response.raise_for_status()

    soup = BeautifulSoup(response.content, "xml")

    urls = [loc.get_text(strip=True) for loc in soup.find_all("loc")]

    if city:
        city = city.strip().casefold()
        urls = [u for u in urls if u.rstrip("/").split("-")[-1].casefold() == city]

    urls = _dedupe_by_event_id(urls)

    return urls[:limit] if limit else urls


def _event_id_from_url(url: str) -> str | None:
    """URL'deki Biletix etkinlik ID'sini döner (ör. ".../etkinlik/52753/..." -> "52753")."""
    match = re.search(r"/etkinlik/([^/]+)/", url)
    return match.group(1) if match else None


def _dedupe_by_event_id(urls):
    """Aynı etkinlik sitemap'te hem /tr/ hem /en/ sürümüyle ayrı satır olarak
    geçebiliyor (ID aynı, dil farklı) — bu ikisini aynı etkinlik olarak
    kaydetmemek için ID'ye göre tekilleştirip /tr/ sürümünü tercih ediyoruz.
    """
    best = {}
    for url in urls:
        key = _event_id_from_url(url) or url
        if key not in best or ("/tr/" in url and "/tr/" not in best[key]):
            best[key] = url
    return list(best.values())


def normalize_category(schema_type):
    category_map = {
        "TheaterEvent": "Tiyatro",
        "MusicEvent": "Konser",
        "SportsEvent": "Spor",
        "VisualArtsEvent": "Sergi",
        "ExhibitionEvent": "Sergi",
        "Festival": "Festival",
        "EducationEvent": "Eğitim",
        "ComedyEvent": "Komedi",
        "DanceEvent": "Dans",
        "Event": "Diğer"
    }

    return category_map.get(schema_type, "Diğer")



def classify_event_category(
    title, description, current_category, source_url=None
):
    def normalize(value):
        return normalize_turkish(
            " ".join((value or "").split())
        )

    def contains(text, keywords):
        return any(
            re.search(
                r"(?<!\w)"
                + re.escape(normalize(keyword))
                + r"(?!\w)",
                text,
            )
            for keyword in keywords
        )

    category = normalize(current_category)

    if category not in ("", "diğer", "diger", "di?er"):
        return current_category

    title_text = normalize(title)
    description_text = normalize(description)
    text = f"{title_text} {description_text}"

    title_rules = [
        ("Atölye", [
            "atölye", "atölyesi", "workshop",
            "hisleri harika"
        ]),
        ("Bale", [
            "bale", "balesi", "bale gösterisi"
        ]),
        ("Opera", [
            "opera", "operası"
        ]),
        ("Müzikal", [
            "müzikal", "müzikali"
        ]),
        ("Çocuk Etkinliği", [
            "kids zone", "bilim show"
        ]),
        ("Aile / Eğlence", [
            "wonderluma"
        ]),
        ("Tiyatro", [
            "tiyatro", "tiyatrosu", "kukla oyunu"
        ]),
        ("Panel", [
            "panel", "söyleşi"
        ]),
    ]

    for target, keywords in title_rules:
        if contains(title_text, keywords):
            return target

    description_rules = [
        ("Atölye", [
            "atölye", "atölyede", "atölyeye",
            "atölyesi", "atölyesinde", "atölyenin",
            "atölyeleri", "workshop", "yağlıboya",
            "tablonuzu yaratın"
        ]),
        ("Bale", [
            "bale gösterisi", "bale eseri"
        ]),
        ("Müzikal", [
            "müzikal tiyatrosu", "çocuk müzikali"
        ]),
        ("Tiyatro", [
            "çocuk tiyatrosu", "çocuk oyunu",
            "tiyatro oyunu", "tiyatro macerasıyla",
            "oyuncular", "sahneye uyarlanan",
            "sahne uyarlamasıyla", "kukla oyunu",
            "tiyatral çocuk gösterisi"
        ]),
        ("Panel", [
            "söyleşi", "söyleşide", "panel"
        ]),
        ("Aile / Eğlence", [
            "akvaryum", "sualtı hayvanat bahçesi"
        ]),
        ("Müze / Sergi", [
            "müze", "sergi", "galeri"
        ]),
        ("Gezi / Deneyim", [
            "skyview", "skywalk", "seyir terası"
        ]),
    ]

    for target, keywords in description_rules:
        if contains(text, keywords):
            return target

    # Family URL is a fallback signal, not a specific genre.
    if source_url and description_text:
        from urllib.parse import urlsplit

        try:
            parsed = urlsplit(source_url)

            if (
                parsed.scheme == "https"
                and parsed.hostname in {
                    "www.biletix.com", "biletix.com"
                }
                and re.fullmatch(
                    r"/etkinlik/[^/]+/TURKIYE/(?:tr|en)/family-[^/]+/?",
                    parsed.path,
                    flags=re.IGNORECASE,
                )
            ):
                return "Çocuk Etkinliği"

        except ValueError:
            pass

    return "Diğer"





def get_event_details(url):
    response = requests.get(
        url,
        timeout=20,
        headers={
            "User-Agent": "EventDiscoveryAcademicProject/1.0"
        }
    )

    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    script = soup.find(
        "script",
        id="btx-event-schema"
    )

    if script is None or not script.string:
        print("Etkinlik JSON-LD verisi bulunamadi.")
        return None

    data = json.loads(script.string)

    location = data.get("location") or {}
    address = location.get("address") or {}
    geo = location.get("geo") or {}
    offers = data.get("offers") or {}

    event = {
        "title": data.get("name"),
        "image_url": _first_image(data.get("image")),
        "description": data.get("description"),
        "category": normalize_category(data.get("@type")),
        "location": address.get("addressLocality"),
        "venue_name": location.get("name"),
        "venue_lat": geo.get("latitude"),
        "venue_lng": geo.get("longitude"),
        "start_date": data.get("startDate"),
        "end_date": data.get("endDate"),
        "source_url": data.get("url"),
        # Bazı etkinliklerde (ör. tükenmiş/ücretsiz) fiyat gelmiyor, None kalır.
        "price": offers.get("price"),
        "price_currency": offers.get("priceCurrency"),
    }

    return event


def _first_image(value):
    """JSON-LD "image" alanı tek URL, URL listesi ya da ImageObject olabilir; ilk http(s) URL'sini döner."""
    if isinstance(value, list):
        for item in value:
            url = _first_image(item)
            if url:
                return url
        return None
    if isinstance(value, dict):
        value = value.get("url") or value.get("contentUrl")
    if isinstance(value, str) and value.strip().lower().startswith(("http://", "https://")):
        return value.strip()
    return None


def get_event_image(url):
    """Sadece etkinlik görselini döner (eski kayıtların görselini tamamlamak için)."""
    event = get_event_details(url)
    return event.get("image_url") if event else None


def get_event_duration(start_date, end_date):
    if not start_date or not end_date:
        return None

    start = datetime.fromisoformat(
        start_date.replace("Z", "+00:00")
    )

    end = datetime.fromisoformat(
        end_date.replace("Z", "+00:00")
    )

    duration = end - start

    return duration.total_seconds() / 86400



def prepare_event_for_database(event):
    start_date = event.get("start_date")
    end_date = event.get("end_date")

    if not start_date:
        raise ValueError("Etkinligin baslangic tarihi eksik.")

    if isinstance(start_date, str):
        start_date = datetime.fromisoformat(
            start_date.replace("Z", "+00:00")
        )

    if isinstance(end_date, str):
        end_date = datetime.fromisoformat(
            end_date.replace("Z", "+00:00")
        )

    return {
        "title": event["title"],
        "description": event.get("description"),
        "category": event.get("category") or "Diğer",
        "location": event.get("location"),
        "start_date": start_date,
        "end_date": end_date,
        "source_url": event.get("source_url"),
        "image_url": event.get("image_url"),
        # Biletix fiyatları TRY cinsinden veriyor; başka para birimi gelirse
        # şimdilik yine sayısal değer olarak kaydediliyor (bkz. docs/db-schema.md).
        "price": event.get("price"),
    }



def prepare_venue_for_database(event):
    venue_name = event.get("venue_name")
    city = event.get("location")

    if not venue_name or not city:
        return None

    venue_name = " ".join(venue_name.split())
    city = " ".join(city.split())

    if not venue_name or not city:
        return None

    return {
        "name": venue_name,
        "city": city,
        # Biletix konum bilgisi verince mekanı OSM'de aramaya gerek kalmıyor
        # (bkz. scripts/geocode_venues.py, bu sadece eksik kalanlar içindir).
        "latitude": event.get("venue_lat"),
        "longitude": event.get("venue_lng"),
    }


def find_existing_venue(venue_data):
    if venue_data is None:
        return None

    db = SessionLocal()

    try:
        venue = (
            db.query(Venue)
            .filter(
                func.lower(Venue.name) == venue_data["name"].lower(),
                func.lower(Venue.city) == venue_data["city"].lower()
            )
            .first()
        )

        return venue.id if venue else None

    finally:
        db.close()



def get_or_create_venue(venue_data):
    if venue_data is None:
        return None

    db = SessionLocal()

    try:
        venues = db.query(Venue).all()

        for venue in venues:
            same_name = (
                normalize_turkish(venue.name.strip())
                == normalize_turkish(venue_data["name"].strip())
            )

            same_city = (
                 normalize_turkish(venue.city.strip())
                 == normalize_turkish(venue_data["city"].strip())
            )

            if same_name and same_city:
                # Daha önce koordinatsız kaydedilmiş bir mekan için Biletix
                # şimdi konum veriyorsa, bunu geriye dönük tamamla.
                if venue.latitude is None and venue_data.get("latitude") is not None:
                    venue.latitude = str(venue_data["latitude"])
                    venue.longitude = str(venue_data["longitude"])
                    db.commit()
                    print("Mekan zaten kayitli, koordinat tamamlandi.")
                else:
                    print("Mekan zaten kayitli.")
                return venue.id

        new_venue = Venue(
            name=venue_data["name"],
            city=venue_data["city"],
            latitude=str(venue_data["latitude"]) if venue_data.get("latitude") is not None else None,
            longitude=str(venue_data["longitude"]) if venue_data.get("longitude") is not None else None,
        )

        db.add(new_venue)
        db.commit()
        db.refresh(new_venue)

        print("Yeni mekan veritabanina kaydedildi.")

        return new_venue.id

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def get_or_create_category(db, category_name):
    category_name = (category_name or "Diğer").strip()

    existing_category = (
        db.query(Category)
        .filter(Category.name == category_name)
        .first()
    )

    if existing_category:
        return existing_category.id

    new_category = Category(name=category_name)

    db.add(new_category)
    db.flush()

    return new_category.id

def _find_matching_event(db, event_data):
    from urllib.parse import urlsplit

    source_url = event_data.get("source_url")

    if not source_url:
        return None

    existing = (
        db.query(Event)
        .filter(Event.source_url == source_url)
        .first()
    )

    if existing is not None:
        return existing

    allowed_hosts = {"www.biletix.com", "biletix.com"}

    if urlsplit(source_url).hostname not in allowed_hosts:
        return None

    event_code = _event_id_from_url(source_url)
    start_date = event_data.get("start_date")
    venue_id = event_data.get("venue_id")

    if not event_code or start_date is None or venue_id is None:
        return None

    candidates = (
        db.query(Event)
        .filter(
            Event.source == "Biletix",
            Event.start_date == start_date,
            Event.venue_id == venue_id,
            Event.source_url.isnot(None),
        )
        .all()
    )

    matches = [
        candidate
        for candidate in candidates
        if urlsplit(candidate.source_url).hostname in allowed_hosts
        and _event_id_from_url(candidate.source_url) == event_code
    ]

    if len(matches) == 1:
        return matches[0]

    if len(matches) > 1:
        raise ValueError(
            f"Ambiguous Biletix event match: {event_code}"
        )

    return None

def find_existing_event(event_data):
    source_url = event_data.get("source_url")

    if not source_url:
        return None

    db = SessionLocal()

    try:
        existing_event = _find_matching_event(db, event_data)
        if existing_event:
            return existing_event.id

        return None

    finally:
        db.close()



def save_event_to_database(event_data):
    source_url = event_data.get("source_url")

    if not source_url:
        print("Kaynak URL eksik, etkinlik kaydedilmedi.")
        return None

    db = SessionLocal()

    try:
        existing_event = _find_matching_event(db, event_data)

        category_name = event_data.get("category") or "Diğer"
        price = event_data.get("price")

        if existing_event:
            changed = False

            # Biletix may change the date in an event URL.
            # Refresh the URL only after a safe event match.
            from urllib.parse import urlsplit

            allowed_hosts = {"www.biletix.com", "biletix.com"}
            old_url = existing_event.source_url or ""

            if (
                existing_event.source == "Biletix"
                and event_data.get("source", "Biletix") == "Biletix"
                and old_url != source_url
                and urlsplit(old_url).hostname in allowed_hosts
                and urlsplit(source_url).hostname in allowed_hosts
                and urlsplit(source_url).scheme == "https"
                and _event_id_from_url(old_url) is not None
                and _event_id_from_url(old_url) == _event_id_from_url(source_url)
                and existing_event.start_date == event_data.get("start_date")
                and existing_event.venue_id is not None
                and existing_event.venue_id == event_data.get("venue_id")
            ):
                existing_event.source_url = source_url
                changed = True
                print("Etkinlik kaynak URL guncellendi.")


            if category_name.strip().casefold() not in ("diğer", "di?er", "diger") and existing_event.category.name != category_name:
                existing_event.category_id = get_or_create_category(db, category_name)
                changed = True
                print("Etkinlik kategorisi guncellendi.")

            if existing_event.price is None and price is not None:
                existing_event.price = price
                changed = True
                print("Etkinlik fiyati tamamlandi.")

            image_url = event_data.get("image_url")

            if (
                isinstance(image_url, str)
                and image_url.lower().startswith(("https://", "http://"))
                and existing_event.image_url != image_url
            ):
                existing_event.image_url = image_url
                changed = True
                print("Etkinlik gorseli guncellendi.")

            effective_category = (
                db.get(Category, existing_event.category_id)
            )

            detected_tags = extract_category_supported_tags(
                existing_event.title,
                existing_event.description,
                effective_category.name
                if effective_category is not None
                else None,
            )

            if assign_event_tags(
                db,
                existing_event,
                sorted(
                    set(event_data.get("tags") or [])
                    | set(detected_tags)
                ),
            ):
                changed = True
                print("Etkinlik etiketleri guncellendi.")

            if changed:
                db.commit()
            else:
                print("Etkinlik zaten kayitli.")

            return existing_event.id

        category_id = get_or_create_category(
            db, category_name
        )

        new_event = Event(
            title=event_data["title"],
            description=event_data.get("description"),
            category_id=category_id,
            start_date=event_data["start_date"],
            end_date=event_data.get("end_date"),
            price=price,
            source=event_data.get("source") or "Biletix",
            source_url=source_url,
            image_url=event_data.get("image_url"),
            venue_id=event_data.get("venue_id")

        )

        db.add(new_event)

        detected_tags = extract_category_supported_tags(
            new_event.title,
            new_event.description,
            category_name,
        )

        assign_event_tags(
            db,
            new_event,
            sorted(
                set(event_data.get("tags") or [])
                | set(detected_tags)
            ),
        )

        db.commit()
        db.refresh(new_event)

        print("Yeni etkinlik veritabanina kaydedildi.")

        return new_event.id

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

def is_ankara_event(event):
    city = event.get("location")
    return isinstance(city, str) and city.strip().casefold() == "ankara"




def main(limit=None):
    print("Biletix etkinlikleri toplaniyor...")

    event_urls = get_event_urls(
        limit=limit,
        city="ankara",
    )

    if not event_urls and limit != 0:
        print("STATUS: FAILED")
        raise RuntimeError(
            "Biletix sitemap returned no Ankara event URLs."
        )

    stats = {
        "total": len(event_urls),
        "created": 0,
        "existing": 0,
        "skipped": 0,
        "failed": 0,
    }

    print(
        f"Ankara ile biten {stats['total']} URL bulundu, "
        "taraniyor..."
    )

    for index, url in enumerate(event_urls, start=1):

        print(f"\n--- Etkinlik {index}/{stats['total']} ---")

        try:
            event = get_event_details(url)

            if event is None:
                stats["failed"] += 1
                print("Etkinlik bilgileri bulunamadi:", url)
                continue

            if not is_ankara_event(event):
                stats["skipped"] += 1
                print("Ankara disi veya sehri bilinmeyen etkinlik atlandi.")
                continue

            start_date = event.get("start_date")

            if not start_date:
                stats["skipped"] += 1
                print("Tarih eksik, etkinlik atlandi.")
                continue

            event_date = datetime.fromisoformat(
                start_date.replace("Z", "+00:00")
            )

            if event_date.tzinfo is None:
                stats["skipped"] += 1
                print("Saat dilimi eksik, etkinlik atlandi.")
                continue

            end_date = event.get("end_date")

            if end_date:
                final_date = datetime.fromisoformat(
                    end_date.replace("Z", "+00:00")
                )
            else:
                final_date = event_date

            if final_date.tzinfo is None:
                stats["skipped"] += 1
                print("Bitis tarihi saat dilimi eksik, atlandi.")
                continue

            if final_date < datetime.now(timezone.utc):
                stats["skipped"] += 1
                print("Etkinlik tarihi gecmis, atlandi.")
                continue

            print("Ad:", event["title"])
            print("Kategori:", event["category"])
            print("Sehir:", event["location"])
            print("Mekan:", event["venue_name"])
            print("Baslangic tarihi:", event["start_date"])
            print("Bitis tarihi:", event.get("end_date"))

            duration = get_event_duration(
                event["start_date"],
                event.get("end_date"),
            )

            if duration is not None:
                print("Sure (gun):", round(duration, 1))

                if duration >= 2:
                    print("Etkinlik tipi: Uzun sureli")
                else:
                    print("Etkinlik tipi: Kisa sureli")

            print("Kaynak:", event["source_url"])
            print(
                "Fiyat:",
                event.get("price"),
                event.get("price_currency"),
            )

            database_event = prepare_event_for_database(event)

            database_event["category"] = classify_event_category(
                database_event["title"],
                database_event.get("description") or "",
                database_event["category"],
                source_url=database_event.get("source_url"),
            )

            print(
                "Otomatik belirlenen kategori:",
                database_event["category"],
            )

            event_tags = extract_event_tags(
                database_event["title"],
                database_event.get("description") or "",
            )

            print("Otomatik cikarilan etiketler:", event_tags)
            database_event["tags"] = event_tags

            database_venue = prepare_venue_for_database(event)

            venue_id = get_or_create_venue(database_venue)

            print("Mekan ID:", venue_id)

            database_event["venue_id"] = venue_id

            existing_event_id = find_existing_event(
                database_event
            )

            print("Mevcut etkinlik ID:", existing_event_id)

            saved_event_id = save_event_to_database(
                database_event
            )

            if saved_event_id is None:
                stats["failed"] += 1
                print("Etkinlik kaydedilemedi:", url)

            elif existing_event_id is not None:
                stats["existing"] += 1
                print("Mevcut etkinlik korundu veya guncellendi.")

            else:
                stats["created"] += 1
                print("Yeni etkinlik kaydedildi.")

            print("Kaydedilen etkinlik ID:", saved_event_id)

        except (
            requests.RequestException,
            ValueError,
            SQLAlchemyError,
        ) as error:
            stats["failed"] += 1

            print("HATA URL:", url)
            print("HATA TIPI:", type(error).__name__)
            print("HATA DETAYI:", error)

        finally:
            if index < len(event_urls):
                time.sleep(2)

    print("\n===== BILETIX UPDATE SUMMARY =====")
    print("Total:", stats["total"])
    print("Created:", stats["created"])
    print("Existing:", stats["existing"])
    print("Skipped:", stats["skipped"])
    print("Failed:", stats["failed"])

    if stats["failed"] > 0:
        print("STATUS: COMPLETED WITH ERRORS")

        raise RuntimeError(
            f"Biletix update failed for "
            f"{stats['failed']} event(s)."
        )

    print("STATUS: SUCCESS")

    return stats


if __name__ == "__main__":
    main()
