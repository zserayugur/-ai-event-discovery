# Worklog

Ekibin yaptığı işlerin tarih sırasıyla kaydı. Her iş bittiğinde en üste yeni bir satır eklenir.
Ayrıntılar için ilgili commit'e ve `docs/` altındaki dökümanlara bakılabilir.

**Ekip:** Elifnaz (veri ve keşif) · Seray (kullanıcı ve kişiselleştirme) · İrem (akıllı arama, harita, deploy)

---

## 3. Hafta

### 10 Aralık 2026 · Seray (2)
- Liste, detay ve takvim sayfaları harita sayfasıyla aynı görünüme getirildi: ortak tasarım dosyası
  `frontend/css/rota-theme.css` (renkler, yazı tipleri, kategori renkleri), ortak üst menü (`js/site-nav.*`)
  "Rota Ankara" markası ve Harita / Liste / Takvim sırasıyla.
- Elifnaz'ın `events/` sayfaları: sadece görünüm ve kart düzeni değişti, veri çekme mantığı aynı.
- İrem'in takvimi: kendi başlığı yerine ortak menü, harita renkleri; listede başlık ve mekân adları artık kaçışlanıyor.

### 10 Aralık 2026 · Seray
- Harita ekranı yeniden tasarlandı (`frontend/search/map.*`): solda filtre paneli (kategoriler API'den, tarih: bugün/yarın/
  hafta sonu/hafta/ay/özel tarih, ücretsiz/popüler/yaklaşan), ortada ilçeleri ve mahalleleri etkinlik yoğunluğuna göre
  pastel renklerle gösteren harita, sağda seçili ilçe/mahalle/mekânın etkinlik kartları. Mobilde alttan açılan liste.
- Aynı mekândaki etkinlikler tek işaret + sayı rozeti; yakın mekânlar kümelenir (Leaflet.markercluster 1.5.3).
- Mahalle sınırları: `backend/scripts/build_neighborhoods.py` OpenStreetMap'ten bir kez indirip
  `frontend/data/mahalleler/` altına yazar; dosya yoksa ilçe başına bir kez Overpass'a gidilir ve tarayıcıda saklanır.
- Etkinlik özetine `source` alanı eklendi; demo kayıtlar "Demo" diye işaretleniyor, konumu olmayan etkinlikler haritaya konmuyor.
- Testler: `frontend/tests/map-geo.test.js` (Node), `backend/tests/test_build_neighborhoods.py`, `test_search.py`'ye bir test.

### 7 Aralık 2026 · Seray (3)
- Yeni ana sayfa: `frontend/index.html` (+ `home.css`, `home.js`), "Rota Ankara" tasarımı düz CSS/JS ile.
  Arama (doğal dil), kategori ve ilçe filtreleri, fiyat/tarihten hesaplanan "Fırsatlar", öneri gerekçeli
  etkinlik kartları, detay penceresi, favorilere bağlı "Kaydedilenler" ve liste + harita bölümü.
- Harita altlığı sadeleştirildi: OpenFreeMap "Liberty" vektör stili, yollar beyaz, yol tabelaları gizli.

### 7 Aralık 2026 · Seray (2)
- Rota Ankara tasarımı İrem'in harita sayfasıyla birleştirildi: tek harita artık `frontend/search/map.html`
  (+ `map.css`, `map.js`, `map-icons.js`). Ayrı `rota.*` dosyaları kaldırıldı. İrem'in koyu altlığı
  "Koyu" seçeneği olarak korundu; ortak üst menüdeki "Harita" linki bu sayfayı açıyor.

### 7 Aralık 2026 · Seray
- Rota Ankara keşif haritası eklendi: `frontend/search/rota.html` (+ `rota.css`, `rota.js`, `rota-icons.js`).
  Tasarım taslağı Tailwind'den düz CSS'e çevrildi; elle yazılmış veriler kaldırıldı.
  Kategoriler `/api/categories`'ten, etkinlikler `/api/search`'ten, "Neden öneriyoruz?" gerekçesi
  öneri motorundan (`/api/recommendations`), benzer etkinlikler `/api/events/{id}/similar`'dan geliyor.
  Uydu altlığı, ilçe sınırları ve zoom 14+ mahalle sınırları prototipten korundu; ilçe sayıları
  mekân koordinatından hesaplanıyor. Dış metinler escape ediliyor, Lucide yerine sabit SVG ikonlar.

