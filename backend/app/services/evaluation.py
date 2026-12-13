"""Öneri motorunun çevrimdışı değerlendirmesi (Seray).

Yöntem: her kullanıcının favorilerinin bir kısmı "gizlenir" (test kümesi), motor kalan
sinyallerle öneri listesi üretir, gizlenen etkinliklerin listenin ilk k sırasında çıkıp
çıkmadığına bakılır. Veritabanındaki değişiklik her kullanıcıdan sonra geri alınır.

Ölçütler (k = listenin ilk kaç önerisine bakıldığı):
  - precision@k : ilk k önerinin ne kadarı gerçekten beğenilen (gizlenen) etkinlik
  - recall@k    : gizlenen etkinliklerin ne kadarı ilk k öneride yakalandı
  - hit rate@k  : ilk k öneride en az bir isabet olan kullanıcıların oranı
Sonuçlar kullanıcılar üzerinden ortalanır.
"""
import random
from dataclasses import dataclass, field
from typing import Callable

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Favorite, User


def precision_at_k(recommended: list[int], relevant: set[int], k: int) -> float:
    if k <= 0:
        return 0.0
    return len(set(recommended[:k]) & relevant) / k


def recall_at_k(recommended: list[int], relevant: set[int], k: int) -> float:
    if not relevant:
        return 0.0
    return len(set(recommended[:k]) & relevant) / len(relevant)


def hit_at_k(recommended: list[int], relevant: set[int], k: int) -> float:
    return 1.0 if set(recommended[:k]) & relevant else 0.0


# Bir strateji: (db, kullanıcı, kaç öneri) -> önerilen etkinlik id'leri (sıralı)
Strategy = Callable[[Session, User, int], list[int]]


@dataclass
class EvalResult:
    users: int = 0
    precision: dict[int, float] = field(default_factory=dict)
    recall: dict[int, float] = field(default_factory=dict)
    hit_rate: dict[int, float] = field(default_factory=dict)


def holdout_split(fav_ids: list[int], ratio: float, rng: random.Random) -> set[int]:
    """Favorilerin ~ratio kadarını test için ayırır (en az 1, en az 1 de eğitimde kalır)."""
    n = max(1, round(len(fav_ids) * ratio))
    n = min(n, len(fav_ids) - 1)
    return set(rng.sample(sorted(fav_ids), n))


def evaluate(
    db: Session,
    strategy: Strategy,
    ks: tuple[int, ...] = (5, 10),
    holdout_ratio: float = 0.3,
    seed: int = 42,
) -> EvalResult:
    """Favorisi en az 2 olan her kullanıcı için gizle-öner-ölç döngüsü.

    Aynı seed ile her strateji aynı gizlenen favorileri görür; böylece karşılaştırma adil olur.
    """
    rng = random.Random(seed)
    top_k = max(ks)
    sums = {name: {k: 0.0 for k in ks} for name in ("p", "r", "h")}
    count = 0

    for user in db.scalars(select(User).order_by(User.id)).all():
        favs = list(db.scalars(select(Favorite.event_id).where(Favorite.user_id == user.id)))
        if len(favs) < 2:
            continue
        hidden = holdout_split(favs, holdout_ratio, rng)

        db.execute(delete(Favorite).where(Favorite.user_id == user.id, Favorite.event_id.in_(hidden)))
        db.flush()
        try:
            recommended = strategy(db, user, top_k)
        finally:
            db.rollback()  # gizlenen favoriler geri gelir

        for k in ks:
            sums["p"][k] += precision_at_k(recommended, hidden, k)
            sums["r"][k] += recall_at_k(recommended, hidden, k)
            sums["h"][k] += hit_at_k(recommended, hidden, k)
        count += 1

    if count == 0:
        return EvalResult()
    return EvalResult(
        users=count,
        precision={k: round(v / count, 4) for k, v in sums["p"].items()},
        recall={k: round(v / count, 4) for k, v in sums["r"].items()},
        hit_rate={k: round(v / count, 4) for k, v in sums["h"].items()},
    )
