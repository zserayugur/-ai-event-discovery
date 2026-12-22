"""Benzer etkinlik önerisi: "bunu sevenler şunu da sevdi" (İrem).

Önce bir etkinliği "beğenen" (favorileyen, 4+ puan veren veya bilet linkine
tıklayan) kullanıcılar bulunur; bu kullanıcıların beğendiği diğer etkinlikler,
kaç farklı kullanıcı tarafından paylaşıldığına (birlikte-beğenilme sayısı)
göre sıralanır — klasik item-item iş birlikçi filtreleme.

Henüz hiç sinyali olmayan (yeni) bir etkinlik için cold start çözümü: aynı
kategorideki en yakın tarihli etkinliklere düşülür (recommender.py'deki
cold start mantığıyla aynı yaklaşım).

Yapay zeka katmanı (app/services/embeddings.py) açıksa: etkinliklerin anlam
vektörleri arasındaki kosinüs benzerliği de puana katılır. Hiç ortak beğenisi
olmayan yeni bir etkinlik için de konusu/tarzı benzeyen etkinlikler bulunur
(kategori ve tarihe göre sıralama yerine). Model yoksa eski davranış sürer.
"""
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutil import now_local
from app.models import Event, Favorite, Interaction, Rating
from app.services.embeddings import get_index, tr_lower

POSITIVE_INTERACTIONS = ("click", "ticket_click")
MIN_POSITIVE_RATING = 4

# Anlam katmanı açıkken puan payları
CO_LIKE_SHARE = 0.5
CONTENT_SHARE = 0.4
SAME_CATEGORY_BONUS = 0.1
CF_REASON = "Bunu beğenenler bunu da beğendi"
CONTENT_REASON = "Konusu ve tarzı benziyor"


@dataclass
class SimilarEvent:
    event: Event
    score: float
    reason: str


def _users_who_liked(db: Session, event_id: int) -> set[int]:
    favs = set(db.scalars(select(Favorite.user_id).where(Favorite.event_id == event_id)))
    ratings = set(
        db.scalars(select(Rating.user_id).where(Rating.event_id == event_id, Rating.rating >= MIN_POSITIVE_RATING))
    )
    clicks = set(
        db.scalars(
            select(Interaction.user_id).where(
                Interaction.event_id == event_id, Interaction.type.in_(POSITIVE_INTERACTIONS)
            )
        )
    )
    return favs | ratings | clicks


def _liked_event_ids_by_user(db: Session, user_ids: set[int]) -> dict[int, set[int]]:
    liked: dict[int, set[int]] = {uid: set() for uid in user_ids}
    for uid, eid in db.execute(select(Favorite.user_id, Favorite.event_id).where(Favorite.user_id.in_(user_ids))):
        liked[uid].add(eid)
    for uid, eid in db.execute(
        select(Rating.user_id, Rating.event_id).where(Rating.user_id.in_(user_ids), Rating.rating >= MIN_POSITIVE_RATING)
    ):
        liked[uid].add(eid)
    for uid, eid in db.execute(
        select(Interaction.user_id, Interaction.event_id).where(
            Interaction.user_id.in_(user_ids), Interaction.type.in_(POSITIVE_INTERACTIONS)
        )
    ):
        liked[uid].add(eid)
    return liked


def _co_liked_counts(db: Session, liker_ids: set[int], exclude_event_id: int) -> dict[int, int]:
    if not liker_ids:
        return {}
    counts: dict[int, int] = {}
    for liked_events in _liked_event_ids_by_user(db, liker_ids).values():
        for eid in liked_events:
            if eid != exclude_event_id:
                counts[eid] = counts.get(eid, 0) + 1
    return counts


def similar_events(db: Session, event_id: int, limit: int = 10) -> list[SimilarEvent]:
    target = db.get(Event, event_id)
    if target is None:
        return []

    now = now_local()
    upcoming = {
        e.id: e for e in db.scalars(select(Event).where(Event.id != event_id, Event.start_date >= now))
    }

    counts = _co_liked_counts(db, _users_who_liked(db, event_id), event_id)
    max_count = max(counts.values(), default=0)

    index = get_index(db)
    target_vec = index.vector(event_id) if index else None
    if target_vec is not None:
        return _semantic_similar(target, upcoming, counts, max_count, index.similarities(target_vec), limit)

    results: list[SimilarEvent] = []
    for eid, count in counts.items():
        event = upcoming.get(eid)
        if event is None:  # geçmişte kalmış veya bulunamayan etkinlik
            continue
        results.append(
            SimilarEvent(event=event, score=round(count / max_count, 4), reason=CF_REASON)
        )

    if len(results) < limit:
        covered_ids = {r.event.id for r in results}
        same_category = sorted(
            (e for e in upcoming.values() if e.category_id == target.category_id and e.id not in covered_ids),
            key=lambda e: e.start_date,
        )
        for event in same_category:
            if len(results) >= limit:
                break
            results.append(
                SimilarEvent(event=event, score=0.0, reason=f"{event.category.name.capitalize()} kategorisinde yaklaşan etkinlik")
            )

    results.sort(key=lambda r: (-r.score, r.event.start_date))
    return results[:limit]


def same_show(e: Event) -> str:
    """Aynı gösterinin farklı seanslarını tanımak için normalize başlık."""
    return " ".join(tr_lower(e.title or "").split())


def _semantic_similar(target, upcoming, counts, max_count, sims, limit) -> list[SimilarEvent]:
    """Ortak beğeni + içerik (anlam) benzerliği + aynı kategori küçük bonusu."""
    target_title = same_show(target)
    results: list[SimilarEvent] = []
    for eid, event in upcoming.items():
        if same_show(event) == target_title:  # aynı gösterinin başka seansı "benzer" sayılmaz
            continue
        co = counts.get(eid, 0) / max_count if max_count else 0.0
        content = max(0.0, sims.get(eid, 0.0))
        co_part, content_part = CO_LIKE_SHARE * co, CONTENT_SHARE * content
        bonus = SAME_CATEGORY_BONUS if event.category_id == target.category_id else 0.0
        reason = CF_REASON if co_part > 0 and co_part >= content_part else CONTENT_REASON
        results.append(SimilarEvent(event=event, score=round(co_part + content_part + bonus, 4), reason=reason))
    results.sort(key=lambda r: (-r.score, r.event.start_date))
    unique: list[SimilarEvent] = []
    seen: set[str] = set()
    for r in results:  # aynı gösterinin seanslarından yalnızca en iyisi
        key = same_show(r.event)
        if key not in seen:
            seen.add(key)
            unique.append(r)
    return unique[:limit]
