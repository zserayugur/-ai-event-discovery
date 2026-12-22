"""Var olan veritabanına sonradan eklenen sütunları ekler.

Base.metadata.create_all() sadece eksik TABLOLARI oluşturur; var olan bir tabloya
yeni sütun eklemez. Alembic kurulana kadar küçük eklemeler burada yapılır.
İşlem tekrar çalıştırılabilir: sütun zaten varsa hiçbir şey yapmaz, veri silinmez.
"""
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

# (tablo, sütun, ALTER TABLE ... ADD COLUMN sonrası tanım)
ADDED_COLUMNS = [
    ("users", "is_admin", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("events", "sold_out", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("events", "rating", "FLOAT"),
    ("events", "rating_count", "INTEGER"),
    ("events", "total_seats", "INTEGER"),
    ("events", "available_seats", "INTEGER"),
    ("events", "min_age", "INTEGER"),
    ("events", "max_age", "INTEGER"),
]


def upgrade_schema(engine: Engine) -> list[str]:
    """Eksik sütunları ekler, eklenenlerin listesini döndürür."""
    inspector = inspect(engine)
    added = []
    with engine.begin() as conn:
        for table, column, ddl in ADDED_COLUMNS:
            if not inspector.has_table(table):
                continue
            existing = {c["name"] for c in inspector.get_columns(table)}
            if column not in existing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
                added.append(f"{table}.{column}")
    return added
