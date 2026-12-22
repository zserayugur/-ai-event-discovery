"""Etkinlik metinleri için anlam vektörleri (cümle gömmeleri) (Seray).

Projenin yapay zeka katmanı. Her etkinliğin başlığı, kategorisi, mekanı ve
açıklaması çok dilli bir dil modeliyle 384 boyutlu bir vektöre çevrilir.
Anlamca yakın metinlerin vektörleri de yakın olur: "Fındıkkıran balesi" ile
"Çaykovski'nin Noel klasiği" aynı kelimeyi paylaşmasa da benzer çıkar. Bu
vektörler üç yerde kullanılır:
  - Öneri motoru (recommender.py): kullanıcının beğendiği etkinliklerden bir
    "zevk profili" vektörü çıkarılır, adaylar bu profile benzerliğe göre puanlanır.
  - Benzer etkinlikler (similarity.py): içerik benzerliği, ortak beğeni sinyaline eklenir.
  - Doğal dil araması (search.py): sorgu da vektöre çevrilir, kelimesi geçmeyen
    ama anlamca uyan etkinlikler de bulunur ("romantik bir akşam" → klasik müzik).

Model: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 (50+ dil,
Türkçe dahil; ~220 MB, ilk kullanımda bir kez indirilir). PyTorch yerine
fastembed (ONNX) ile çalıştırılır: kurulumu hafif, CPU'da hızlıdır.

Yedek: model kurulamaz veya indirilemezse (internet yok, paket yok) TF-IDF
vektörlerine düşülür. TF-IDF anlam bilmez, yalnızca ortak kelimeleri (kaba
Türkçe kök: ilk 5 harf) yakalar; ama demo ve testler her durumda çalışır.

Ayar: .env'de EMBEDDING_BACKEND = auto (varsayılan: model, olmazsa TF-IDF)
| model | tfidf | off (anlam katmanı kapalı, eski davranış).

Etkinlik vektörleri bellekte tutulur ve model için diske de yazılır
(backend/.model_cache/), böylece uygulama her açıldığında yeniden hesaplanmaz;
yalnızca yeni veya metni değişen etkinlikler kodlanır.
"""
from __future__ import annotations

import hashlib
import logging
import math
import re
import threading
from collections import Counter
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.models import Event

try:  # numpy fastembed ile gelir; yoksa anlam katmanı kapanır
    import numpy as np
except ImportError:  # pragma: no cover
    np = None

log = logging.getLogger(__name__)

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CACHE_DIR = Path(__file__).resolve().parents[2] / ".model_cache"
DESCRIPTION_CHARS = 600   # açıklamanın ilk kısmı yeterli; model zaten ~128 kelimeden sonrasını kırpar

_lock = threading.RLock()
_encoder = None           # yüklenen model (veya yüklenemediyse False)
_index_cache: dict = {"key": None, "index": None}


# --- Metin hazırlama ---

def tr_lower(text: str) -> str:
    return text.replace("I", "ı").replace("İ", "i").lower()


def event_text(e: Event) -> str:
    parts = [e.title or ""]
    if e.category is not None:
        parts.append(e.category.name)
    if e.venue is not None:
        parts.append(e.venue.name)
    if e.description:
        parts.append(e.description[:DESCRIPTION_CHARS])
    return _clean(". ".join(p for p in parts if p))


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


# Tüm etkinlikler Ankara'da: şehir adı (ve "Ankara DT/DOB" gibi kurum ekleri) ayırt edici değil,
# ama başlıkta geçtiğinde benzerliği domine ediyordu ("Caz Gecesi: Ankara All Stars" → "Gişe - Ankara DT").
_CITY = re.compile(r"\b(?:ankara|ANKARA|Ankara)(?:['’]?[a-zçğıöşü]+)?(?:\s+(?:DT|DOB))?\b")


def event_head(e: Event) -> str:
    """Kimlik kısmı: başlık + kategori (etkinlik-etkinlik benzerliğinde açıklamayla eşit ağırlık)."""
    text = ". ".join(p for p in [e.title or "", e.category.name if e.category else ""] if p)
    return _clean(_CITY.sub(" ", text))


def event_body(e: Event) -> str:
    return _clean(_CITY.sub(" ", (e.description or e.title or "")[:DESCRIPTION_CHARS]))


def _normalize(m):
    norms = np.linalg.norm(m, axis=-1, keepdims=True)
    norms[norms == 0] = 1.0
    return m / norms


# --- Kodlayıcılar ---

