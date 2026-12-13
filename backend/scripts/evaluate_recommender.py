"""Öneri motorunu ölçer ve stratejileri karşılaştırır (Seray).

Kullanım (backend klasöründe):

    python -m scripts.evaluate_recommender            # sentetik veriyle (varsayılan)
    python -m scripts.evaluate_recommender --users 120 --seed 7
    python -m scripts.evaluate_recommender --db       # .env'deki gerçek veritabanıyla

Neden sentetik veri? Gerçek kullanıcımız henüz yok; demo verisinde (seed_demo) 4 kullanıcı var,
ölçüm için çok az. Bu betik bellekte (SQLite :memory:) ayrı bir veritabanı kurar, asıl
veritabanına dokunmaz. Sentetik kullanıcılar şöyle davranır:
  - Her kullanıcının 1-2 sevdiği kategori var; kayıtta bunların bir kısmını ilgi alanı seçer.
  - Her etkinliğin kategorinin görmediği gizli bir "tarzı" var (ör. konserde caz / rock / klasik).
    Kullanıcılar da bir tarzı daha çok sever. İçerik tabanlı motor bu tarzı göremez, ancak aynı
    tarzı seven kullanıcıların favorileri üzerinden iş birlikçi filtreleme yakalayabilir.
  - Favorilerin bir kısmı rastgeledir (gürültü).

Karşılaştırılan stratejiler:
  - Rastgele      : yaklaşan etkinliklerden rastgele (alt sınır)
  - Popüler       : giriş yapmamış kullanıcıya verilen liste (cold start)
  - İçerik tabanlı: ilgi alanı + favori/puan/tıklama kategorileri
  - Hibrit        : içerik tabanlı + kullanıcı tabanlı iş birlikçi filtreleme (canlıdaki motor)

Çıktı, rapora doğrudan konabilecek bir Markdown tablosudur.
"""
import argparse
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (tabloların Base'e kaydolması için)
from app.database import Base
from app.models import Category, Event, Favorite, Interest, User
from app.services.evaluation import evaluate
from app.services.recommender import recommend

CATEGORIES = ["konser", "tiyatro", "sinema", "bale", "sergi"]
STYLES = 3                 # her kategoride gizli tarz sayısı
EVENTS_PER_CATEGORY = 15
KS = (5, 10)


# --- Sentetik veri ---

def build_synthetic(db: Session, n_users: int, seed: int) -> None:
    rng = random.Random(seed)
    now = datetime.now(timezone.utc)

    cats = [Category(name=n) for n in CATEGORIES]
    db.add_all(cats)
    db.flush()

    events: list[tuple[Event, int]] = []  # (etkinlik, gizli tarz)
    for c in cats:
        for i in range(EVENTS_PER_CATEGORY):
            style = i % STYLES
            e = Event(
                title=f"{c.name} #{i + 1}",
                category_id=c.id,
                start_date=now + timedelta(days=rng.randint(1, 45), hours=rng.randint(0, 23)),
                price=rng.choice([0, 100, 200, 350]),
                source="sentetik",
            )
            db.add(e)
            events.append((e, style))
    db.flush()

    for u in range(n_users):
        liked_cats = rng.sample(cats, rng.choice([1, 2]))
        style = rng.randrange(STYLES)
        user = User(email=f"u{u}@sentetik", name=f"Kullanıcı {u}", password_hash="-", onboarding_done=True)
        db.add(user)
        db.flush()

        # Kayıtta sevdiği kategorilerin en az birini ilgi alanı olarak seçer
        for c in rng.sample(liked_cats, rng.randint(1, len(liked_cats))):
            db.add(Interest(user_id=user.id, category_id=c.id, weight=1.0))

        liked_ids = {c.id for c in liked_cats}
        favorite_style = [e for e, s in events if e.category_id in liked_ids and s == style]
        other_liked = [e for e, s in events if e.category_id in liked_ids and s != style]
        anything = [e for e, _ in events]

        chosen: set[int] = set()
        for _ in range(rng.randint(4, 8)):
            r = rng.random()
            pool = favorite_style if r < 0.6 else other_liked if r < 0.85 else anything
            chosen.add(rng.choice(pool).id)
        for eid in chosen:
            db.add(Favorite(user_id=user.id, event_id=eid))

    db.commit()


# --- Stratejiler: (db, kullanıcı, k) -> önerilen etkinlik id'leri ---

def _known(db: Session, user: User) -> set[int]:
    return set(db.scalars(select(Favorite.event_id).where(Favorite.user_id == user.id)))


def random_strategy(seed: int):
    rng = random.Random(seed)

    def run(db: Session, user: User, k: int) -> list[int]:
        now = datetime.now(timezone.utc)
        known = _known(db, user)
        ids = [i for i in db.scalars(select(Event.id).where(Event.start_date >= now)) if i not in known]
        rng.shuffle(ids)
        return ids[:k]

    return run


def popular_strategy(db: Session, user: User, k: int) -> list[int]:
    # Giriş yapmamış kullanıcı listesi; kişinin zaten favorilediği etkinlikler adil olsun diye çıkarılır
    known = _known(db, user)
    return [r.event.id for r in recommend(db, None, k + len(known)) if r.event.id not in known][:k]


def content_strategy(db: Session, user: User, k: int) -> list[int]:
    return [r.event.id for r in recommend(db, user, k, use_collaborative=False)]


def hybrid_strategy(db: Session, user: User, k: int) -> list[int]:
    return [r.event.id for r in recommend(db, user, k)]


def run_all(db: Session, seed: int) -> list[tuple[str, object]]:
    strategies = [
        ("Rastgele", random_strategy(seed)),
        ("Popüler (cold start)", popular_strategy),
        ("İçerik tabanlı", content_strategy),
        ("Hibrit (içerik + iş birlikçi)", hybrid_strategy),
    ]
    return [(name, evaluate(db, fn, ks=KS, seed=seed)) for name, fn in strategies]


def to_markdown(results) -> str:
    head = "| Strateji | " + " | ".join(
        f"P@{k} | R@{k} | HR@{k}" for k in KS
    ) + " |"
    sep = "|---|" + "---|" * (3 * len(KS))
    rows = [
        f"| {name} | " + " | ".join(f"{r.precision[k]:.3f} | {r.recall[k]:.3f} | {r.hit_rate[k]:.3f}" for k in KS) + " |"
        for name, r in results
    ]
    return "\n".join([head, sep, *rows])


def memory_session() -> Session:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, _):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, autoflush=False)()


def main() -> None:
    parser = argparse.ArgumentParser(description="Öneri motoru değerlendirmesi (precision/recall@k)")
    parser.add_argument("--users", type=int, default=80, help="sentetik kullanıcı sayısı")
    parser.add_argument("--seed", type=int, default=42, help="rastgelelik tohumu (aynı tohum = aynı sonuç)")
    parser.add_argument("--db", action="store_true", help="sentetik yerine .env'deki veritabanını kullan")
    args = parser.parse_args()

    if args.db:
        from app.database import SessionLocal

        db = SessionLocal()
        source = "gerçek veritabanı"
    else:
        db = memory_session()
        build_synthetic(db, args.users, args.seed)
        source = f"sentetik veri: {args.users} kullanıcı, {len(CATEGORIES) * EVENTS_PER_CATEGORY} etkinlik"

    results = run_all(db, args.seed)
    db.close()

    users = results[0][1].users
    print(f"Değerlendirme ({source}; ölçülen kullanıcı: {users}; favorilerin %30'u gizlendi; seed={args.seed})\n")
    if users == 0:
        print("En az 2 favorisi olan kullanıcı yok, ölçüm yapılamadı.")
        return
    print(to_markdown(results))


if __name__ == "__main__":
    main()
