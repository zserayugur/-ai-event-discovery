from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

T = TypeVar("T")


class Envelope(BaseModel, Generic[T]):
    """Başarılı yanıt formatı: { "data": ... } (docs/api-contract.md)."""

    data: T


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    name: str = Field(min_length=1, max_length=100)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class RefreshIn(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    name: str
    district: str | None
    onboarding_done: bool
    is_admin: bool = False
    created_at: datetime


class UserUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    district: str | None = Field(default=None, max_length=100)


class AuthOut(BaseModel):
    user: UserOut
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class AccessTokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


# --- Kişiselleştirme ---

class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class InterestOut(CategoryOut):
    weight: float


class InterestsIn(BaseModel):
    category_ids: list[int] = Field(min_length=1)


class VenueOut(BaseModel):
    """Harita görünümü (İrem) için mekân konumu."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    address: str | None
    city: str
    latitude: float | None
    longitude: float | None


class EventTagsOut(BaseModel):
    """Etiketleri sirali isim listesi olarak sunar."""

    tags: list[str] = Field(default_factory=list)

    @field_validator("tags", mode="before")
    @classmethod
    def normalize_tags(cls, value):
        if value is None:
            return []

        names = [
            item if isinstance(item, str) else item.name
            for item in value
        ]

        return sorted(set(names))


class EventSummaryOut(EventTagsOut):
    """Favori ve öneri listelerinde kullanılan kısa etkinlik formatı.
    Elifnaz /events için kendi formatını belirleyince buna uyarlanacak."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    category: CategoryOut
    start_date: datetime
    price: float | None
    sold_out: bool = False
    rating: float | None = None
    rating_count: int | None = None
    min_age: int | None = None
    max_age: int | None = None
    image_url: str | None
    venue: VenueOut | None = None
    # Verinin kaynağı ("Biletix", "demo"...). Harita demo etkinlikleri gerçek gibi göstermesin diye eklendi.
    source: str | None = None


class RatingIn(BaseModel):
    rating: int = Field(ge=1, le=5)


class RatingOut(BaseModel):
    event_id: int
    rating: int


class RatedEventOut(BaseModel):
    """Profil sayfasındaki "Puanladıklarım" listesi: etkinlik özeti + verilen puan."""

    event: EventSummaryOut
    rating: int
    rated_at: datetime


class InteractionIn(BaseModel):
    event_id: int
    type: Literal["view", "click", "dismiss", "ticket_click", "attended"]


class PageMeta(BaseModel):
    total: int
    page: int
    limit: int


class PagedEnvelope(BaseModel, Generic[T]):
    data: T
    meta: PageMeta


class RecommendationOut(BaseModel):
    event: EventSummaryOut
    score: float
    reason: str



# --- Etkinlik Yönetimi (Kişi 1) ---

class EventCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    category_id: int = Field(gt=0)
    start_date: datetime
    end_date: datetime | None = None
    price: float | None = Field(default=None, ge=0)
    source: str | None = Field(default=None, max_length=50)
    source_url: str | None = Field(default=None, max_length=500)
    image_url: str | None = Field(default=None, max_length=500)
    venue_id: int | None = Field(default=None, gt=0)


class EventUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    category_id: int | None = Field(default=None, gt=0)
    start_date: datetime | None = None
    end_date: datetime | None = None
    price: float | None = Field(default=None, ge=0)
    source: str | None = Field(default=None, max_length=50)
    source_url: str | None = Field(default=None, max_length=500)
    image_url: str | None = Field(default=None, max_length=500)
    venue_id: int | None = Field(default=None, gt=0)


class EventResponse(EventTagsOut):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    category_id: int
    start_date: datetime
    end_date: datetime | None
    price: float | None
    source: str | None
    source_url: str | None
    image_url: str | None
    venue_id: int | None
    created_at: datetime
    updated_at: datetime


# --- Arama (İrem) ---

class ParsedFiltersOut(BaseModel):
    """Doğal dil sorgusundan çıkarılan filtreler."""

    category_id: int | None
    date_from: datetime | None
    date_to: datetime | None
    price_min: float | None
    price_max: float | None
    keywords: str | None
    # app/services/query_context.py: "bu akşam", "hafta içi", "Çankaya'da"
    time_of_day: str | None = None
    weekdays_only: bool = False
    district: str | None = None


class SearchMeta(PageMeta):
    parsed_filters: ParsedFiltersOut | None = None
    # Serbest metin nasıl eşlendi: "semantic" (anlam vektörleri, alakaya göre sıralı)
    # veya "keyword" (başlık/açıklamada geçen kelime, tarihe göre). Metin yoksa None.
    ranking: str | None = None


class SearchEnvelope(BaseModel):
    data: list[EventSummaryOut]
    meta: SearchMeta


# --- Benzer etkinlikler (İrem) ---

class SimilarEventOut(BaseModel):
    event: EventSummaryOut
    score: float
    reason: str
