
import unicodedata
from sqlalchemy import create_engine
from sqlalchemy import event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings


def normalize_turkish(value):
    if value is None:
        return None

    value = unicodedata.normalize("NFC", value)
    value = value.replace("I", "ı").replace("İ", "i").casefold()

    # Remove redundant combining dots after lowercase i.
    value = value.replace("i̇", "i")

    return unicodedata.normalize("NFC", value)


connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)


if settings.database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

        dbapi_connection.create_function(
            "normalize_turkish",
            1,
            normalize_turkish,
            deterministic=True
        )


SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
