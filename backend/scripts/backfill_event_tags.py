"""Bütün etkinliklere etiketleri uygular (Seray).

Kelime etiketleri (tag_service) ve yapay zeka ile ruh hali etiketleri (app/services/ai_tags.py).
Var olan etiketleri silmez, yalnızca eksikleri ekler; tekrar çalıştırmak güvenlidir.
Uygulama açılışında da arka planda çalışır; bu betik elle ya da scraper'dan sonra çalıştırmak içindir.

    python -m scripts.backfill_event_tags
"""
from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import Tag
from app.models.tag import event_tags
from app.services.ai_tags import tag_all_events


def main() -> None:
    db = SessionLocal()
    try:
        changed = tag_all_events(db)
        print(f"Etiketi değişen etkinlik: {changed}")
        rows = db.execute(
            select(Tag.name, func.count()).join(event_tags, event_tags.c.tag_id == Tag.id)
            .group_by(Tag.name).order_by(func.count().desc())
        )
        for name, n in rows:
            print(f"  {name}: {n}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
