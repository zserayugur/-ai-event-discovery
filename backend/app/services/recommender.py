"""Öneri motoru (Seray).

İçerik tabanlı ilk sürüm. Kullanıcının kategori tercihi şu sinyallerden hesaplanır:
  - Seçtiği ilgi alanları (interests.weight)
  - Favorilediği, puanladığı, tıkladığı etkinliklerin kategorileri
Yaklaşan etkinlikler bu tercih + yakınlık + popülerlik ile puanlanır.
Bunlara ek olarak iş birlikçi filtreleme (app/services/collaborative.py) ile
"senin gibi zevkleri olan kullanıcıların beğendikleri" sinyali eklenir.

Yapay zeka katmanı (app/services/embeddings.py): etkinlik metinleri çok dilli bir
dil modeliyle anlam vektörlerine çevrilir. Kullanıcının beğendiği / puanladığı /
tıkladığı etkinliklerin vektörlerinden ağırlıklı bir "zevk profili" çıkarılır;
her aday etkinlik bu profile anlamca benzerliğiyle puanlanır. Böylece kategori
etiketinin göremediği tarz (caz mı rock mı, komedi mi dram mı) yakalanır ve
öneri gerekçesi somutlaşır: "Beğendiğin “X” etkinliğine benziyor".

Cold start:
  - Hiç sinyali olmayan / giriş yapmamış kullanıcı: popüler ve yakın tarihli etkinlikler.
  - Sadece ilgi alanı seçmiş yeni kullanıcı: iş birlikçi sinyal henüz olmadığı için
    içerik tabanlı puan (kategori tercihi) kullanılır.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.timeutil import now_local
from app.models import Category, Event, Favorite, Interaction, Interest, Rating, User
from app.services.collaborative import collaborative_scores
from app.services.embeddings import EventIndex, get_index, tr_lower

# Sinyal ağırlıkları: bir kategoriye olan ilgiye ne kadar katkı yaptıkları
INTEREST_WEIGHT = 3.0
FAVORITE_WEIGHT = 2.0
RATING_WEIGHT = 0.8          # (puan - 3) ile çarpılır: 5 -> +1.6, 1 -> -1.6
INTERACTION_WEIGHTS = {"view": 0.1, "click": 0.3, "ticket_click": 1.0, "dismiss": -0.5}

# Etkinlik puanındaki payları (iş birlikçi sinyal yokken)
PREFERENCE_SHARE = 0.7
RECENCY_SHARE = 0.2
POPULARITY_SHARE = 0.1

# İş birlikçi sinyal varken paylar (toplam 1)
HYBRID_SHARES = {"preference": 0.45, "collaborative": 0.3, "recency": 0.15, "popularity": 0.1}

# Anlam sinyali (zevk profili) varken paylar (toplam 1)
SEMANTIC_SHARES = {"preference": 0.3, "semantic": 0.45, "recency": 0.15, "popularity": 0.1}
SEMANTIC_HYBRID_SHARES = {
    "preference": 0.25, "semantic": 0.35, "collaborative": 0.25, "recency": 0.1, "popularity": 0.05,
}

CF_REASON = "Benzer zevkteki kullanıcılar beğendi"
SEMANTIC_REASON = "Zevkine uygun içerik"

# Çeşitlilik: kalibre edilmiş liste (Steck, "Calibrated Recommendations", RecSys 2018).
# Saf puan sıralamasında en güçlü ilgi (ör. konser) listenin tamamını kaplıyordu. Liste artık
# kullanıcının kategori ilgilerinin oranlarını yansıtır: konser %55, tiyatro %35 ilgisi olan
# birine 20 önerinin ~10'u konser, ~6'sı tiyatro olur. EXPLORATION payı, hiç ilgi göstermediği
# kategorilerden de birkaç keşif önerisine yer açar (her kategoriden en iyisi). Kota içinde sıralama puana göredir; aynı
# kategoriden art arda gelmesin diye her seçilen için puan CATEGORY_DECAY ile çarpılır ve
# seçilenlere anlamca çok benzeyen adaydan MMR_PENALTY * benzerlik düşülür (MMR).
EXPLORATION = 0.1            # 20 önerinin 2'si keşif
CATEGORY_DECAY = 0.85
MMR_PENALTY = 0.1
RECENCY_HORIZON_DAYS = 30


@dataclass
class Recommendation:
    event: Event
    score: float
    reason: str


def category_preferences(db: Session, user: User) -> dict[int, float]:
    prefs: dict[int, float] = defaultdict(float)

    for i in db.scalars(select(Interest).where(Interest.user_id == user.id)):
        prefs[i.category_id] += INTEREST_WEIGHT * i.weight

    fav_rows = db.execute(
        select(Event.category_id).join(Favorite, Favorite.event_id == Event.id).where(Favorite.user_id == user.id)
    )
    for (cid,) in fav_rows:
        prefs[cid] += FAVORITE_WEIGHT

    rating_rows = db.execute(
        select(Event.category_id, Rating.rating).join(Rating, Rating.event_id == Event.id).where(Rating.user_id == user.id)
    )
    for cid, r in rating_rows:
        prefs[cid] += RATING_WEIGHT * (r - 3)

    inter_rows = db.execute(
        select(Event.category_id, Interaction.type)
        .join(Interaction, Interaction.event_id == Event.id)
        .where(Interaction.user_id == user.id)
    )
    for cid, t in inter_rows:
        prefs[cid] += INTERACTION_WEIGHTS.get(t, 0)

    return {cid: v for cid, v in prefs.items() if v > 0}


def _event_signal_weights(db: Session, user: User) -> dict[int, float]:
    """Etkinlik -> kullanıcının ona olan ilgisi (favori, puan, tıklama; negatif olabilir)."""
    weights: dict[int, float] = defaultdict(float)
    for (eid,) in db.execute(select(Favorite.event_id).where(Favorite.user_id == user.id)):
        weights[eid] += FAVORITE_WEIGHT
    for eid, r in db.execute(select(Rating.event_id, Rating.rating).where(Rating.user_id == user.id)):
        weights[eid] += RATING_WEIGHT * (r - 3)
    for eid, t in db.execute(select(Interaction.event_id, Interaction.type).where(Interaction.user_id == user.id)):
        weights[eid] += INTERACTION_WEIGHTS.get(t, 0)
    return {eid: w for eid, w in weights.items() if w != 0}


def _show(title: str | None) -> str:
    return " ".join(tr_lower(title or "").split())


@dataclass
class TasteProfile:
    """Kullanıcının anlam uzayındaki zevk profili."""

    vector: object                         # normalize vektör
    liked: dict[int, float]                # olumlu sinyal verilen etkinlikler (gerekçe için)


def taste_profile(db: Session, user: User, index: EventIndex) -> TasteProfile | None:
    """Beğenilen etkinliklerin anlam vektörlerinin sinyal ağırlıklı toplamı.

    'İlgilenmiyorum' ve düşük puan negatif ağırlıkla girer: o tarzdan uzaklaştırır.
    Yalnızca ilgi alanı seçmiş (hiç etkileşimi olmayan) kullanıcıda profil yoktur;
    o durumda kategori tercihi ve cold start mantığı yeterlidir.
    """
    weights = _event_signal_weights(db, user)
    vec = index.profile(weights)
    if vec is None:
        return None
    return TasteProfile(vector=vec, liked={e: w for e, w in weights.items() if w > 0 and e in index})


def _closest_liked(index: EventIndex, profile: TasteProfile, event_id: int, titles: dict[int, str]) -> str | None:
    """Adaya en çok benzeyen, kullanıcının beğendiği etkinliğin adı (öneri gerekçesi)."""
    v = index.vector(event_id)
    if v is None or not profile.liked:
        return None
    best = max(profile.liked, key=lambda eid: float(index.vector(eid) @ v))
    return titles.get(best)


def _popularity(db: Session, event_ids: list[int]) -> dict[int, int]:
    if not event_ids:
        return {}
    rows = db.execute(
        select(Favorite.event_id, func.count()).where(Favorite.event_id.in_(event_ids)).group_by(Favorite.event_id)
    )
    return dict(rows.all())


def _excluded_event_ids(db: Session, user: User | None) -> set[int]:
    """Kullanıcının zaten favorilediği veya 'ilgilenmiyorum' dediği etkinlikler önerilmez."""
    if user is None:
        return set()
    favs = set(db.scalars(select(Favorite.event_id).where(Favorite.user_id == user.id)))
    dismissed = set(
        db.scalars(select(Interaction.event_id).where(Interaction.user_id == user.id, Interaction.type == "dismiss"))
    )
    return favs | dismissed


def _reason(
    e: Event,
    parts: dict[str, float],
    pref: float,
    pop: float,
    index: EventIndex,
    profile: TasteProfile,
    liked_titles: dict[int, str],
) -> str:
    """En büyük katkıyı yapan sinyale göre öneri gerekçesi."""
    top = max(parts, key=parts.get)
    if parts[top] > 0:
        if top == "semantic":
            title = _closest_liked(index, profile, e.id, liked_titles)
            return f"Beğendiğin “{title}” etkinliğine benziyor" if title else SEMANTIC_REASON
        if top == "collaborative":
            return CF_REASON
        return f"{e.category.name.capitalize()} ilgin nedeniyle"
    return "Şu sıralar popüler" if pop > 0 else "Yakında gerçekleşecek"


def recommend(
    db: Session,
    user: User | None,
    limit: int = 20,
    use_collaborative: bool = True,
    use_semantic: bool = True,
    diversify: bool = True,
) -> list[Recommendation]:
    """Kullanıcıya önerilecek yaklaşan etkinlikler.

    use_collaborative / use_semantic = False sadece değerlendirme (scripts/evaluate_recommender.py)
    içindir: motoru bazı sinyaller kapalı çalıştırıp eski ve yeni sürümleri karşılaştırmayı sağlar.
    """
    now = now_local()
    excluded = _excluded_event_ids(db, user)
    candidates = [
        e
        for e in db.scalars(select(Event).where(Event.start_date >= now).order_by(Event.start_date))
        if e.id not in excluded and e.start_date >= now
    ]
    if not candidates:
        return []

    prefs = category_preferences(db, user) if user else {}
    max_pref = max(prefs.values(), default=0)
    popularity = _popularity(db, [e.id for e in candidates])
    max_pop = max(popularity.values(), default=0)
    cf = collaborative_scores(db, user) if use_collaborative else {}
    cf_active = any(e.id in cf for e in candidates)

    # Yapay zeka sinyali: zevk profiline anlamca benzerlik (0..1'e ölçeklenir)
    index = get_index(db) if (user and use_semantic) else None
    profile = taste_profile(db, user, index) if index else None
    semantic: dict[int, float] = {}
    if profile is not None:
        sims = index.similarities(profile.vector)
        liked_titles = (
            dict(db.execute(select(Event.id, Event.title).where(Event.id.in_(profile.liked))).all())
            if profile.liked else {}
        )
        # Beğendiği gösterinin başka bir seansı "benzer içerik" diye öne çıkmasın
        liked_shows = {_show(t) for t in liked_titles.values()}
        raw = {
            e.id: 0.0 if _show(e.title) in liked_shows else max(0.0, sims.get(e.id, 0.0))
            for e in candidates
        }
        top = max(raw.values(), default=0.0)
        semantic = {eid: v / top for eid, v in raw.items()} if top else {}
    else:
        liked_titles = {}
    sem_active = bool(semantic)

    results = []
    for e in candidates:
        days_left = (e.start_date - now).total_seconds() / 86400
        recency = max(0.0, 1 - days_left / RECENCY_HORIZON_DAYS)
        pop = popularity.get(e.id, 0) / max_pop if max_pop else 0.0
        pref = prefs.get(e.category_id, 0) / max_pref if max_pref else 0.0
        collab = cf.get(e.id, 0.0)
        sem = semantic.get(e.id, 0.0)

        if sem_active:  # yapay zeka: anlam profili (+ varsa iş birlikçi)
            w = SEMANTIC_HYBRID_SHARES if cf_active else SEMANTIC_SHARES
            parts = {
                "preference": w["preference"] * pref,
                "semantic": w["semantic"] * sem,
                "collaborative": w.get("collaborative", 0.0) * collab,
            }
            score = sum(parts.values()) + w["recency"] * recency + w["popularity"] * pop
            reason = _reason(e, parts, pref, pop, index, profile, liked_titles)
        elif cf_active:  # hibrit: içerik + iş birlikçi
            w = HYBRID_SHARES
            pref_part = w["preference"] * pref
            cf_part = w["collaborative"] * collab
            score = pref_part + cf_part + w["recency"] * recency + w["popularity"] * pop
            if cf_part > 0 and cf_part >= pref_part:
                reason = CF_REASON
            elif pref > 0:
                reason = f"{e.category.name.capitalize()} ilgin nedeniyle"
            elif pop > 0:
                reason = "Şu sıralar popüler"
            else:
                reason = "Yakında gerçekleşecek"
        elif max_pref:  # kişiselleştirilmiş (içerik tabanlı)
            score = PREFERENCE_SHARE * pref + RECENCY_SHARE * recency + POPULARITY_SHARE * pop
            if pref > 0:
                reason = f"{e.category.name.capitalize()} ilgin nedeniyle"
            elif pop > 0:
                reason = "Şu sıralar popüler"
            else:
                reason = "Yakında gerçekleşecek"
        else:  # cold start
            score = 0.6 * pop + 0.4 * recency
            reason = "Şu sıralar popüler" if pop > 0 else "Yakında gerçekleşecek"

        results.append(Recommendation(event=e, score=round(score, 4), reason=reason))

    results.sort(key=lambda r: (-r.score, r.event.start_date))
    if sem_active:  # aynı gösterinin seanslarından yalnızca en iyisi listelenir
        seen: set[str] = set()
        results = [r for r in results if not (_show(r.event.title) in seen or seen.add(_show(r.event.title)))]
    if diversify and (sem_active or cf_active or max_pref):
        names = dict(db.execute(select(Category.id, Category.name)).all())
        return _diversify(results, limit, prefs, names, index if sem_active else None)
    return results[:limit]


def _category_targets(
    prefs: dict[int, float], categories: dict[int, str], all_names: dict[int, str]
) -> dict[int, float]:
    """Kategori -> listede olması gereken pay (toplam 1). categories: adaylarda bulunan kategoriler.

    Yaklaşan etkinliği olmayan bir kategoriye olan ilgi, adı onu içeren kategoriye aktarılır
    (ör. "sergi" ilgi alanı → "Müze / Sergi" etkinlikleri); hiçbirine uymuyorsa yok sayılır.
    """
    weights: dict[int, float] = defaultdict(float)
    lowered = {cid: tr_lower(name) for cid, name in categories.items()}
    for cid, w in prefs.items():
        if cid in categories:
            weights[cid] += w
            continue
        name = tr_lower(all_names.get(cid, ""))
        match = next((c for c, n in lowered.items() if name and (name in n or n in name)), None)
        if match is not None:
            weights[match] += w
    total = sum(weights.values())
    if not total:
        return {cid: 1 / len(categories) for cid in categories}
    return {cid: w / total for cid, w in weights.items()}


def _diversify(
    results: list[Recommendation],
    limit: int,
    prefs: dict[int, float],
    all_names: dict[int, str],
    index: EventIndex | None,
) -> list[Recommendation]:
    """Kategori oranları kalibre edilmiş, kendi içinde tekrar etmeyen bir liste seçer."""
    if not results:
        return []
    categories = {r.event.category_id: r.event.category.name for r in results}
    targets = _category_targets(prefs, categories, all_names)
    explore_slots = round(EXPLORATION * limit) if len(targets) < len(categories) else 0
    main_slots = limit - explore_slots
    quota = {cid: round(t * main_slots) for cid, t in targets.items()}

    # 1) Bileşim: keşif yerleri ilgi gösterilmemiş kategorilerin en iyilerine (her kategoriden bir),
    #    kalan yerler ilgi oranlarına göre; kota dolmazsa boşluklar en yüksek puanlılarla doldurulur
    picked: list[Recommendation] = []
    count: dict[int, int] = defaultdict(int)
    for r in results:
        if len(picked) >= explore_slots:
            break
        if r.event.category_id not in targets and not count[r.event.category_id]:
            picked.append(r)
            count[r.event.category_id] += 1
    for r in results:
        if len(picked) >= limit:
            break
        if r.event.category_id in quota and count[r.event.category_id] < quota[r.event.category_id]:
            picked.append(r)
            count[r.event.category_id] += 1
    if len(picked) < limit:
        taken = {r.event.id for r in picked}
        picked += [r for r in results if r.event.id not in taken][: limit - len(picked)]

    # 2) Sıra: puan, aynı kategoriden ve anlamca benzer art arda gelişlerle cezalandırılır
    vecs = {r.event.id: index.vector(r.event.id) for r in picked} if index else {}
    max_sim = {r.event.id: 0.0 for r in picked}
    shown: dict[int, int] = defaultdict(int)
    ordered: list[Recommendation] = []
    pool = list(picked)
    while pool:
        best = max(
            pool,
            key=lambda r: r.score * CATEGORY_DECAY ** shown[r.event.category_id] - MMR_PENALTY * max_sim[r.event.id],
        )
        pool.remove(best)
        ordered.append(best)
        shown[best.event.category_id] += 1
        v = vecs.get(best.event.id)
        if v is not None:
            for r in pool:
                w = vecs.get(r.event.id)
                if w is not None:
                    max_sim[r.event.id] = max(max_sim[r.event.id], float(w @ v))
    return ordered
