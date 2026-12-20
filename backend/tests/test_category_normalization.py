import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Category
from app.services.category_service import normalize_category_name
from app.services.tag_service import extract_category_supported_tags

from app.scrapers import (
    biletix_scraper,
    cankaya_scraper,
    cso_scraper,
    opera_scraper,
)


@pytest.mark.parametrize(
    "name",
    [None, "", "  ", "Di?er", "Diger", "Di\u011fer", "D\u0130\u011eER"],
)
def test_other_category_normalization(name):
    assert normalize_category_name(name) == "Di\u011fer"


def test_category_whitespace():
    assert normalize_category_name(
        "  Aile   /   E\u011flence  "
    ) == "Aile / E\u011flence"


@pytest.mark.parametrize(
    "scraper",
    [
        biletix_scraper,
        cankaya_scraper,
        cso_scraper,
        opera_scraper,
    ],
)
def test_scraper_category_deduplication(scraper):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    try:
        with Session(engine) as db:
            first = scraper.get_or_create_category(
                db, "Di\u011fer"
            )

            for name in ["Di?er", "Diger", "  Di\u011fer  "]:
                assert scraper.get_or_create_category(
                    db, name
                ) == first

            assert db.query(Category).count() == 1

            second = scraper.get_or_create_category(
                db, "Konser"
            )

            assert scraper.get_or_create_category(
                db, "  KONSER  "
            ) == second

            assert db.query(Category).count() == 2
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    "word",
    ["konserler", "konserleri", "konserlerinde"],
)
def test_plural_concert_tags(word):
    tags = extract_category_supported_tags(
        "Wonderluma",
        f"{word} ve stand-up",
        "Aile / E\u011flence",
    )

    assert set(tags) == {"Konser", "Stand-up"}


def test_concert_word_boundary():
    tags = extract_category_supported_tags(
        "Konservatuvar", None, None
    )

    assert "Konser" not in tags



@pytest.mark.parametrize(
    "name",
    ["DIGER", "DI?ER", "DI\u011eER", "D\u0131ger"],
)
def test_uppercase_other_category_aliases(name):
    assert normalize_category_name(name) == "Di\u011fer"


@pytest.mark.parametrize(
    "legacy_name",
    ["DIGER", "DI?ER", "DI\u011eER"],
)
def test_legacy_category_alias_reused(legacy_name):
    from app.services.category_service import get_or_create_category

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    try:
        with Session(engine) as db:
            legacy = Category(name=legacy_name)
            db.add(legacy)
            db.flush()

            category_id = get_or_create_category(
                db, "Di\u011fer"
            )

            assert category_id == legacy.id
            assert db.query(Category).count() == 1
    finally:
        engine.dispose()
