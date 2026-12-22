import os

os.environ["DATABASE_URL"] = "sqlite:///./test.db"
# Testler varsayılan olarak anlam katmanı kapalı çalışır (eski, deterministik davranış);
# anlam katmanını deneyen testler bunu kendi içinde açar (bkz. test_semantic.py).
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
