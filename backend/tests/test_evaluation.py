"""Öneri değerlendirmesi: ölçütler ve gizle-öner-ölç döngüsü (Seray)."""
import random

from sqlalchemy import func, select

from app.models import Favorite
from app.services.evaluation import evaluate, hit_at_k, holdout_split, precision_at_k, recall_at_k
from scripts.evaluate_recommender import build_synthetic, memory_session, run_all, to_markdown


def test_precision_recall_hit():
    recommended = [1, 2, 3, 4, 5]
    relevant = {2, 5, 9}
    assert precision_at_k(recommended, relevant, 5) == 2 / 5
    assert precision_at_k(recommended, relevant, 1) == 0
    assert recall_at_k(recommended, relevant, 5) == 2 / 3
    assert hit_at_k(recommended, relevant, 2) == 1.0
    assert hit_at_k(recommended, relevant, 1) == 0.0
    assert recall_at_k(recommended, set(), 5) == 0.0


def test_holdout_keeps_one_for_training():
    rng = random.Random(1)
    assert len(holdout_split([1, 2], 0.9, rng)) == 1
    assert len(holdout_split(list(range(10)), 0.3, rng)) == 3


def test_evaluate_restores_favorites():
    db = memory_session()
    build_synthetic(db, n_users=10, seed=3)
    before = db.scalar(select(func.count()).select_from(Favorite))

    result = evaluate(db, lambda db, user, k: [], ks=(5,))

    assert db.scalar(select(func.count()).select_from(Favorite)) == before
    assert result.users == 10
    assert result.precision[5] == 0.0


def test_personalized_beats_random_on_synthetic_data():
    db = memory_session()
    build_synthetic(db, n_users=40, seed=42)
    rows = run_all(db, seed=42)
    results = {name: r for name, r, _ in rows}
    spread = {name: s for name, _, s in rows}

    assert results["İçerik tabanlı"].recall[10] > results["Rastgele"].recall[10]
    assert results["Hibrit (içerik + iş birlikçi)"].recall[10] > results["Rastgele"].recall[10]
    # Canlı motor listeyi çeşitlendirir: saf puan sıralamasından daha çok kategori gösterir
    assert spread["Hibrit + yapay zeka + çeşitlilik (canlı motor)"] > spread["Hibrit + yapay zeka, çeşitlilik yok"]
    assert "| Hibrit (içerik + iş birlikçi) |" in to_markdown(rows)