class ModelEncoder:
    """Çok dilli cümle gömme modeli (fastembed/ONNX)."""

    name = "model"

    def __init__(self):
        from fastembed import TextEmbedding  # kurulu değilse ImportError → yedek

        CACHE_DIR.mkdir(exist_ok=True)
        self.model = TextEmbedding(MODEL_NAME, cache_dir=str(CACHE_DIR))
        self._vectors: dict[str, "np.ndarray"] = {}   # metin özeti -> vektör
        self._disk = CACHE_DIR / "event_vectors.npz"
        self._load_disk()

    def _load_disk(self):
        if self._disk.exists():
            try:
                data = np.load(self._disk)
                self._vectors = {k: data[k] for k in data.files}
            except Exception:  # bozuk önbellek: baştan hesaplanır
                self._vectors = {}

    def _save_disk(self):
        try:
            np.savez(self._disk, **self._vectors)
        except Exception as exc:  # pragma: no cover
            log.warning("Vektör önbelleği yazılamadı: %s", exc)

    def encode(self, texts: list[str]):
        return _normalize(np.array(list(self.model.embed(texts)), dtype=np.float32))

    def encode_corpus(self, texts: list[str]):
        keys = [hashlib.sha1(f"{MODEL_NAME}|{t}".encode()).hexdigest() for t in texts]
        missing = [(k, t) for k, t in zip(keys, texts) if k not in self._vectors]
        if missing:
            log.info("Anlam vektörleri hesaplanıyor: %d etkinlik", len(missing))
            vecs = self.encode([t for _, t in missing])
            for (k, _), v in zip(missing, vecs):
                self._vectors[k] = v
            self._save_disk()
        return np.stack([self._vectors[k] for k in keys]) if keys else np.zeros((0, 384), dtype=np.float32)


_WORD = re.compile(r"[0-9a-zçğıöşüâîû]+")
STEM_CHARS = 5  # Türkçe eklerin kaba kırpılması: "konseri", "konserler" → "konse"
_STOP = {"ve", "bir", "bu", "ile", "için", "da", "de", "the", "and", "en", "çok", "olan", "gibi", "her"}


def _tokens(text: str) -> list[str]:
    return [w[:STEM_CHARS] for w in _WORD.findall(tr_lower(text)) if len(w) > 1 and w not in _STOP]


class TfidfEncoder:
    """Yedek: kelime köklerinden TF-IDF. Sözlük etkinlik metinlerinden kurulur."""

    name = "tfidf"

    def __init__(self):
        self.vocab: dict[str, int] = {}
        self.idf = None

    def fit(self, texts: list[str]):
        docs = [set(_tokens(t)) for t in texts]
        df = Counter(tok for d in docs for tok in d)
        self.vocab = {tok: i for i, tok in enumerate(sorted(df))}
        n = max(1, len(texts))
        self.idf = np.array([math.log((1 + n) / (1 + df[t])) + 1 for t in sorted(df)], dtype=np.float32)

    def encode(self, texts: list[str]):
        m = np.zeros((len(texts), max(1, len(self.vocab))), dtype=np.float32)
        for row, text in enumerate(texts):
            for tok, c in Counter(_tokens(text)).items():
                col = self.vocab.get(tok)
                if col is not None:
                    m[row, col] = (1 + math.log(c)) * self.idf[col]
        return _normalize(m)

    def encode_corpus(self, texts: list[str]):
        self.fit(texts)
        return self.encode(texts)


def backend_name() -> str:
    return (settings.embedding_backend or "auto").strip().lower()


def _model_encoder():
    """Modeli bir kez yükler; olmazsa False döner (yedeğe düşülür)."""
    global _encoder
    with _lock:
        if _encoder is None:
            try:
                _encoder = ModelEncoder()
                log.info("Anlam modeli yüklendi: %s", MODEL_NAME)
            except Exception as exc:
                log.warning("Anlam modeli yüklenemedi, TF-IDF yedeğine geçiliyor: %s", exc)
                _encoder = False
        return _encoder


# --- Etkinlik dizini ---

