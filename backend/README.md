# Backend

FastAPI + SQLAlchemy. Geliştirmede SQLite, ortak sunucuda PostgreSQL kullanılır.

## Kurulum

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # JWT_SECRET'ı değiştir
uvicorn app.main:app --reload
```

API dokümantasyonu: http://127.0.0.1:8000/docs

Testler: `pytest`

Örnek veri (öneri ekranlarını denemek için, gerçek veri olmadan):

```bash
python -m scripts.seed_demo   # demo kullanıcılar: ayse@demo.com ... şifre demo1234 (admin@demo.com yönetici)
python -m scripts.make_admin seray@example.com   # kayıtlı kullanıcıya etkinlik ekleme/silme yetkisi ver (--remove ile geri al)
```

Gerçek veri (scraper çalıştırıldıktan sonra, harita için mekanlara koordinat eklemek üzere):

```bash
python -m app.scrapers.biletix_scraper   # Ankara'daki gerçek etkinlikleri çeker (~10-15 dk)
python -m app.scrapers.opera_scraper     # Devlet Opera ve Balesi (Ankara) programı
python -m app.scrapers.cso_scraper       # CSO Ada Ankara etkinlikleri
python -m app.scrapers.cankaya_scraper   # Çankaya Belediyesi etkinlikleri (gerçek ücretsizler burada)
python -m scripts.geocode_venues         # yeni mekanlara OpenStreetMap ile koordinat arar
```

Üçünü + koordinat adımını tek seferde çalıştırmak için: `./update_data.sh` (log'u `logs/` altına yazar).

### Günlük otomatik güncelleme (macOS)

`update_data.sh`'i her gün 06:00'da otomatik çalıştırmak için (launchd ile,
bilgisayar o saatte kapalıysa bir sonraki açılışta telafi eder):

```bash
cp backend/scripts/launchd-scraper.plist ~/Library/LaunchAgents/com.ankaraetkinlik.scraper.plist
launchctl load ~/Library/LaunchAgents/com.ankaraetkinlik.scraper.plist
```

Kaldırmak için: `launchctl unload ~/Library/LaunchAgents/com.ankaraetkinlik.scraper.plist`

Bu yalnızca **bu bilgisayar açıkken** çalışır (yerel `dev.db`'yi günceller);
canlıya alınmış (deploy edilmiş) bir sunucu olmadığı için gerçek bir arka uç
zamanlayıcısı (ör. GitHub Actions cron) henüz anlamlı değil — bkz.
`docs/deploy.md`.

## Klasör yapısı

```
app/
├── main.py          # Uygulama, router'lar burada eklenir
├── database.py      # DB bağlantısı, Base, get_db
├── schemas.py       # İstek/yanıt modelleri
├── models/          # SQLAlchemy tabloları (her alan kendi dosyasını ekler)
├── services/      # recommender.py: öneri motoru
├── core/            # Ayarlar, JWT/şifre, ortak hata formatı
└── api/
    ├── deps.py      # get_current_user, get_optional_user (herkes kullanabilir)
    └── routes/      # auth.py, users.py ... (events.py, search.py buraya eklenecek)
```

## Giriş gerektiren endpoint yazmak (Elifnaz, İrem)

```python
from fastapi import APIRouter, Depends
from app.api.deps import get_current_user, get_optional_user
from app.models import User

router = APIRouter(prefix="/notifications", tags=["notifications"])

@router.get("")
def list_notifications(user: User = Depends(get_current_user)):
    ...  # token yoksa otomatik 401 UNAUTHORIZED döner
```

Giriş zorunlu değilse `get_optional_user` kullanın; kullanıcı yoksa `None` gelir.

Yanıtlar `{ "data": ... }`, hatalar `app.core.errors.ApiError` ile
`{ "error": { "code", "message" } }` formatında döner (bkz. `docs/api-contract.md`).

## Hazır endpoint'ler (Seray)

| Method | Endpoint |
|--------|----------|
| POST | `/api/auth/register` |
| POST | `/api/auth/login` |
| POST | `/api/auth/refresh` |
| POST | `/api/auth/logout` |
| GET / PUT | `/api/users/me` |
| GET / PUT | `/api/users/me/interests` |
| GET | `/api/users/me/favorites` |
| POST / DELETE | `/api/users/me/favorites/{event_id}` |
| POST | `/api/events/{event_id}/rating` |
| GET | `/api/users/me/ratings` |
| POST | `/api/interactions` |
| GET | `/api/recommendations` (giriş opsiyonel) |
| GET | `/api/categories` (ilgi alanı ekranı için) |

## Öneri motorunu ölçmek

```bash
python -m scripts.evaluate_recommender          # sentetik veriyle precision/recall@k tablosu
python -m scripts.evaluate_recommender --db     # .env'deki veritabanıyla
```

Yöntem ve sonuçlar: `docs/oneri-degerlendirme.md`.

`app/models/event.py` içindeki `Category` ve `Event` minimal sürümdür; Elifnaz kendi
alanlarıyla genişletebilir.
