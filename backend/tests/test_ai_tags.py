"""Akıllı etiketler ve sorgu → etiket eşlemesi (app/services/ai_tags.py)."""
from datetime import timedelta

import pytest

from app.core.config import settings
from app.core.timeutil import now_local
from app.database import SessionLocal
from app.models import Category, Event
from app.services import embeddings
from app.services.ai_tags import query_tags, tag_all_events


def test_query_words_map_to_tags():
    assert {"Çocuk", "Aile"} <= set(query_tags("çocuk etkinlikleri"))
    assert {"Çocuk", "Aile"} <= set(query_tags("Çocuklarla hafta sonu"))
    assert "Romantik" in query_tags("sevgilimle gidebileceğim bir şey")
    assert "Stand-up" in query_tags("gülmek istiyorum")
    assert query_tags("bu hafta sonu ucuz") == []


@pytest.fixture()
def seed(client):
    db = SessionLocal()
    cat = Category(name="Tiyatro")
    db.add(cat)
    db.flush()
    now = now_local()
    ev = {
        "cocuk": Event(title="Orman Macerası", description="Çocuklar için kuklalı bir oyun",
                       category_id=cat.id, start_date=now + timedelta(days=3)),
        "ask": Event(title="Vadideki Zambak", description="Yasak bir aşkın hikayesi",
                     category_id=cat.id, start_date=now + timedelta(days=4)),
        "dram": Event(title="Savaş Yılları", description="Ağır bir savaş dramı",
                      category_id=cat.id, start_date=now + timedelta(days=2)),
    }
    db.add_all(ev.values())
    db.commit()
    tag_all_events(db)
    ids = {k: e.id for k, e in ev.items()}
    db.close()
    return ids


def test_backfill_adds_keyword_and_lexicon_tags(client, seed):
    db = SessionLocal()
    try:
        assert "Çocuk" in {t.name for t in db.get(Event, seed["cocuk"]).tags}
        assert "Romantik" in {t.name for t in db.get(Event, seed["ask"]).tags}
        assert "Romantik" not in {t.name for t in db.get(Event, seed["dram"]).tags}
        assert tag_all_events(db) == 0  # tekrar çalıştırmak bir şey değiştirmez
    finally:
        db.close()


def test_keyword_search_finds_tagged_events_without_the_exact_word(client, seed):
    # "çocuk etkinlikleri" hiçbir metinde aynen geçmez; etiket sayesinde bulunur
    titles = [e["title"] for e in client.get("/api/search", params={"q": "çocuk etkinlikleri"}).json()["data"]]
    assert titles == ["Orman Macerası"]
    titles = [e["title"] for e in client.get("/api/search", params={"q": "romantik"}).json()["data"]]
    assert titles == ["Vadideki Zambak"]


def test_semantic_search_puts_tagged_events_first(client, seed, monkeypatch):
    monkeypatch.setattr(settings, "embedding_backend", "tfidf")
    embeddings.reset_cache()
    try:
        res = client.get("/api/search", params={"q": "sevgilimle gidebileceğim bir şey"}).json()
        assert res["meta"]["ranking"] == "semantic"
        assert res["data"][0]["title"] == "Vadideki Zambak"
    finally:
        embeddings.reset_cache()


def test_age_range_is_parsed_from_description():
    from app.services.ai_tags import parse_age_range, query_age, source_tags

    assert parse_age_range("Yaş Sınırı: 13+") == (13, None)
    assert parse_age_range("Aile Atölyesi (4-6 Yaş)") == (4, 6)
    assert parse_age_range("12 yaş ve üzeri izleyebilir") == (12, None)
    assert parse_age_range("Mum atölyesi, 50+ renk") == (None, None)
    assert query_age("5 yaşındaki çocuğum için") == 5
    assert source_tags("https://www.biletix.com/etkinlik/52S36/TURKIYE/tr/family-cizmeli-kedi-01-02-2027-ankara") == [
        "Aile", "Çocuk"
    ]


def test_age_query_filters_out_events_for_other_ages(client):
    db = SessionLocal()
    cat = Category(name="Diğer")
    db.add(cat)
    db.flush()
    now = now_local()
    db.add_all([
        Event(title="Minikler Atölyesi", description="(4-6 Yaş) boyama", category_id=cat.id,
              start_date=now + timedelta(days=1)),
        Event(title="Gençler Atölyesi", description="(8-12 Yaş) robotik", category_id=cat.id,
              start_date=now + timedelta(days=2)),
        Event(title="Oyuncak Müzesi", description="Çocuklar için müze gezisi", category_id=cat.id,
              start_date=now + timedelta(days=3)),
    ])
    db.commit()
    tag_all_events(db)
    db.close()

    titles = [e["title"] for e in client.get("/api/search", params={"q": "5 yaşındaki çocuğum için"}).json()["data"]]
    assert "Gençler Atölyesi" not in titles          # yaş aralığı uymuyor
    assert titles[0] == "Minikler Atölyesi"          # aralığı uyan en üstte
    assert "Oyuncak Müzesi" in titles                # yaş bilgisi yok ama çocuk etiketi var
