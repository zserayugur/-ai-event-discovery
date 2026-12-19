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


## Günlük otomatik veri güncelleme (Windows)

Windows ortamında `run_scraper.bat` dosyası kullanılarak
etkinlik verileri ve mekan koordinatları güncellenebilir.

### Manuel çalıştırma

Backend klasöründe PowerShell üzerinden:

```powershell
.\run_scraper.bat
```

Python sanal ortamının `backend/.venv` altında kurulmuş
ve gerekli bağımlılıkların yüklenmiş olması gerekir.

Güncelleme sırasıyla şu modülleri çalıştırır:

1. Biletix scraper
2. Devlet Opera ve Balesi scraper
3. CSO Ada Ankara scraper
4. Çankaya Belediyesi scraper
5. Mekan koordinat güncellemesi

Her çalışma için `logs/update_YYYYMMDD_HHMMSS.log`
dosyası oluşturulur.

UTF-8 karakter kodlaması ve anlık log yazımı desteklenir.
Bir modül hata verdiğinde diğer modüller çalışmaya devam eder.

Çıkış kodları:
- `0`: Tüm modüller başarılı çıkış koduyla tamamlandı.
- `1`: En az bir modül başarısız oldu.

### Windows Görev Zamanlayıcısı ile otomatik çalıştırma

Görev Zamanlayıcısı üzerinden aşağıdaki ayarlarla bir görev oluşturulur:

- Görev adı: Ankara Event Discovery Scraper
- Tetikleyici: Her gün saat 06:00
- Program: `C:\Windows\System32\cmd.exe`
- Bağımsız değişkenler: `/c ""C:\PROJE_YOLU\backend\run_scraper.bat""`
- Başlangıç dizini: `C:\PROJE_YOLU\backend`
- Kaçırılan görevi mümkün olan ilk zamanda çalıştır: Etkin
- Bilgisayarı uyandır: Etkin
- Pilde çalışmaya izin ver: Etkin
- Görev zaten çalışıyorsa: Yeni örnek başlatma
- Maksimum çalışma süresi: 1 saat

`C:\PROJE_YOLU` her bilgisayarın kendi proje dizinine
göre değiştirilmelidir.

Mevcut görev ayarlarının değiştirilmesi için yönetici
yetkisi gerekebilir.

### Çalışma durumunu kontrol etme

```powershell
Get-ScheduledTaskInfo -TaskName "Ankara Event Discovery Scraper" |
    Format-List LastRunTime, LastTaskResult, NextRunTime
```

`LastTaskResult: 0` başarılı çalışmayı ifade eder.
Ayrıntılı sonuçlar ilgili log dosyasından kontrol edilmelidir.

### Sınırlamalar

- Güncelleme yerel `dev.db` veritabanı üzerinde çalışır.
- Bilgisayar tamamen kapalıyken görev çalışamaz.
- Interactive oturum ayarında kullanıcı oturumunun açık olması gerekir.
- Uyku modundan uyandırma donanım ve güç ayarlarına bağlıdır.
- APScheduler ile Windows Görev Zamanlayıcısı aynı
  veritabanı üzerinde eş zamanlı kullanılmamalıdır.
- Loglar ve yerel veritabanı yedekleri GitHub'a gönderilmemelidir.
- Merkezi sunucu üzerinde otomatik güncelleme henüz
  yapılandırılmamıştır.
