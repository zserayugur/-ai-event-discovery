

from sqlalchemy import create_engine, inspect, text
from app.core.schema_upgrade import upgrade_schema


def test_seat_schema_upgrade_preserves_existing_events():
    engine = create_engine("sqlite:///:memory:")

    try:
        with engine.begin() as conn:
            conn.execute(text("""
                CREATE TABLE events (
                    id INTEGER PRIMARY KEY,
                    title TEXT,
                    sold_out BOOLEAN DEFAULT 0,
                    rating FLOAT,
                    rating_count INTEGER
                )
            """))

            conn.execute(text("""
                INSERT INTO events (id, title)
                VALUES (1, 'Existing event')
            """))

        assert upgrade_schema(engine) == [
            "events.total_seats",
            "events.available_seats",
            "events.min_age",
            "events.max_age",
        ]

        columns = {
            c["name"]: c
            for c in inspect(engine).get_columns("events")
        }

        assert columns["total_seats"]["nullable"]
        assert columns["available_seats"]["nullable"]

        with engine.connect() as conn:
            row = conn.execute(text("""
                SELECT id, title, total_seats, available_seats
                FROM events
            """)).one()

        assert tuple(row) == (1, "Existing event", None, None)
        assert upgrade_schema(engine) == []

    finally:
        engine.dispose()
