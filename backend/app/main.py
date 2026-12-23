
import threading

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import (
    auth,
    categories,
    events,
    group_availability,
    group_calendar,
    group_members,
    groups,
    personalization,
    recommendations,
    search,
    similar,
    users,
)
from app.core.errors import register_error_handlers
from app.database import Base, engine
from app.core.category_merge import merge_duplicate_categories
from app.core.schema_upgrade import upgrade_schema
import app.models  # noqa: F401  (tabloların Base'e kaydolması için)
from app.services import embeddings

# Alembic eklenene kadar tablolar uygulama açılırken oluşturulur.
Base.metadata.create_all(bind=engine)
upgrade_schema(engine)
merge_duplicate_categories(engine)

app = FastAPI(title="Ankara Etkinlik Platformu API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    # XAMPP (Apache, port 80) veya başka bir yerel portta açılan sayfalar için
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

register_error_handlers(app)


@app.on_event("startup")
def warm_up_embeddings():
    """Anlam modelini ve etkinlik vektörlerini arka planda hazırla; ilk istek beklemesin."""
    if embeddings.backend_name() != "off":
        threading.Thread(target=embeddings.warm_up, daemon=True).start()


app.include_router(auth.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(personalization.router, prefix="/api")
app.include_router(recommendations.router, prefix="/api")
app.include_router(events.router, prefix="/api")
app.include_router(group_availability.router, prefix="/api")
app.include_router(groups.router, prefix="/api")
app.include_router(group_calendar.router, prefix="/api")
app.include_router(group_members.router, prefix="/api")
app.include_router(categories.router, prefix="/api")
app.include_router(search.router, prefix="/api")
app.include_router(similar.router, prefix="/api")


@app.get("/api/health")
def health():
    return {"data": {"status": "ok"}}