class EventIndex:
    """Etkinlik id'leri ve normalize edilmiş vektörleri. Kosinüs benzerliği = iç çarpım."""

    def __init__(self, encoder, ids: list[int], query_matrix, item_matrix):
        self.encoder = encoder
        self.backend = encoder.name
        self.ids = ids
        # Sorgular (kısa serbest metin) ham uzayda tüm metin vektörleriyle karşılaştırılır.
        self.raw = query_matrix
        # Etkinlik-etkinlik karşılaştırmaları için merkezleme: cümle gömmelerinde tüm vektörler
        # ortak bir yöne kayar ("hubness"), kısa metinli bazı etkinlikler herkese benzer çıkar.
        # Ortalama vektör çıkarılınca benzerlikler ayrışır.
        if encoder.name == "model" and len(ids) > 1:
            self.matrix = _normalize(item_matrix - item_matrix.mean(axis=0))
        else:
            self.matrix = item_matrix
        self.pos = {eid: i for i, eid in enumerate(ids)}

    def __contains__(self, event_id: int) -> bool:
        return event_id in self.pos

    def vector(self, event_id: int):
        i = self.pos.get(event_id)
        return None if i is None else self.matrix[i]

    def similarities(self, vec) -> dict[int, float]:
        """Etkinlik id -> vec (bir etkinlik vektörü veya profil) ile kosinüs benzerliği (-1..1)."""
        if vec is None or not self.ids:
            return {}
        sims = self.matrix @ vec
        return {eid: float(s) for eid, s in zip(self.ids, sims)}

    def query_similarities(self, text: str) -> dict[int, float]:
        """Etkinlik id -> serbest metin sorgusuyla kosinüs benzerliği (-1..1)."""
        if not self.ids:
            return {}
        sims = self.raw @ self.encoder.encode([text])[0]
        return {eid: float(s) for eid, s in zip(self.ids, sims)}

    def profile(self, weights: dict[int, float]):
        """Ağırlıklı etkinlik vektörlerinin toplamı (normalize). Hiç vektör yoksa None."""
        vec = np.zeros(self.matrix.shape[1], dtype=np.float32)
        used = False
        for eid, w in weights.items():
            v = self.vector(eid)
            if v is not None and w:
                vec += w * v
                used = True
        norm = float(np.linalg.norm(vec))
        return vec / norm if used and norm > 0 else None


def _encode_events(encoder, events: list[Event], full: list[str]):
    """İki vektör kümesi döner.

    - Sorgu için: tüm metnin (başlık + kategori + mekan + açıklama) vektörü.
    - Etkinlik-etkinlik için: başlık/kategori vektörü ile açıklama vektörünün ortalaması.
      Uzun açıklamalar (ör. opera librettoları) tek vektörde başlığı bastırıyordu; ikiye
      ayırınca "Hamlet → Lady Macbeth", "stand-up → stand-up" gibi komşuluklar belirginleşti.
    TF-IDF yedeğinde ikisi aynı matristir.
    """
    query_m = encoder.encode_corpus(full)
    if encoder.name != "model":
        return query_m, query_m
    heads = encoder.encode_corpus([event_head(e) for e in events])
    bodies = encoder.encode_corpus([event_body(e) for e in events])
    return query_m, _normalize(heads + bodies)


def get_index(db: Session) -> EventIndex | None:
    """Tüm etkinliklerin vektör dizini. Anlam katmanı kapalıysa veya kurulamıyorsa None.

    Etkinlik listesi veya metinleri değişmedikçe aynı dizin yeniden kullanılır.
    """
    backend = backend_name()
    if backend == "off" or np is None:
        return None

    stamp = db.execute(select(Event.id, Event.updated_at).order_by(Event.id)).all()
    key = (backend, tuple(stamp))
    with _lock:
        if _index_cache["key"] == key:
            return _index_cache["index"]

        events = db.scalars(
            select(Event).options(selectinload(Event.category), selectinload(Event.venue)).order_by(Event.id)
        ).all()
        if not events:
            return None
        full = [event_text(e) for e in events]

        encoder = _model_encoder() if backend in ("auto", "model") else False
        if not encoder:
            encoder = TfidfEncoder()
        try:
            query_m, item_m = _encode_events(encoder, events, full)
        except Exception as exc:  # model çalışırken hata: yedeğe düş
            log.warning("Anlam vektörleri hesaplanamadı, TF-IDF kullanılıyor: %s", exc)
            encoder = TfidfEncoder()
            query_m, item_m = _encode_events(encoder, events, full)

        index = EventIndex(encoder, [e.id for e in events], query_m, item_m)
        _index_cache.update(key=key, index=index)
        return index


def reset_cache() -> None:
    """Testler ve ayar değişikliği için: dizini (ve yüklü modeli) unut."""
    global _encoder
    with _lock:
        _index_cache.update(key=None, index=None)
        _encoder = None


def warm_up() -> None:
    """Uygulama açılışında arka planda çağrılır: model ve vektörler ilk istekten önce hazır olur."""
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        index = get_index(db)
        if index is not None:
            log.info("Anlam dizini hazır: %d etkinlik (%s)", len(index.ids), index.backend)
            from app.services.ai_tags import tag_all_events  # döngüsel içe aktarmayı önlemek için burada

            log.info("Akıllı etiketler güncellendi: %d etkinlik", tag_all_events(db))
    except Exception as exc:  # pragma: no cover
        log.warning("Anlam dizini hazırlanamadı: %s", exc)
    finally:
        db.close()
