"""Etkinlik etiketi yönetimi (Elifnaz)."""

import re

from app.database import normalize_turkish
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Event, Tag


def assign_event_tags(
    db: Session,
    event: Event,
    tag_names: list[str]
) -> bool:
    """Etkinliğe benzersiz etiketler ekler."""

    existing_names = {tag.name for tag in event.tags}
    changed = False

    for name in tag_names:
        name = name.strip()

        if not name or name in existing_names:
            continue

        tag = db.scalar(
            select(Tag).where(Tag.name == name)
        )

        if tag is None:
            tag = Tag(name=name)
            db.add(tag)
            db.flush()

        event.tags.append(tag)
        existing_names.add(name)
        changed = True

    return changed


def extract_event_tags(title, description):
    text = normalize_turkish(
        f"{title or ''} {description or ''}"
    )

    tag_keywords = {'DJ': ['dj'],
 'Yılbaşı': ['yılbaşı', 'yeni yıl'],
 'Pop': ['pop'],
 'Parti': ['parti', 'partisi'],
 'Akvaryum': ['akvaryum'],
 'Hayvanat Bahçesi': ['hayvanat bahçesi'],
 'Müze': ['müze', 'müzesi', 'müzeler', 'müzeleri', 'müzede', 'müzesinde'],
 'Sanat': ['sanat'],
 'Festival': ['festival', 'festivali'],
 'Çocuk': ['çocuk',
           'çocuklar',
           'çocukların',
           'çocuklara',
           'çocukları',
           'çocuğa',
           'çocuklarla'],
 'Dans': ['dans', 'dansı', 'dansla', 'danslı', 'danslar', 'dansları'],
 'Tiyatro': ['tiyatro',
             'tiyatrosu',
             'çocuk oyunu',
             'tiyatro oyunu',
             'sahneye uyarlanan'],
 'Atölye': ['atölye',
            'atölyesi',
            'atölyeleri',
            'workshop',
            'atölyede',
            'atölyesinde',
            'atölyeye',
            'atölyenin',
            'atölyeler'],
 'Resim': ['resim', 'yağlıboya', 'yağlı boya'],
 'Parfüm': ['parfüm', 'parfümü'],
 'Seramik': ['seramik', 'çömlek'],
 'Mum': ['mum atölyesi', 'mum yapımı'],
 'Konser': ['konser', 'konseri', 'konserler', 'konserleri', 'konserlerinde'],
 'Klasik Müzik': ['klasik müzik', 'senfoni'],
 'Opera': ['opera', 'operası'],
 'Bale': ['bale', 'balesi'],
 'Caz': ['caz', 'jazz'],
 'Rock': ['rock'],
 'Stand-up': ['stand-up', 'stand up', 'standup'],
 'Komedi': ['komedi', 'komedisi'],
 'Sergi': ['sergi', 'sergisi'],
 'Spor': ['spor', 'turnuva', 'maraton'],
 'Eğitim': ['eğitim', 'seminer', 'konferans'],
 'Gezi': ['gezi', 'seyir terası', 'skyview'],
 'Aile': ['aile', 'ailece']}

    pop_text = re.sub(
        r"(?<!\w)pop[\s-]+art(?!\w)",
        " ",
        text,
    )

    tags = []

    for tag, keywords in tag_keywords.items():
        if tag == "Pop":
            search_text = pop_text

        elif tag == "Tiyatro":
            search_text = re.sub(
                r"(?<!\w)tiyatro\s+(?:salonu|salonunda|sahnesi|sahnesinde)(?!\w)",
                " ",
                text,
            )

        else:
            search_text = text

        if any(
            re.search(
                r"(?<!\w)"
                + re.escape(normalize_turkish(keyword))
                + r"(?!\w)",
                search_text,
            )
            for keyword in keywords
        ):
            tags.append(tag)

    return tags


def extract_category_supported_tags(
    title,
    description,
    category_name=None,
):
    """Metin ve kategori bilgisine gore etiket uretir."""

    tags = set(extract_event_tags(title, description))

    category = normalize_turkish(
        " ".join((category_name or "").split())
    )

    title_text = normalize_turkish(
        " ".join((title or "").split())
    )

    category_tags = {
        "konser": {"Konser"},
        "tiyatro": {"Tiyatro"},
        "atölye": {"Atölye"},
        "sergi": {"Sergi"},
        "opera": {"Opera"},
        "bale": {"Bale"},
        "müzikal": {"Müzikal"},
        "panel": {"Panel"},
        "gösteri": {"Gösteri"},
        "çocuk etkinliği": {"Çocuk"},
        "aile / eğlence": {"Aile"},
        "müze / sergi": {"Müze", "Sergi"},
        "film gösterimi/belgesel": {"Film", "Belgesel"},
        "opera ve bale": {"Opera", "Bale"},
    }

    # Belirsiz veya birlesik kategorilerde
    # desteklenmeyen alt turleri zorla ekleme.
    ambiguous_categories = {
        "müze / sergi",
        "film gösterimi/belgesel",
        "opera ve bale",
        "aile / eğlence",
    }

    conference_title = re.search(
        r"(?<!\w)(?:konferans[ıi]?|seminer[i]?|sempozyum[u]?)(?!\w)",
        title_text,
    )

    if conference_title:
        tags.add("Eğitim")

        if category == "konser":
            category = ""

    if category not in ambiguous_categories:
        tags.update(category_tags.get(category, set()))

    return sorted(tags)


def enrich_event_tags(db: Session, event: Event) -> bool:
    """Etkinlik metni ve kategorisinden etiket ekler."""

    from app.models import Category

    category = (
        db.get(Category, event.category_id)
        if event.category_id is not None
        else event.category
    )

    category_name = (
        category.name
        if category is not None
        else None
    )

    return assign_event_tags(
        db,
        event,
        extract_category_supported_tags(
            event.title,
            event.description,
            category_name,
        ),
    )
