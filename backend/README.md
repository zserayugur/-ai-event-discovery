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
python -m app.scrapers.cankaya_kultur_scraper
python -m scripts.geocode_venues         # yeni mekanlara OpenStreetMap ile koordinat arar
```

Tüm scraper modüllerini ve koordinat adımını tek seferde çalıştırmak için: `./update_data.sh` (log'u `logs/` altına yazar).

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
4. Çankaya Belediyesi API scraper
5. Çankaya Belediyesi HTML scraper
6. Mekan koordinat güncellemesi
7. Event tag backfill (`scripts.backfill_event_tags`)

Her çalışma için `logs/update_YYYYMMDD_HHMMSS_ffffff.log`
dosyası oluşturulur.

UTF-8 karakter kodlaması ve anlık log yazımı desteklenir.
Bir modül hata verdiğinde diğer modüller çalışmaya devam eder.

Çıkış kodları:
- `0`: Tüm modüller başarılı çıkış koduyla tamamlandı.
- `1`: Veritabanı hazırlığı veya en az bir modül başarısız oldu.
- `2`: Başka bir scraper güncellemesi çalışıyor.

### Windows Görev Zamanlayıcısı ile otomatik çalıştırma

Görev Zamanlayıcısı üzerinden aşağıdaki ayarlarla bir görev oluşturulur:

- Görev adı: Ankara Event Discovery Scraper
- Triggers: Every day at 00:00, 06:00, 12:00 and 18:00 (six-hour intervals, Europe/Istanbul).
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


## Etkinlik görünürlüğü ve veri kalitesi

Etkinlik listeleme API'sinde Ankara kapsamı ve veri kaynağı
kontrolleri uygulanır.

- Demo ve sentetik etkinlikler genel etkinlik listesinde gösterilmez.
- Örnek kaynak bağlantısına sahip etkinlikler filtrelenir.
- Manuel olmayan etkinliklerde boş olmayan bir kaynak bağlantısının bulunması gerekir.
- Manuel olarak eklenen etkinlikler kaynak bağlantısı olmadan
  görüntülenebilir.
- Manuel etkinlikler de Ankara mekan filtresine tabidir.

### Biletix mükerrer etkinlik kontrolü

Etkinlik kayıtlarında öncelikle mevcut kaynak URL'si kontrol edilir.

Kaynak URL'si değişmişse Biletix etkinlik kodu, başlangıç tarihi
ve mekan kimliği birlikte değerlendirilir.

- Aynı etkinliğin değişen URL nedeniyle yeniden kaydedilmesi önlenir.
- Farklı tarihlerdeki ve mekanlardaki etkinlikler ayrı tutulur.
- Birden fazla olası eşleşme bulunduğunda belirsiz kayıt işlemi
  engellenir.
- Mevcut fiyat bilgisi korunur ve eksik fiyat bilgisi tamamlanabilir.
- Mevcut etkinliklerin kategori ve görsel bilgileri güncellenebilir.

Bu mekanizma mevcut mükerrer kayıtları otomatik olarak silmez.
Farklı kaynaklar arasındaki mükerrer kayıtların birleştirilmesi
ayrı bir geliştirme konusudur.

### Mekan normalizasyonu

Biletix mekan eşleştirmesinde Türkçe karakter normalizasyonu,
büyük-küçük harf dönüşümü ve gereksiz boşlukların temizlenmesi
uygulanır.

Mekan adı ve şehir bilgisi birlikte değerlendirilir.
Mevcut mekanların eksik koordinat bilgileri tamamlanabilir.

### Biletix çalışma raporu ve hata yönetimi

Biletix etkinlik işleme döngüsü tamamlandığında aşağıdaki sayaçlar raporlanır:

| Sayaç | Açıklama |
|---|---|
| Total | İncelenecek etkinlik URL sayısı |
| Created | Yeni kaydedilen etkinlik sayısı |
| Existing | Korunan veya güncellenen mevcut etkinlik sayısı |
| Skipped | Filtreler nedeniyle atlanan etkinlik sayısı |
| Failed | İşlenemeyen etkinlik sayısı |

Ankara dışındaki, tarihi geçmiş veya gerekli tarih bilgileri
eksik etkinlikler atlanır.

Bağlantı, veri işleme ve veritabanı hatalarında ilgili etkinliğin
kaynak URL'si loglanır. Yakalanan hatalardan sonra diğer
etkinliklerin işlenmesine devam edilir.

İstekler arasında iki saniyelik bekleme uygulanır.

En az bir etkinlik başarısız olduğunda işlem sonunda RuntimeError
oluşturulur. Beklenmedik boş sitemap sonucu da başarısız işlem
olarak değerlendirilir.

Bilinçli olarak limit=0 kullanılması bu kontrolden muaftır.

Windows batch dosyası başarısız modülü loglar, kalan modülleri
çalıştırır ve genel işlem sonucunu çıkış koduyla bildirir.

### Test ve doğrulama

Biletix testlerini çalıştırmak için:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_biletix_scraper.py -q
```

