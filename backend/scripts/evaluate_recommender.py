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
    Kullanıcılar da bir tarzı daha çok sever. Kategori tabanlı motor bu tarzı göremez; aynı
    tarzı seven kullanıcıların favorileri üzerinden iş birlikçi filtreleme yakalayabilir.
  - Tarz, gerçek veride olduğu gibi yalnızca etkinliğin açıklamasında görünür (ör. "saksafon ve
    doğaçlama dolu bir gece"). Açıklamalar tarz başına birkaç cümleden rastgele kurulur, aynı
    kelimeler her etkinlikte geçmez; yapay zeka (anlam vektörleri) tarzı metinden çıkarabilir.
  - Favorilerin bir kısmı rastgeledir (gürültü).

Karşılaştırılan stratejiler:
  - Rastgele      : yaklaşan etkinliklerden rastgele (alt sınır)
  - Popüler       : giriş yapmamış kullanıcıya verilen liste (cold start)
  - İçerik tabanlı: ilgi alanı + favori/puan/tıklama kategorileri
  - Hibrit        : içerik tabanlı + kullanıcı tabanlı iş birlikçi filtreleme (önceki canlı motor)
  - Yapay zeka    : içerik tabanlı + anlam profili (cümle gömmeleri), iş birlikçi yok
  - Hibrit + YZ   : içerik + iş birlikçi + anlam profili, saf puan sıralaması
  - + çeşitlilik  : aynısı, kategori oranları kalibre edilmiş liste (canlı motor)

Anlam katmanı için --backend model (varsayılan, çok dilli dil modeli) veya --backend tfidf
(yedek) seçilebilir; ikisini karşılaştırmak için betiği iki kez çalıştırın.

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
from app.core.config import settings
from app.services import embeddings
from app.services.evaluation import evaluate
from app.services.recommender import recommend

CATEGORIES = ["konser", "tiyatro", "sinema", "bale", "sergi"]
STYLES = 3                 # her kategoride gizli tarz sayısı
EVENTS_PER_CATEGORY = 15
KS = (5, 10)

# Tarz başına açıklama cümleleri (kategori sırası CATEGORIES ile aynı, her biri STYLES tarz)
STYLE_TEXT = {
    "konser": [
        ["Saksafon ve kontrbasın başrolde olduğu bir gece.", "Doğaçlama solo'larla dolu swing akşamı.",
         "New Orleans esintili bir kulüp performansı.", "Piyano triosu standartları yorumluyor.",
         "Bebop ve blues karışımı samimi bir set."],
        ["Elektro gitar ve sert davul ritimleri.", "Distorsiyonlu riff'lerle dolu enerjik bir sahne.",
         "Alternatif ve grunge şarkılarıyla yüksek sesli bir gece.", "Metal ve hard rock klasikleri çalınacak.",
         "Kalabalığın pogo yaptığı canlı bir grup konseri."],
        ["Senfoni orkestrası eşliğinde Beethoven ve Mozart.", "Keman ve viyolonsel için oda müziği resitali.",
         "Şef yönetiminde romantik dönem eserleri.", "Barok dönemden konçertolar seslendirilecek.",
         "Opera aryalarından seçmeler ve koro."],
    ],
    "tiyatro": [
        ["Kahkaha dolu bir yanlış anlaşılmalar komedisi.", "Seyirciyi gülmekten kırıp geçiren bir güldürü.",
         "Absürt espriler ve hızlı diyaloglarla eğlenceli bir oyun.", "Aile kavgalarını mizahla anlatan bir vodvil.",
         "Doğaçlama skeçlerle neşeli bir akşam."],
        ["Kayıp ve yas üzerine sarsıcı bir dram.", "Bir ailenin trajedisini anlatan ağır bir oyun.",
         "Savaşın gölgesinde geçen etkileyici bir hikaye.", "Vicdan ve suçluluk üzerine düşündüren bir metin.",
         "Shakespeare'den uyarlanan bir tragedya."],
        ["Çocuklar için masalsı ve renkli bir oyun.", "Kuklalar ve şarkılarla minikler için bir macera.",
         "Ailece izlenecek eğitici bir çocuk oyunu.", "Hayvan kahramanların dostluk hikayesi, 4-10 yaş.",
         "Sihirli bir ormanda geçen interaktif çocuk gösterisi."],
    ],
    "sinema": [
        ["Gerilim ve korku dolu bir gece gösterimi.", "Perili bir evde geçen ürkütücü bir film.",
         "Kan donduran sahnelerle bir korku klasiği.", "Doğaüstü olaylarla dolu bir gerilim filmi.",
         "Zombi kıyameti üzerine bir korku filmi."],
        ["Bütün aile için animasyon filmi.", "Sevimli karakterlerle çizgi film gösterimi.",
         "Pixar tarzı renkli bir animasyon macerası.", "Çocukların seveceği bir animasyon müzikali.",
         "Konuşan hayvanların komik animasyon serüveni."],
        ["Doğa ve iklim üzerine bir belgesel.", "Gerçek bir hikayeyi anlatan ödüllü belgesel.",
         "Tarihi olayları arşiv görüntüleriyle anlatan belgesel.", "Okyanus yaşamını keşfeden bir belgesel.",
         "Bir sanatçının hayatını konu alan biyografik belgesel."],
    ],
    "bale": [
        ["Çaykovski'nin klasik balesi, puantlar ve tütülerle.", "Kuğu Gölü'nden sahneler, klasik koreografi.",
         "Romantik dönem balesi, orkestra eşliğinde.", "Klasik bale repertuvarından bir gala.",
         "Prima balerinin solo performansı."],
        ["Çağdaş dans topluluğundan deneysel bir performans.", "Modern dans ve video sanatı bir arada.",
         "Sokak dansı ve hip hop öğeleriyle bir gösteri.", "Doğaçlama hareketlerle çağdaş bir koreografi.",
         "Elektronik müzik eşliğinde modern dans."],
        ["Anadolu halk danslarından bir derleme.", "Zeybek, horon ve halay figürleriyle bir gece.",
         "Yöresel kostümlerle halk oyunları gösterisi.", "Kafkas ve Ege danslarından seçmeler.",
         "Davul zurna eşliğinde folklor gösterisi."],
    ],
    "sergi": [
        ["Yağlıboya tablolardan oluşan bir resim sergisi.", "Empresyonist ressamlardan eserler.",
         "Tuval üzerine akrilik soyut resimler.", "Genç ressamların suluboya çalışmaları.",
         "Portre ve natürmort resimleri."],
        ["Sokak fotoğrafçılığı üzerine bir seçki.", "Siyah beyaz fotoğraflarla şehir hayatı.",
         "Doğa fotoğrafçılarının ödüllü kareleri.", "Belgesel fotoğrafçılığından portreler.",
         "Analog kamerayla çekilmiş fotoğraflar."],
        ["Mermer ve bronz heykellerden bir sergi.", "Seramik ve çömlek eserleri.",
         "Üç boyutlu yerleştirmeler ve heykeller.", "Ahşap oyma ve heykel çalışmaları.",
         "Metal heykellerle açık hava sergisi."],
    ],
}
GENERIC_TEXT = ["Biletler sınırlı sayıdadır.", "Kapı açılışı etkinlikten bir saat öncedir.",
                "Ankara'nın sevilen sahnelerinden birinde.", "Ayrıntılı bilgi gişede."]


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
            sentences = rng.sample(STYLE_TEXT[c.name][style], 2) + [rng.choice(GENERIC_TEXT)]
            rng.shuffle(sentences)
            e = Event(
                title=f"{c.name} #{i + 1}",
                description=" ".join(sentences),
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
    return [r.event.id for r in recommend(db, user, k, use_collaborative=False, use_semantic=False, diversify=False)]


def hybrid_strategy(db: Session, user: User, k: int) -> list[int]:
    return [r.event.id for r in recommend(db, user, k, use_semantic=False, diversify=False)]


def semantic_strategy(db: Session, user: User, k: int) -> list[int]:
    return [r.event.id for r in recommend(db, user, k, use_collaborative=False, diversify=False)]


def undiversified_strategy(db: Session, user: User, k: int) -> list[int]:
    return [r.event.id for r in recommend(db, user, k, diversify=False)]


def full_strategy(db: Session, user: User, k: int) -> list[int]:
    return [r.event.id for r in recommend(db, user, k)]


def run_all(db: Session, seed: int) -> list[tuple[str, object]]:
    strategies = [
        ("Rastgele", random_strategy(seed)),
        ("Popüler (cold start)", popular_strategy),
        ("İçerik tabanlı", content_strategy),
        ("Hibrit (içerik + iş birlikçi)", hybrid_strategy),
        ("Yapay zeka (içerik + anlam profili)", semantic_strategy),
        ("Hibrit + yapay zeka, çeşitlilik yok", undiversified_strategy),
        ("Hibrit + yapay zeka + çeşitlilik (canlı motor)", full_strategy),
    ]
    return [(name, evaluate(db, fn, ks=KS, seed=seed), category_spread(db, fn)) for name, fn in strategies]


def category_spread(db: Session, strategy, k: int = 10) -> float:
    """Çeşitlilik: kullanıcı başına ilk k önerideki ortalama farklı kategori sayısı."""
    users = db.scalars(select(User).order_by(User.id)).all()
    if not users:
        return 0.0
    cats = dict(db.execute(select(Event.id, Event.category_id)).all())
    return sum(len({cats[i] for i in strategy(db, u, k)}) for u in users) / len(users)


def to_markdown(results) -> str:
    head = "| Strateji | " + " | ".join(
        f"P@{k} | R@{k} | HR@{k}" for k in KS
    ) + " | Kategori@10 |"
    sep = "|---|" + "---|" * (3 * len(KS) + 1)
    rows = [
        f"| {name} | "
        + " | ".join(f"{r.precision[k]:.3f} | {r.recall[k]:.3f} | {r.hit_rate[k]:.3f}" for k in KS)
        + f" | {spread:.2f} |"
        for name, r, spread in results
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
    parser.add_argument("--backend", choices=["model", "tfidf"], default="model",
                        help="anlam katmanı: çok dilli dil modeli (varsayılan) veya TF-IDF yedeği")
    args = parser.parse_args()
    settings.embedding_backend = args.backend
    embeddings.reset_cache()

    if args.db:
        from app.database import SessionLocal

        db = SessionLocal()
        source = "gerçek veritabanı"
    else:
        db = memory_session()
        build_synthetic(db, args.users, args.seed)
        source = f"sentetik veri: {args.users} kullanıcı, {len(CATEGORIES) * EVENTS_PER_CATEGORY} etkinlik"

    results = run_all(db, args.seed)
    index = embeddings.get_index(db)
    db.close()
    if index is not None and index.backend != args.backend:
        source += f"; DİKKAT: model yüklenemedi, anlam katmanı {index.backend} ile ölçüldü"
    elif index is not None:
        source += f"; anlam katmanı: {embeddings.MODEL_NAME if index.backend == 'model' else 'TF-IDF'}"

    users = results[0][1].users
    print(f"Değerlendirme ({source}; ölçülen kullanıcı: {users}; favorilerin %30'u gizlendi; seed={args.seed})\n")
    if users == 0:
        print("En az 2 favorisi olan kullanıcı yok, ölçüm yapılamadı.")
        return
    print(to_markdown(results))


if __name__ == "__main__":
    main()
