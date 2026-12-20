"""Shared category normalization and persistence."""

from app.database import normalize_turkish
from app.models import Category


def normalize_category_name(name):
    cleaned = " ".join((name or "").split())
    normalized = normalize_turkish(cleaned)

    alias = normalized.replace("\u0131", "i")

    if alias in ("", "di?er", "diger", "di\u011fer"):
        return "Di\u011fer"

    return cleaned


def get_or_create_category(db, name):
    name = normalize_category_name(name)
    normalized = normalize_turkish(name)

    categories = db.query(Category).order_by(Category.id).all()

    for category in categories:
        existing = normalize_turkish(
            normalize_category_name(category.name)
        )

        if existing == normalized:
            return category.id

    category = Category(name=name)
    db.add(category)
    db.flush()

    return category.id
