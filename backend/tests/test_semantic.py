"""Yapay zeka (anlam) katmanı testleri.

Testlerde dil modeli indirilmez: deterministik ve hızlı olsun diye TF-IDF yedeği
kullanılır. Model yolu aynı arayüzden geçer (EventIndex); burada ayrıca modelin
yüklenemediği durumda yedeğe düşüldüğü de test edilir.
"""
from datetime import datetime, timedelta

import pytest

from app.core.config import settings
from app.database import SessionLocal
from app.models import Category, Event
from app.services import embeddings


@pytest.fixture()
def semantic(monkeypatch):
    monkeypatch.setattr(settings, "embedding_backend", "tfidf")
    embeddings.reset_cache()
    yield
    embeddings.reset_cache()


@pytest.fixture()
def seed(client, semantic):
    db = SessionLocal()
    konser, tiyatro = Category(name="konser"), Category(name="tiyatro")
    db.add_all([konser, tiyatro])
    db.flush()
    now = datetime.now()
    ev = {
        "caz": Event(title="Caz Gecesi", description="Saksafon ve kontrbas ile doğaçlama caz akşamı",
                     category_id=konser.id, start_date=now + timedelta(days=2)),
        "caz2": Event(title="Swing Kulübü", description="Saksafon solo ve swing caz standartları",
                      category_id=konser.id, start_date=now + timedelta(days=12)),
        "rock": Event(title="Rock Festivali", description="Elektro gitar ve sert davul ritimleri",
                      category_id=konser.id, start_date=now + timedelta(days=3)),
        "caz_tekrar": Event(title="Caz Gecesi", description="Saksafon ve kontrbas ile doğaçlama caz akşamı",
                            category_id=konser.id, start_date=now + timedelta(days=9)),
        "komedi": Event(title="Güldür Bizi", description="Kahkaha dolu bir komedi oyunu",
                        category_id=tiyatro.id, start_date=now + timedelta(days=4)),
    }
    db.add_all(ev.values())
    db.commit()
    ids = {k: e.id for k, e in ev.items()}
    db.close()
    return ids


def auth(client, email="a@x.com"):
    res = client.post("/api/auth/register", json={"email": email, "password": "gizli1234", "name": "A"})
    return {"Authorization": f"Bearer {res.json()['data']['access_token']}"}


def test_off_backend_disables_index(client, monkeypatch):
    monkeypatch.setattr(settings, "embedding_backend", "off")
    embeddings.reset_cache()
    db = SessionLocal()
    try:
        assert embeddings.get_index(db) is None
    finally:
        db.close()


def test_tfidf_puts_same_style_closer(seed):
    db = SessionLocal()
    try:
        index = embeddings.get_index(db)
        sims = index.similarities(index.vector(seed["caz"]))
        assert sims[seed["caz2"]] > sims[seed["rock"]]
        assert sims[seed["caz2"]] > sims[seed["komedi"]]
    finally:
        db.close()


def test_model_failure_falls_back_to_tfidf(seed, monkeypatch):
    def broken():
        raise RuntimeError("model indirilemedi")

    monkeypatch.setattr(settings, "embedding_backend", "auto")
    monkeypatch.setattr(embeddings, "ModelEncoder", broken)
    embeddings.reset_cache()
    db = SessionLocal()
    try:
        assert embeddings.get_index(db).backend == "tfidf"
    finally:
        db.close()


def test_taste_profile_ranks_same_style_first_with_explanation(client, seed):
    h = auth(client)
    client.post(f"/api/users/me/favorites/{seed['caz']}", headers=h)
    data = client.get("/api/recommendations", headers=h).json()["data"]
    titles = [r["event"]["title"] for r in data]
    # Aynı kategorideki rock daha yakın tarihli olsa da tarzı benzeyen caz önce gelir
    assert titles.index("Swing Kulübü") < titles.index("Rock Festivali")
    top = data[0]
    assert top["event"]["title"] == "Swing Kulübü"
    assert top["reason"] == "Beğendiğin “Caz Gecesi” etkinliğine benziyor"


def test_other_session_of_liked_show_is_not_pushed_as_similar(client, seed):
    h = auth(client)
    client.post(f"/api/users/me/favorites/{seed['caz']}", headers=h)
    data = client.get("/api/recommendations", headers=h).json()["data"]
    repeat = [r for r in data if r["event"]["id"] == seed["caz_tekrar"]]
    assert not repeat or "benziyor" not in repeat[0]["reason"]


def test_dismiss_pulls_profile_away_from_that_style(client, seed):
    from app.models import User
    from app.services.recommender import taste_profile

    h = auth(client)
    client.post(f"/api/users/me/favorites/{seed['komedi']}", headers=h)
    client.post("/api/interactions", json={"event_id": seed["rock"], "type": "dismiss"}, headers=h)
    db = SessionLocal()
    try:
        index = embeddings.get_index(db)
        profile = taste_profile(db, db.query(User).one(), index)
        sims = index.similarities(profile.vector)
        assert sims[seed["rock"]] < 0 < sims[seed["komedi"]]
        assert seed["rock"] not in profile.liked
    finally:
        db.close()


def test_similar_events_use_content_similarity(client, seed):
    data = client.get(f"/api/events/{seed['caz']}/similar").json()["data"]
    titles = [r["event"]["title"] for r in data]
    assert titles[0] == "Swing Kulübü"
    assert data[0]["reason"] == "Konusu ve tarzı benziyor"
    assert "Caz Gecesi" not in titles  # aynı gösterinin başka seansı benzer sayılmaz


def test_search_finds_meaning_beyond_exact_words(client, seed):
    # "saksafonlu" kelimesi hiçbir metinde aynen geçmez; LIKE araması boş dönerdi
    res = client.get("/api/search", params={"q": "saksafonlu"}).json()
    titles = [e["title"] for e in res["data"]]
    assert res["meta"]["ranking"] == "semantic"
    assert "Swing Kulübü" in titles and "Caz Gecesi" in titles
    assert "Rock Festivali" not in titles


def test_search_keeps_exact_keyword_hits_on_top(client, seed):
    res = client.get("/api/search", params={"q": "Rock"}).json()
    assert res["data"][0]["title"] == "Rock Festivali"