### 6 Aralık 2026 · İrem (3)
- Demo ve sunum planı eklendi: `docs/demo-plan.md` — demo akışı (kim ne sunar,
  hangi sırada), demo öncesi hazırlık adımları, olası sorular ve dürüst
  cevaplar (örn. verinin demo seed olduğu, scraper'ın henüz ölçeklenmediği)

### 6 Aralık 2026 · İrem (2)
- CI eklendi: `.github/workflows/backend-tests.yml` — her push ve `main`'e PR'da backend testleri otomatik çalışır
- Deploy dokümantasyonu eklendi: `docs/deploy.md` (Render.com örneği; takım henüz bir hosting hesabı seçmedi, gerçek deploy yapılmadı)
- Kök `README.md`'deki kurulum bölümü güncellendi (artık placeholder değil, gerçek kurulum adımlarına bağlanıyor)

### 6 Aralık 2026 · İrem
- `/api/search` yanıtına mekân konumu eklendi (`EventSummaryOut.venue`, lat/lng dahil)
- Harita görünümü eklendi: `frontend/search/map.html` — gerçek etkinlik verisini mekân
  konumunda gösterir, kategori ve tarih (bugün/yarın/hafta sonu/hafta/ay) filtreleri,
  doğal dil arama çubuğu. Ankara ilçe sınırları Seray'ın prototipinden (`js/ankara-districts.js`
  olarak) çıkarıldı; mahalle balonu kümelemesi gerçek veride mahalle bilgisi olmadığı için
  kaldırıldı, tek mekan-pini modeline geçildi.
- Takvim görünümü eklendi: `frontend/search/calendar.html` — aylık ızgara, gün bazlı
  etkinlik listesi, kategori filtreleri; etkinlikler `events/detail.html`'e bağlanır.
- Demo seed verisindeki mekânlara yaklaşık koordinat eklendi (harita demoda boş görünmesin diye)

---

## 2. Hafta

