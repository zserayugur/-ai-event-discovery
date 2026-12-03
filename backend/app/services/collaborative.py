"""Kullanıcı tabanlı iş birlikçi filtreleme (Seray).

"Senin gibi zevkleri olan kullanıcılar bunları beğendi" sinyali.

1. Her kullanıcı için etkinliklere verdiği örtük/açık geri bildirimlerden bir
   tercih vektörü çıkarılır (favori, puan, tıklama, bilet linki, ilgilenmiyorum).
2. Hedef kullanıcıyla en az bir ortak etkinliği olan kullanıcılar arasında
   kosinüs benzerliği hesaplanır, en benzer K komşu seçilir.
3. Bir aday etkinliğin puanı, komşuların o etkinliğe verdiği değerlerin
   benzerlikle ağırlıklı ortalamasıdır. Sonuç 0-1 aralığına normalize edilir.

İrem'in app/services/similarity.py dosyası etkinlik-etkinlik (item-item)
benzerliği ile "benzer etkinlikler" listesini üretir; burada ise kullanıcı-
kullanıcı benzerliği ile kişiye özel liste için ek bir sinyal üretilir.

Hiç sinyali olmayan (yeni) kullanıcıda boş sözlük döner; bu durumda öneri
motoru içerik tabanlı puana ve cold start mantığına düşer.
"""
from collections import defaultdict
from math import sqrt

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Favorite, Interaction, Rating, User

# Bir kullanıcının bir etkinliğe olan ilgisine sinyallerin katkısı
FAVORITE_VALUE = 1.0
RATING_SCALE = 0.5            # (puan - 3) * 0.5 → 5 yıldız +1.0, 1 yıldız -1.0
INTERACTION_VALUES = {"view": 0.05, "click": 0.2, "ticket_click": 0.6, "dismiss": -1.0}
VALUE_CLAMP = 2.0             # tek etkinlik için toplam değer [-2, 2] aralığında tutulur

NEIGHBOR_COUNT = 20           # K: en benzer kaç kullanıcıya bakılacak
MIN_SIMILARITY = 0.05         # bundan az benzer kullanıcılar komşu sayılmaz


def _user_vectors(db: Session, user_ids: set[int] | None = None) -> dict[int, dict[int, float]]:
    """Kullanıcı -> {etkinlik: değer}. user_ids verilirse yalnızca o kullanıcılar okunur."""
    vectors: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))

    def where(column):
        return [column.in_(user_ids)] if user_ids is not None else []

    for uid, eid in db.execute(select(Favorite.user_id, Favorite.event_id).where(*where(Favorite.user_id))):
        vectors[uid][eid] += FAVORITE_VALUE
    for uid, eid, r in db.execute(
        select(Rating.user_id, Rating.event_id, Rating.rating).where(*where(Rating.user_id))
    ):
        vectors[uid][eid] += RATING_SCALE * (r - 3)
    for uid, eid, t in db.execute(
        select(Interaction.user_id, Interaction.event_id, Interaction.type).where(*where(Interaction.user_id))
    ):
        vectors[uid][eid] += INTERACTION_VALUES.get(t, 0.0)

    return {
        uid: {eid: max(-VALUE_CLAMP, min(VALUE_CLAMP, v)) for eid, v in events.items() if v != 0}
        for uid, events in vectors.items()
    }


def _cosine(a: dict[int, float], b: dict[int, float]) -> float:
    common = a.keys() & b.keys()
    if not common:
        return 0.0
    dot = sum(a[k] * b[k] for k in common)
    norm = sqrt(sum(v * v for v in a.values())) * sqrt(sum(v * v for v in b.values()))
    return dot / norm if norm else 0.0


def _co_users(db: Session, user_id: int, event_ids: set[int]) -> set[int]:
    """Hedef kullanıcıyla en az bir ortak etkinliğe sinyal vermiş diğer kullanıcılar."""
    if not event_ids:
        return set()
    users: set[int] = set()
    for model in (Favorite, Rating, Interaction):
        users |= set(
            db.scalars(select(model.user_id).where(model.event_id.in_(event_ids), model.user_id != user_id).distinct())
        )
    return users


def neighbors(db: Session, user: User) -> list[tuple[int, float]]:
    """En benzer kullanıcılar: [(user_id, benzerlik)], büyükten küçüğe."""
    own = _user_vectors(db, {user.id}).get(user.id, {})
    if not own:
        return []
    others = _user_vectors(db, _co_users(db, user.id, set(own)))
    sims = [(uid, _cosine(own, vec)) for uid, vec in others.items()]
    sims = [(uid, s) for uid, s in sims if s >= MIN_SIMILARITY]
    sims.sort(key=lambda x: -x[1])
    return sims[:NEIGHBOR_COUNT]


def collaborative_scores(db: Session, user: User | None) -> dict[int, float]:
    """Etkinlik -> 0..1 arası iş birlikçi puan. Sinyal yoksa boş sözlük."""
    if user is None:
        return {}
    nbrs = neighbors(db, user)
    if not nbrs:
        return {}

    vectors = _user_vectors(db, {uid for uid, _ in nbrs})
    weighted: dict[int, float] = defaultdict(float)
    sim_total: dict[int, float] = defaultdict(float)
    for uid, sim in nbrs:
        for eid, value in vectors.get(uid, {}).items():
            weighted[eid] += sim * value
            sim_total[eid] += sim

    # Benzerlikle ağırlıklı ortalama, kaç komşunun beğendiğiyle (güven) çarpılır
    raw = {
        eid: (weighted[eid] / sim_total[eid]) * min(1.0, sim_total[eid])
        for eid in weighted
        if weighted[eid] > 0
    }
    top = max(raw.values(), default=0.0)
    return {eid: round(v / top, 4) for eid, v in raw.items()} if top else {}
