"""Aynı kategorinin büyük/küçük harf farkıyla oluşmuş kopyalarını birleştirir.

Demo verisi (scripts/seed_demo.py) kategorileri küçük harfle ("konser"),
scraper'lar büyük harfle ("Konser") eklediği için veritabanında aynı kategori
iki kez oluşmuştu: listede, takvimde ve ilgi alanı ekranında çift görünüyor,
arama da yalnızca birindeki etkinlikleri buluyordu.

Uygulama açılırken çalışır (app/main.py). Tekrar çalıştırılabilir: kopya yoksa
hiçbir şey yapmaz. Etkinlikler ve ilgi alanları tutulan kategoriye taşınır,
hiçbir etkinlik silinmez.
"""
from collections import defaultdict

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from app.database import normalize_turkish


def category_key(name: str | None) -> str:
    return normalize_turkish(" ".join((name or "").split())) or ""


def merge_duplicate_categories(engine: Engine) -> list[str]:
    """Kopyaları birleştirir; "kopya -> tutulan" açıklamalarının listesini döner."""
    if not inspect(engine).has_table("categories"):
        return []

    merged = []
    with engine.begin() as conn:
        rows = conn.execute(
            text(
                "SELECT c.id, c.name, COUNT(e.id) FROM categories c "
                "LEFT JOIN events e ON e.category_id = c.id GROUP BY c.id, c.name"
            )
        ).all()

        groups = defaultdict(list)
        for cid, name, count in rows:
            groups[category_key(name)].append((cid, name, count))

        for group in groups.values():
            if len(group) < 2:
                continue
            # En çok etkinliği olan tutulur; eşitlikte büyük harfle yazılmış ad, sonra küçük id.
            keep_id, keep_name, _ = max(group, key=lambda g: (g[2], g[1] != g[1].lower(), -g[0]))
            for cid, name, _ in group:
                if cid == keep_id:
                    continue
                conn.execute(
                    text("UPDATE events SET category_id = :keep WHERE category_id = :dup"),
                    {"keep": keep_id, "dup": cid},
                )
                _move_interests(conn, cid, keep_id)
                conn.execute(text("DELETE FROM categories WHERE id = :dup"), {"dup": cid})
                merged.append(f"{name} -> {keep_name}")
    return merged


def _move_interests(conn, dup_id: int, keep_id: int) -> None:
    """İlgi alanını tutulan kategoriye taşır; kullanıcı ikisini de seçtiyse yüksek ağırlık kalır."""
    if not inspect(conn).has_table("interests"):
        return
    kept = dict(
        conn.execute(text("SELECT user_id, weight FROM interests WHERE category_id = :keep"), {"keep": keep_id}).all()
    )
    dups = conn.execute(text("SELECT user_id, weight FROM interests WHERE category_id = :dup"), {"dup": dup_id}).all()
    for user_id, weight in dups:
        if user_id in kept:
            conn.execute(
                text("UPDATE interests SET weight = :w WHERE user_id = :u AND category_id = :keep"),
                {"w": max(weight, kept[user_id]), "u": user_id, "keep": keep_id},
            )
            conn.execute(
                text("DELETE FROM interests WHERE user_id = :u AND category_id = :dup"),
                {"u": user_id, "dup": dup_id},
            )
        else:
            conn.execute(
                text("UPDATE interests SET category_id = :keep WHERE user_id = :u AND category_id = :dup"),
                {"keep": keep_id, "u": user_id, "dup": dup_id},
            )
