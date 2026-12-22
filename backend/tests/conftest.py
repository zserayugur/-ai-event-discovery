import os

from sqlalchemy.engine import make_url


def configure_test_database():
    database_url = os.environ.get(
        "TEST_DATABASE_URL",
        "sqlite:///./test.db",
    )

    url = make_url(database_url)
    backend = url.get_backend_name()

    if backend == "postgresql":
        if (
            url.database != "event_discovery_test"
            or url.host not in {"localhost", "127.0.0.1", "::1"}
            or url.port != 5432
            or bool(url.query)
            or url.drivername not in {
                "postgresql",
                "postgresql+psycopg2",
            }
        ):
            raise RuntimeError(
                "PostgreSQL tests require the isolated local "
                "event_discovery_test database."
            )

    elif backend == "sqlite":
        if database_url != "sqlite:///./test.db":
            raise RuntimeError(
                "Unexpected SQLite test database."
            )

    else:
        raise RuntimeError(
            "Unsupported test database backend."
        )

    os.environ["DATABASE_URL"] = database_url


configure_test_database()
# Testler varsayılan olarak anlam katmanı kapalı çalışır.
# Anlam katmanını deneyen testler bunu kendi içinde açar.
os.environ["EMBEDDING_BACKEND"] = "off"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