Tüm backend testlerini çalıştırmak için:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -q
```

20 Aralık 2026 tarihli doğrulama sonuçları:

- Biletix testleri: 24/24 başarılı.
- Tüm backend testleri: `python -m pytest tests/ -q` ile doğrulanır.
- Başarısız test sayısı: 0.
- Python hata çıkış kodu: doğrulandı.
- Windows batch başarı ve hata senaryoları: doğrulandı.
- Hata sonrasında diğer modüllerin çalışması: doğrulandı.

Scraper hata senaryoları kontrollü mock testleriyle,
Windows batch davranışı ise geçici test kopyalarıyla doğrulanmıştır.

Yeni geliştirmelerin canlı veri toplama ortamındaki bütünleşik
çalışması ayrıca doğrulanmalıdır.

### Bilinen sınırlamalar

- Çankaya API ve HTML kayıtları arasında mükerrer kontrolü uygulanır.
  Diğer kaynak çiftleri için kapsamlı eşleştirme henüz tamamlanmamıştır.
- Mevcut mükerrer mekan ve etkinlik kayıtları otomatik silinmez.
- Eş zamanlı kayıt işlemlerinde mükerrer kayıt oluşmaması
  henüz garanti edilmemektedir.
- Otomatik etiketler veritabanına kaydedilir.
  Etiketleme kuralları tüm anlamsal belirsizlikleri çözmeyebilir.
- Diğer scraper modüllerinin dahili hata yönetimi ayrıca
  değerlendirilmelidir.


## Ortak scraper runner ve APScheduler

Windows batch, macOS/Linux shell ve APScheduler ortak
`app.scraper_runner` modülünü kullanır.

Backend klasöründen manuel güncelleme:

    python -m app.scraper_runner

Altı saatlik otomatik güncelleme:

    python -m app.scheduler

- Saat dilimi: Europe/Istanbul.
- Güncelleme aralığı: 6 saat.
- max_instances=1 ve coalesce=True.
- Ortak dosya kilidi eş zamanlı runner çalışmasını engeller.
- Scraper modüllerinden önce veritabanı şeması hazırlanır.
- Şema hazırlığı başarısızsa scraper modülleri başlatılmaz.
- Bir scraper başarısız olduğunda kalan modüller çalışmaya devam eder.
- Her çalışmanın ayrıntıları logs/ klasöründe saklanır.

Aynı ortam için tek otomatik zamanlama yöntemi tercih edilmelidir.

## Çankaya API ve HTML entegrasyonu

- API kayıtları önceliklidir.
- Eksik açıklama ve görseller HTML kaynağından tamamlanabilir.
- Etkinlik tarihleri Türkiye saatine dönüştürülür.
- Başlık, tarih ve mekan üzerinden kaynaklar arası eşleştirme yapılır.

### Koltuk bilgileri

Etkinlik listeleme ve detay API yanıtlarında:

| Alan | Açıklama |
|---|---|
| total_seats | Toplam koltuk kapasitesi |
| available_seats | Son geçerli sorgudaki kalan koltuk sayısı |
| sold_out | Biletlerin tükenme durumu |

Koltuk bilgisi bilinmiyorsa sayısal alanlar null döner.
Sıfır kalan koltuk, doğrulanmış kapasite bilgisiyle birlikte
biletlerin tükendiğini gösterir.

Geçersiz veya eksik kaynak verileri daha önce kaydedilmiş
geçerli koltuk bilgilerini silmez.

Koltuk bilgileri anlık rezervasyon garantisi değildir.

## Kategori ve otomatik etiket normalizasyonu

- Scraper modülleri ortak kategori servisini kullanır.
- Türkçe karakterler ve gereksiz boşluklar normalize edilir.
- Di?er ve Diger gibi kategori varyantları Diğer olarak ele alınır.
- Etkinlik başlığı, açıklaması ve kategori bilgisi üzerinden
  otomatik etiketler oluşturulur.
- Etiketler veritabanında kalıcı olarak saklanır.
- Tekrarlanan etiket ekleme işlemleri mükerrer ilişki oluşturmaz.
- Mevcut etiketler otomatik olarak silinmez.

## Scheduler Verification - December 22, 2026

The existing local Windows scheduled task was updated
from one daily trigger to four daily triggers.

| Execution time | Timezone |
|---|---|
| 00:00 | Europe/Istanbul |
| 06:00 | Europe/Istanbul |
| 12:00 | Europe/Istanbul |
| 18:00 | Europe/Istanbul |

- Exported the previous task configuration to an XML
  backup outside the repository.
- Resolved the Windows permission restriction using
  an administrator PowerShell session.
- Updated the existing task rather than recreating it.
- Verified all four enabled daily triggers.
- Preserved the existing execution action, checked
  settings and task principal.
- Preserved IgnoreNew, StartWhenAvailable, WakeToRun
  and the one-hour execution time limit.
- Confirmed that no scheduler or scraper runner process
  was active before the configuration change.
- Confirmed task state Ready and zero missed runs.

The first execution under the new configuration was
scheduled for December 23, 2026 at 00:00 local time.

### Verification results

| Verification | Result |
|---|---|
| Controlled APScheduler checks | 9/9 passed |
| Scraper runner regression tests | 11/11 passed |
| Runner test duration | 0.35 seconds |
| Previous six-module real execution | Passed |
| Current seven-module controlled execution | Passed |
| Existing root test.db preservation | Passed |
| Windows trigger configuration | Passed |

The previous real execution started at 13:15:55
and finished at 14:05:39 on December 22, 2026.

All six modules configured at that time completed
successfully. The two ERROR text matches were
zero-valued error counters, not recorded failures.

The event tag backfill module was introduced later
in commit 02b3fc8 and is therefore absent from
that execution log.

### Operational limitations

- A complete live execution of the current seven-module
  runner has not yet been verified.
- The first automatic execution under the new Windows
  configuration has not yet been observed.
- Emaar Akvaryum remained without coordinates after
  the recorded geocoding operation.
- Successful runner exit codes do not guarantee
  complete external event coverage.
- The observed execution took approximately 50 minutes.
  External source delays may affect future execution times.
- Local execution depends on Windows power and
  user session conditions.
- Central server scheduling has not been configured.
- Use only one automatic scheduling mechanism for
  the same environment and database.
- Local task backups, execution logs and databases
  must remain outside version control.