### 3 Aralık 2026 · Seray (2)
- `GET /api/categories` eklendi (ilgi alanı ekranı kategori listesini buradan alıyor)
- Ortak frontend API istemcisi eklendi: `frontend/js/api.js` (token saklama, süresi dolan token'ı yenileme, ortak hata formatı)
- Giriş ve kayıt sayfaları eklendi: `frontend/user/login.html`, `register.html`
- İlgi alanı seçimi (cold start) sayfası eklendi: `frontend/user/interests.html`
- "Senin için" sayfası eklendi: `frontend/user/for-you.html` (öneri nedeni, favori, "ilgilenmiyorum", tıklama sinyali)
- Öneri motoruna kullanıcı tabanlı iş birlikçi filtreleme eklendi (`app/services/collaborative.py`), içerik tabanlı puanla hibrit çalışıyor
- Demo verisi betiği eklendi: `python -m scripts.seed_demo`
- CORS: XAMPP'tan açılan sayfalar için localhost'un tüm portlarına izin verildi
- Testler: 55 test geçiyor (7 yeni)

### 3 Aralık 2026 · Seray
- Harita ekranı için etkileşimli prototip eklendi: `frontend/prototypes/harita-uydu.html`
  - Leaflet ile koyu, sokak ve uydu harita altlıkları
  - Ankara'nın 25 ilçesi gerçek sınırlarıyla çiziliyor
  - Yakınlaşınca ilçe sınırları gizleniyor, mahalle sınırları OpenStreetMap'ten geliyor
  - Etkinlikler mekân konumunda gösteriliyor, aynı mekândakiler tek noktada toplanıyor
  - Tür ve tarih filtresi, etkinlik detay kartı
  - Örnek veriyle çalışıyor, İrem'in harita ekranına referans olması için hazırlandı

### 2 Aralık 2026 · İrem
- Basit arama ve filtre endpoint'i eklendi
- Doğal dil aramasının altyapısı eklendi ve `/search` endpoint'ine bağlandı
- Benzer etkinlik önerisi eklendi

### 29 Kasım 2026 · Elifnaz
- Etkinlik güncelleme ve silme API'leri eklendi
- SQLite için foreign key desteği açıldı

### 28 Kasım 2026 · Elifnaz
- Etkinlik keşif API'leri eklendi
- Mekân (venue) modeli eklendi
- Biletix scraper'ı eklendi

---

## 1. Hafta

### 25 Kasım 2026 · Seray
- Auth ve kişiselleştirme API sözleşmesi netleştirildi (`docs/api-contract.md`)
- Backend iskeleti kuruldu (FastAPI + SQLAlchemy), JWT ile kayıt, giriş ve token yenileme eklendi
- Kişiselleştirme uçları eklendi: ilgi alanları, favoriler, puanlar, etkileşimler
- İçerik tabanlı öneri motoru eklendi (`GET /api/recommendations`)
- 1. hafta özeti yazıldı (`docs/seray-hafta1-ozet.md`)

### 24 Kasım 2026 · İrem
- Proje iskeleti oluşturuldu: README, klasör yapısı, `.gitignore`
- API sözleşmesi ve veritabanı şeması taslağı eklendi (1. hafta ortak görevi)

---

## Sıradaki işler
- **Elifnaz:** Scraper'ın düzenli çalışması, kategorizasyon, liste ve detay sayfaları
- **Seray:** Favoriler/profil sayfası, ana sayfaya giriş ve "Senin için" bağlantısı, öneri değerlendirmesi ve rapor birleştirme
- **İrem:** Deploy ve CI süreci, responsive tasarım kontrolü

---

### 3 Aralık 2026 · Elifnaz

**Etkinlik keşif frontend geliştirmesi**

- Frontend teknolojileri HTML5, CSS3 ve JavaScript olarak belirlendi.
- `frontend/events/` klasöründe etkinlik listeleme ve detay sayfaları oluşturuldu.
- CSS ile responsive etkinlik keşif arayüzü geliştirildi.
- JavaScript Fetch API kullanılarak FastAPI backend bağlantısı kuruldu.
- Ankara etkinlikleri listeleme, etkinlik adına göre arama ve kategori filtreleme eklendi.
- Etkinlik kartlarına "Detayları Gör" bağlantısı eklendi.
- `GET /api/events/{id}` kullanılarak etkinlik detay ekranı oluşturuldu.

**Backend ve scraper**

- FastAPI'ye yerel frontend geliştirme ortamı için CORS yapılandırması eklendi.
- Biletix scraper'ına Ankara dışındaki etkinlikleri atlama kontrolü eklendi.
- Şehir kontrolü ayrı bir fonksiyona taşındı.

**Kullanılan teknolojiler**

- Backend: Python, FastAPI, SQLAlchemy, SQLite
- Frontend: HTML5, CSS3, JavaScript, Fetch API
- Veri toplama: Python, Requests, BeautifulSoup
- Versiyon kontrolü: Git ve GitHub

**Yapılan kontroller**

- Ankara şehir filtresi 5 senaryoda başarıyla test edildi.
- Etkinlik listeleme ve arama tarayıcıda doğrulandı.
- Kategori filtreleme test edildi.
- Etkinlik detay sayfası ve karttan detay sayfasına geçiş doğrulandı.

**Devam edilecek işler**

- Etkinlik detay sayfasının tasarımının geliştirilmesi
- Gerçek Ankara etkinliklerinin toplanması
- Etkinlik kategorilerinin doğrulanması
- Frontend'in diğer ekip modülleriyle birleştirilmesi

---

### 8 Aralık 2026 · Elifnaz

**Gerçek Ankara etkinliklerinin toplanması**
- Biletix scraper'ının tarama limiti 10 etkinlikten 50 etkinliğe çıkarıldı.
- Ankara şehir filtresi kullanılarak Ankara dışındaki veya şehir bilgisi belirlenemeyen etkinlikler atlandı.
- 3 gerçek Ankara etkinliği veritabanına kaydedildi: Nurettin Rençber, Çizmeli Kedi ve Cyrano de Bergerac (Cyrano Rock).
- Etkinliklerin mekân bilgileriyle ilişkilendirilmesi ve mükerrer kayıt kontrolü doğrulandı.
- Ankara etkinliklerinin backend API üzerinden listelenmesi kontrol edildi.

**Scraper'ın otomatik çalıştırılması**
- `backend/run_scraper.bat` dosyası oluşturuldu.
- Çalıştırma dosyasındaki bilgisayara özel klasör yolları kaldırılarak taşınabilir hâle getirildi.
- Windows Görev Zamanlayıcısı üzerinden `Ankara Event Discovery Scraper` adlı günlük görev oluşturuldu.
- Görev her gün saat 12.00'de çalışacak şekilde yapılandırıldı.
- Otomatik görev manuel olarak tetiklendi ve `0x0` başarı sonucu alındı.
- Zamanlamanın şu an yalnızca yerel Windows ortamında çalıştığı belgelendi.

**Yapılan testler**
- 50 etkinliklik tarama başarıyla çalıştırıldı.
- Ankara etkinliklerinin ayrıştırılması doğrulandı.
- Mevcut etkinliklerin tekrar eklenmediği kontrol edildi.
- Güncellenmiş `.bat` dosyası terminal üzerinden test edildi.
- Windows Görev Zamanlayıcısı çalıştırma sonucu kontrol edildi.

**Devam edilecek işler**
- Ankara etkinliklerinin daha kapsamlı kaynaklardan toplanması.
- Otomatik çalıştırmanın ortak sunucu ortamına taşınması.
- Etkinlik kategorilerinin iyileştirilmesi (ör. Çizmeli Kedi).
- Etkinlik detay sayfası tasarımının tamamlanması.

---

### 10 Aralık 2026 · Elifnaz

**Etkinlik kategorilerinin iyileştirilmesi**
- Biletix scraper'ına tiyatro ve atölye sınıflandırma kuralları eklendi.
- Çizmeli Kedi etkinliğinin kategorisi Diğer'den Tiyatro'ya güncellendi.
- Resim – Moonlight ve Resim – Van Gogh'un Sonbahar Evi etkinlikleri Atölye olarak sınıflandırıldı.
- Resim – Horse Klimt etkinliği Atölye kategorisiyle veritabanına eklendi.
- Mevcut etkinliklerin kategorilerini güncelleme mekanizması kontrol edildi.

**Otomatik etiketleme düzeltmeleri**
- Nurettin Rençber konserinin mekân adından kaynaklanan yanlış Tiyatro etiketi düzeltildi.
- Çizmeli Kedi etkinliğinin Çocuk ve Tiyatro etiketleri doğrulandı.
- Cyrano de Bergerac etkinliğinde tekrarlanan Tiyatro etiketi sorunu giderildi.
- Tiyatro etiketleri için daha belirgin anahtar kelime kuralları oluşturuldu.

**Testler ve doğrulama**
- `tests/test_biletix_scraper.py` dosyası oluşturuldu.
- Kategori ve etiketleme için 7 yeni otomatik test eklendi.
- 7 scraper testinin tamamı başarıyla geçti.
- Toplam 64 backend testi başarıyla geçti.
- Çizmeli Kedi'nin Tiyatro kategorisi veritabanından doğrulandı.

**Önceki görevlerin durumu**
- Gerçek Ankara etkinliklerinin toplanması: Tamamlandı (8 Aralık).
- Scraper'ın günlük otomatik çalıştırılması: Yerel Windows ortamında kuruldu ve test edildi (8 Aralık).
- Etkinlik listeleme ve detay sayfalarının ilk sürümleri: Tamamlandı (3 Aralık).
- Etkinlik kategorilerinin iyileştirilmesi: İlk düzeltmeler tamamlandı (10 Aralık).
- Yanlış Tiyatro etiketinin düzeltilmesi: Tamamlandı (10 Aralık).

**Devam edilecek işler**
- Atölye kategorisinin frontend filtrelerinde kontrol edilmesi.
- Etkinlik detay sayfasının tasarımının geliştirilmesi.
- Frontend'in diğer ekip modülleriyle birleştirilmesi.
- Ankara etkinlik kaynaklarının genişletilmesi.
- Otomatik scraper'ın ortak sunucu ortamına taşınması.
- Kategori ve etiket kurallarının farklı etkinliklerle genişletilmesi.

### 11 Aralık 2026 · Elifnaz

**Çankaya Belediyesi scraper geliştirmesi**
- `backend/app/scrapers/cankaya_scraper.py` dosyası eklendi.
- Çankaya Belediyesi etkinliklerinin toplanması ve veritabanına aktarılması sağlandı.
- Kaynak URL üzerinden mükerrer etkinlik kontrolü uygulandı.
- Yeni, mevcut, atlanan ve hatalı etkinlikler için raporlama eklendi.

**Scraper hata yönetimi**
- `backend/run_scraper.bat` güncellendi.
- Biletix scraper hata verse bile Çankaya scraper'ın çalışmaya devam etmesi sağlandı.
- Başarılı çalışmada `0`, hata durumunda `1` çıkış kodu döndürülmesi sağlandı.
- Çankaya scraper'a kayıt ve tarama hatalarını raporlama mekanizması eklendi.

**Otomatik çalıştırma**
- Windows Görev Zamanlayıcı geçmiş kayıtları etkinleştirildi.
- Pil kullanımına geçildiğinde görevin durdurulması ayarı kapatıldı.
- Günlük 12.00 zamanlaması doğrulandı.
- Terminal üzerinden scraper çalıştırması başarıyla tamamlandı.
- Windows Görev Zamanlayıcı testinde `1` hata kodu alındı; nedeni araştırılıyor.

**Testler**
- Çankaya scraper'ın başarılı çalışma, kayıt hatası ve tarama hatası senaryoları test edildi.
- Batch dosyasının başarı ve hata çıkış kodları doğrulandı.
- Çankaya kaynağındaki 10 mevcut etkinliğin tekrar kaydedilmediği kontrol edildi.

**Git**
- Branch: `feature/event-discovery`
- Commit: `660af82`
- Biletix scraper, Çankaya scraper, testler ve batch dosyası commit edildi.

**Devam edilecek işler**
- Windows Görev Zamanlayıcı hatasının giderilmesi.
- Atölye kategorisinin frontend filtrelerinde kontrol edilmesi.
- Etkinlik detay sayfasının geliştirilmesi.
- Ekip modülleriyle entegrasyonun tamamlanması.

---
