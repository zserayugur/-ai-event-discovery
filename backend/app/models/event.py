"""Etkinlik ve kategori tabloları (sahibi: Elifnaz).

Seray'ın favori/ilgi alanı/öneri tabloları bunlara foreign key ile bağlandığı için
docs/db-schema.md'deki alanlarla minimal bir sürüm eklendi. Elifnaz scraper ve
listeleme işinde venues, tags ve diğer alanlarla genişletebilir.
"""
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.timeutil import LocalDateTime
from app.database import Base
from app.models.user import _now
from app.models.tag import Tag, event_tags

if TYPE_CHECKING:
    from app.models.venue import Venue


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)


class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), index=True)
    # Ankara yerel saati, dilimsiz (bkz. app/core/timeutil.py)
    start_date: Mapped[datetime] = mapped_column(LocalDateTime, index=True)
    end_date: Mapped[datetime | None] = mapped_column(LocalDateTime, nullable=True)
    price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    sold_out: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    total_seats: Mapped[int | None] = mapped_column(Integer, nullable=True)
    available_seats: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Kaynak sitedeki izleyici puanı (ör. biletinial "İzleyici Puanı", 1-5);
    # Biletix'in kendi sayfalarında böyle bir sistem yok, bu yüzden genelde
    # sadece biletinial ile zenginleştirilen Opera/CSO etkinliklerinde dolu olur.
    rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    rating_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Açıklamadan çıkarılan yaş aralığı ("Yaş Sınırı: 13+" -> 13/None, "(5-7 Yaş)" -> 5/7).
    # Çoğu etkinlikte bilgi yok (None); bkz. app/services/ai_tags.py
    min_age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str | None] = mapped_column(String(50), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    category: Mapped[Category] = relationship()

    venue_id: Mapped[int | None] = mapped_column(
        ForeignKey("venues.id"),
        nullable=True,
        index=True
    )
    venue: Mapped["Venue | None"] = relationship("Venue")

    tags: Mapped[list[Tag]] = relationship(
        secondary=event_tags,
        lazy="selectin",
    )
