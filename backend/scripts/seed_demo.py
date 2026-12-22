"""Öneri ekranlarını denemek için örnek veri (Seray).

Kullanım (backend klasöründe):

    python -m scripts.seed_demo

- Kategori, mekân ve yaklaşan etkinlik ekler (aynı isimde varsa tekrar eklemez).
- 4 demo kullanıcı oluşturur ve birkaç favori/puan verir; böylece iş birlikçi
  filtreleme ("benzer zevkteki kullanıcılar beğendi") gerçek veri olmadan da görülebilir.
- Demo kullanıcıların şifresi: demo1234  (ör. ayse@demo.com)
- admin@demo.com (şifre demo1234) yönetici hesabıdır: etkinlik ekleyip düzenleyebilir/silebilir.

Gerçek veri Elifnaz'ın scraper'ından gelir; bu betik sadece geliştirme ve sunum içindir.
"""
from datetime import timedelta

from sqlalchemy import select

import app.models  # noqa: F401
from app.core.category_merge import category_key
from app.core.schema_upgrade import upgrade_schema
from app.core.timeutil import now_local
from app.core.security import hash_password
from app.database import Base, SessionLocal, engine
from app.models import Category, Event, Favorite, Interest, Rating, User, Venue

CATEGORIES = ["konser", "tiyatro", "sinema", "bale", "sergi"]

# (ad, adres, enlem, boylam) -- koordinatlar harita görünümü (İrem) için yaklaşık değerler
VENUES = [
    ("CSO Ada Ankara", "Talatpaşa Bulvarı No:38, Altındağ", 39.9400, 32.8550),
    ("Ankara Devlet Tiyatrosu Büyük Tiyatro", "Ulus, Altındağ", 39.9420, 32.8560),
    ("Kızılay Büyülü Fener", "Kızılay, Çankaya", 39.9208, 32.8541),
    ("Erimtan Arkeoloji ve Sanat Müzesi", "Kale, Altındağ", 39.9410, 32.8630),
    ("IF Performance Hall Tunus", "Tunus Caddesi, Çankaya", 39.9040, 32.8610),
]

# (başlık, kategori, mekân sırası, kaç gün sonra, fiyat)
EVENTS = [
    ("Caz Gecesi: Ankara All Stars", "konser", 4, 3, 350),
    ("Senfoni Akşamı: Beethoven 9", "konser", 0, 9, 200),
    ("Rock'n Ankara", "konser", 4, 16, 450),
    ("Hamlet", "tiyatro", 1, 5, 120),
    ("Cimri", "tiyatro", 1, 12, 100),
    ("Kuğu Gölü", "bale", 0, 7, 300),
    ("Fındıkkıran", "bale", 0, 21, 300),
    ("Klasik Film Geceleri: Casablanca", "sinema", 2, 2, 90),
    ("Bağımsız Kısa Filmler Seçkisi", "sinema", 2, 10, 0),
    ("Anadolu Seramikleri Sergisi", "sergi", 3, 1, 0),
    ("Çağdaş Fotoğraf Sergisi", "sergi", 3, 14, 50),
]

# Demo kullanıcılar ve favorileri (etkinlik başlıkları)
USERS = {
    "ayse@demo.com": ("Ayşe", ["konser"], ["Caz Gecesi: Ankara All Stars"]),
    "can@demo.com": ("Can", ["konser", "tiyatro"], ["Caz Gecesi: Ankara All Stars", "Hamlet", "Rock'n Ankara"]),
    "deniz@demo.com": ("Deniz", ["bale"], ["Kuğu Gölü", "Fındıkkıran"]),
    "ece@demo.com": ("Ece", ["sergi", "sinema"], ["Anadolu Seramikleri Sergisi", "Klasik Film Geceleri: Casablanca"]),
}
RATINGS = [("can@demo.com", "Senfoni Akşamı: Beethoven 9", 5), ("ayse@demo.com", "Cimri", 2)]


def get_or_create(db, model, defaults=None, **filters):
    obj = db.scalar(select(model).filter_by(**filters))
    if obj is None:
        obj = model(**filters, **(defaults or {}))
        db.add(obj)
        db.flush()
    return obj


def main():
    Base.metadata.create_all(bind=engine)
    upgrade_schema(engine)
    db = SessionLocal()
    now = now_local().replace(hour=20, minute=0, second=0, microsecond=0)

    # Kategori zaten scraper'dan büyük harfle gelmiş olabilir ("Konser"); kopya açılmasın.
    existing_cats = {category_key(c.name): c for c in db.scalars(select(Category))}
    cats = {
        name: existing_cats.get(category_key(name)) or get_or_create(db, Category, name=name)
        for name in CATEGORIES
    }
    venues = [
        get_or_create(
            db, Venue, name=n, defaults={"city": "Ankara", "address": a, "latitude": str(lat), "longitude": str(lng)}
        )
        for n, a, lat, lng in VENUES
    ]
    events = {
        title: get_or_create(
            db,
            Event,
            title=title,
            defaults={
                "category_id": cats[cat].id,
                "venue_id": venues[v].id,
                "start_date": now + timedelta(days=days),
                "price": price,
                "source": "demo",
            },
        )
        for title, cat, v, days, price in EVENTS
    }

    users = {}
    for email, (name, interests, favorites) in USERS.items():
        user = get_or_create(
            db, User, email=email, defaults={"name": name, "password_hash": hash_password("demo1234")}
        )
        users[email] = user
        user.onboarding_done = True
        for cat in interests:
            get_or_create(db, Interest, user_id=user.id, category_id=cats[cat].id)
        for title in favorites:
            get_or_create(db, Favorite, user_id=user.id, event_id=events[title].id)
    admin = get_or_create(
        db, User, email="admin@demo.com", defaults={"name": "Yönetici", "password_hash": hash_password("demo1234")}
    )
    admin.is_admin = True
    admin.onboarding_done = True

    for email, title, rating in RATINGS:
        get_or_create(db, Rating, user_id=users[email].id, event_id=events[title].id, defaults={"rating": rating})

    db.commit()
    db.close()
    print(f"Hazır: {len(cats)} kategori, {len(events)} etkinlik, {len(users)} demo kullanıcı + admin@demo.com (şifre: demo1234)")


if __name__ == "__main__":
    main()
