"""Kategori listesi (docs/api-contract.md: GET /categories).

İlgi alanı seçimi ekranı (cold start) kullanıcıya hangi kategorilerin
seçilebileceğini buradan öğrenir. Kategorileri Elifnaz'ın scraper'ı doldurur.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Category
from app.schemas import CategoryOut, Envelope

router = APIRouter(tags=["categories"])


@router.get("/categories", response_model=Envelope[list[CategoryOut]])
def list_categories(db: Session = Depends(get_db)):
    categories = db.scalars(select(Category).order_by(Category.name)).all()
    return Envelope(data=[CategoryOut.model_validate(c) for c in categories])
