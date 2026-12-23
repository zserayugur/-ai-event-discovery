# Worklog

Ekibin yaptığı işlerin tarih sırasıyla kaydı. Her iş bittiğinde en üste yeni bir satır eklenir.
Ayrıntılar için ilgili commit'e ve `docs/` altındaki dökümanlara bakılabilir.

**Ekip:** Elifnaz (veri ve keşif) · Seray (kullanıcı ve kişiselleştirme) · İrem (akıllı arama, harita, deploy)

---

## 4. Hafta

### 23 Aralık 2026 · İrem
- Genel kontrolde çıkan hatalar düzeltildi (7 PR, #28–#35):
  - `/search` artık `/events` ile tutarlı şekilde bitmiş etkinlikleri hariç tutuyor
    (geçmiş bir "Hamlet" seansı aramada hâlâ çıkıyordu).
  - **Güvenlik:** `frontend/dev_server.py` tüm ağı dinliyor ve repo kökünü (`.env`,
    `dev.db` dahil) sunuyordu; aynı Wi-Fi'daki herkes bu dosyaları indirebiliyordu.
    Yalnızca `127.0.0.1`'e bağlanacak ve yalnızca `frontend/` klasörünü sunacak
    şekilde daraltıldı.
  - Haritadaki "Yaklaşan" filtresi, başlamış bir etkinliği başladıktan sonraki 3
    saat boyunca da listede tutuyordu; bu pay kaldırıldı.
  - Takvime "Benim takvimim" görünümü eklendi (`search/calendar.js`): favorilenen
    etkinlikleri ay/kategori/aramaya göre süzüyor.
  - Puanlama artık yalnızca geçmiş etkinliklerde ve "gittim" bildirimi
    gönderildikten sonra mümkün (arayüzde; backend bilerek kısıtlanmadı, aksi
    halde Seray'ın öneri motoru testleri bozuluyordu — ayrıntı PR #32'de).
  - Ana sayfa, harita ve takvimdeki örnek aramalar (ör. "bu hafta sonu ucuz
    konser") dar filtre kombinasyonu yüzünden 0 sonuç veriyordu; çalışan
    örneklerle değiştirildi.
  - Etkinlik listesi kartlarındaki uzun açıklamalar tek cümleye indirildi
    (`EventUI.oneSentence`).
  - Üst menüye "Etkinlikler" bağlantısı eklendi (ana sayfadaki bölüme iner).
  - Haritada geçerli filtrelerde boş ("0") kalan kategoriler artık listede
    gösterilmiyor.
  - Grup planlayıcıdaki kullanılmayan "yalnızca yeterli koltuk bilgisi" kutucuğu
    kaldırıldı (backend zaten varsayılanı kullanıyordu).
- **Kayıtlı grup + arkadaş daveti arayüzü** Elifnaz'ın backend'ine (PR #31)
  bağlandı (`events/group-planner-groups.js`, yeni dosya): grup oluşturma/
  silme, arkadaşı kayıtlı e-postayla davet etme, gelen davetleri kabul/ret,
  müsaitlik girme, ortak müsaitlik durumu ve uygun etkinlikler. İki gerçek
  hesapla uçtan uca test edildi.
  - Bulunan hata: davet kabul/ret isteğinde `created_at`'ı `new Date()`
    üzerinden göndermek hassasiyet kaybına yol açıp `STALE_INVITATION`
    hatası veriyordu; backend'den gelen string aynen geri gönderilerek çözüldü.
- Bulunan hata: Biletix scraper'ı 21 Aralık'tan beri DNS hatası yüzünden
  başarısız oluyormuş, siteki en büyük kaynağın (382 etkinlik) tamamı
  resimsiz kalmıştı. Elle yeniden çalıştırıldı: 336 → 10 resimsiz etkinlik
  (kalanlar Biletix'in kendi sayfasında da posterisiz).
- Tespit edildi (henüz düzeltilmedi): `GET /groups/{id}/availability/events`
  (kayıtlı grup) eşleştirmede `allow_unknown_end=False` kullanıyor — yalnızca
  gerçek bitiş saati olan etkinlikleri kabul ediyor. Yaklaşan 484 etkinlikten
  yalnızca 45'inin (%9) gerçek bitiş saati var, bu yüzden ortak müsaitliğe
  neredeyse hiç etkinlik eşleşmiyor. Aynı dosyadaki eski "Hızlı plan" ucu
  (`POST /group-availability/events`) `allow_unknown_end=True` kullanıyor;
  tutarsızlık Elifnaz'a iletildi, bilerek mi yapıldığı netleşmedi.

### 23 Aralık 2026 · Seray
- Grup sayfası boş açılmıyor: son açılan grup kendiliğinden geliyor, hiç grubu olmayana dört
  adımlık anlatım gösteriliyor.
- Kayıtlı grupta herkes yalnızca kendi müsaitliğini giriyor ve kimseyi beklemeden
  kaydedebiliyor. Kaydedince onay mesajı çıkıyor; girilen son aralık da silinebiliyor.
- Grup takvimi eklendi (`frontend/events/group-calendar.js`): ay görünümünde kimin hangi
  gün müsait olduğu, seçilen günde kişi kişi saatler, çakışan saatler ve grubun seçtiği
  etkinlikler. Çakışmalar herkesin müsaitlik girmesini beklemeden, iki kişiden itibaren çıkıyor.
- "Benim takvimim" artık favorilerin yanında grupların seçtiği etkinlikleri ve kendi
  müsaitliklerimizi de gösteriyor.
- Grup kurulduktan sonra da üye değişebiliyor: sahibi davetle yeni üye ekliyor, üyeyi
  çıkarabiliyor; diğer üyeler gruptan ayrılabiliyor. Çıkan üyenin müsaitlikleri siliniyor.
- Yeni uçlar: `GET /api/groups/{id}/calendar`, `GET /api/users/me/group-calendar`
  (`app/api/routes/group_calendar.py`), `DELETE /api/groups/{id}/members/{user_id}`
  (`app/api/routes/group_members.py`). 13 backend, 4 JavaScript testi eklendi.
- Haritaya "Gezilecek yerler" katmanı eklendi: Anıtkabir, Ankara Kalesi, Hamamönü gibi 17 yer,
  etkinliklerden farklı sarı kare simgeyle. Tıklayınca kısa bilgi, resmî sayfa ve yol tarifi
  çıkıyor; başta kapalı, sol panelden açılıyor. Veri `frontend/js/ankara-places.js` dosyasında, etkinlik
  tablosunda değil; takvim, "Yaklaşan" ve öneriler etkilenmiyor.
- Ana sayfada Fırsatlar'a bu katmanı açan "Ankara klasikleri" kartı eklendi.

### 19 Aralık 2026 · Seray
- Etkinlik ekleme/düzenleme/silme (`POST/PATCH/DELETE /api/events`) artık sadece
  yöneticiye açık; önceden girişsiz herkes etkinlik ekleyip silebiliyordu.
  - `users.is_admin` alanı eklendi. Var olan `dev.db`'ler bozulmasın diye
    `app/core/schema_upgrade.py` uygulama açılırken eksik sütunu `ALTER TABLE`
    ile ekliyor (veri silinmez, tekrar çalışınca bir şey yapmaz).
  - `app/api/deps.py` → `require_admin`: girişsiz `401`, yönetici değilse `403 FORBIDDEN`.
    Elifnaz'ın `events.py` dosyasında sadece üç uç dekoratörüne eklendi.
  - `scripts/make_admin.py <email>` ile kullanıcıya yetki verilir; `seed_demo`
    `admin@demo.com` yönetici hesabını da oluşturuyor. `/users/me` artık `is_admin` döndürüyor.
  - `tests/test_admin.py`: 8 test (401/403/admin akışı, yetki geri alma, okuma uçları
    herkese açık, eski DB'ye sütun ekleme).

### 17 Aralık 2026 · İrem
- İki yeni gerçek veri kaynağı eklendi (kullanıcı isteği: "Ankara Devlet
  Operası'nın, CSO'nun etkinlikleri de gözüksün"):
  - `app/scrapers/opera_scraper.py`: operabale.gov.tr'nin genel kullanıma açık
    JSON API'si (`apimain.operabale.gov.tr`) — 38 Ankara opera/bale gösterimi.
  - `app/scrapers/cso_scraper.py`: csoadaankara.gov.tr/tr/Event (düz HTML) —
    78 CSO Ada Ankara etkinliği.
  - İkisinde de fiyat yok (bilet satışı biletinial.com'da); `price` boş.
  - Bulunan hata: opera API'sindeki bilet linki esere ait (tarihten bağımsız),
    aynı eserin farklı tarihli gösterimleri kopya sanılıyordu — source_url'e
    tarih eklenerek düzeltildi.
  - Bulunan hata: Python'un `casefold()`'u Türkçe büyük İ/I'yı doğru çevirmediği
    için bale sınıflandırması hiç tetiklenmiyordu ("FINDIKKIRAN" → "Opera"
    kalıyordu) — Türkçe-duyarlı normalizasyonla düzeltildi.
  - `scripts.geocode_venues` ile yeni mekanlara koordinat tamamlandı; CSO Ada
    Ankara'nın farklı salonları zaten bilinen bina koordinatına eşlendi.
  - Toplam gerçek etkinlik: 362 (Biletix) + 78 (CSO) + 38 (Opera/Bale) = **478**.

### 17 Aralık 2026 · Seray
- Sitenin yazı tipi değiştirildi: başlıklar **Outfit**, metinler **DM Sans**
  (önceki Newsreader + Plus Jakarta Sans yerine). İkisi de Türkçe karakterleri
  (ğ, ş, ı, İ) tam destekliyor. Yazı tipi tanımları `home.css`,
  `css/rota-theme.css`, `search/map.css` (CSS değişkenleri) ile `js/site-nav.css`
  ve `search/map-shared.css` içinde güncellendi; tüm sayfalar aynı fontu kullanıyor.
- Tarayıcı önbelleği eski CSS'i göstermesin diye değişen CSS dosyalarının
  `?v=` sürüm etiketi `20261217-1` yapıldı.

## 3. Hafta

### 13 Aralık 2026 · İrem (2)
- **Düzeltme:** "724 gerçek etkinlik" sayısı yanlıştı — Biletix sitemap'i aynı
  etkinliği hem `/tr/` hem `/en/` URL'siyle (aynı ID, farklı dil) listeliyordu,
  `find_existing_event` tam URL eşleşmesine baktığı için bunlar ayrı etkinlik
  sanılıp 2 kez kaydediliyordu. Gerçek sayı **362**. `get_event_urls` artık
  Biletix ID'sine göre tekilleştiriyor (`/tr/` tercih edilir); veritabanındaki
  362 kopya satır silindi (hiçbirinde favori/puan/etkileşim yoktu, güvenliydi).
- Scraper artık fiyat (`offers.price/priceCurrency`) ve mekân koordinatını
  (`location.geo`) da Biletix'in kendi JSON-LD verisinden çekiyor — ayrı bir
  OpenStreetMap aramasına gerek kalmadan. Sonuç: 362 etkinlikten ~357'sinde
  fiyat, **362'sinde de koordinat** var (%100 — önceki OSM denemesi sadece
  42/58 mekanı bulabilmişti).
- `/api/events` liste yanıtına `price` eklendi (detay endpoint'inde vardı,
  listede eksikti); etkinlik kartlarında fiyat gösteriliyor.
- Takvimdeki yoğun ay kesilmesi (`limit=100` tek istek) düzeltildi: `map.js`
  gibi `meta.total`'a ulaşana kadar sayfalanıyor.
- Etkinlik listesine (`events/index.html`) "Daha fazla göster" sayfalaması
  eklendi — önceden sabit `limit=10` ile sadece ilk sayfa gösteriliyordu.
- Haritadaki "Popüler" sekmesi gerçek veride hiç favori olmadığı için
  "henüz yeterli veri yok" diyordu (kod doğruydu, veri eksikti) — birkaç
  gösterişlik kullanıcı/favori eklenerek sinyal oluşturuldu. "Ücretsiz"
  sekmesi de doğru çalışıyor; gerçekten fiyatı 0 olan etkinlik yok, bu yüzden
  boş görünüyor (hata değil).

### 13 Aralık 2026 · İrem
- Scraper'ın gerçek veri kapsamı düzeltildi: `get_event_urls` artık şehri URL'den
  (Biletix URL'leri her zaman şehirle bitiyor) önceden filtreleyebiliyor;
  `main()` sitemap'teki rastgele ilk 50 URL yerine "ankara" ile biten tüm
  URL'leri (742 adet) tarıyor. Önceden sadece 11 gerçek Ankara etkinliği
  bulunuyordu (rastgele örneklemden şans eseri); tam taramada 713 yeni
  etkinlik eklendi, toplam 724 gerçek etkinlik.
- Eksik scraper bağımlılıkları (`requests`, `beautifulsoup4`, `lxml`)
  `backend/requirements.txt`'e eklendi — önceden projeyi sıfırdan kuran biri
  scraper'ı çalıştıramıyordu.
- Not: scraper mekân koordinatı (lat/lng) çekmiyor; gerçek etkinlikler liste
  ve takvimde görünüyor ama harita sayfasında pin olarak görünmüyor.

### 11 Aralık 2026 · Seray (2)
- Üst menü bütün sayfalarda tek tip: tek kaynak `frontend/js/site-nav.js` (+ `site-nav.css`). Aynı marka
  (Rota Ankara → ana sayfa), aynı sıra (Harita, Liste, Takvim, Senin için/Popüler, Profilim), aynı aktif sayfa
  vurgusu ve giriş/çıkış alanı. Bağlantılar script'in kendi adresinden hesaplanıyor, her klasör derinliğinde çalışır.
- Ana sayfa (`index.html`, `home.js`, `home.css`) ve harita (`search/map.html`, `map.js`, `map.css`) kendi
  üst barlarını bıraktı. Ana sayfada menünün altında yalnızca bölüm bağlantıları + Kaydedilenler şeridi kaldı;
  haritada filtre butonu + arama şeridi menünün altında (yükseklik `--site-nav-h` ile hesaplanıyor).
- Mobil (≤760px): bağlantılar "Menü" butonuyla açılan panelde, Giriş Yap / Çıkış her zaman görünür; 390px'te taşma yok.
- Menü yazı tipi/satır aralığı sayfa CSS'inden bağımsız (takvim ve liste sayfasında markanın satır aralığı farklıydı).
- İki harita aynı görünüyor: yeni ortak dosyalar `frontend/search/map-shared.js` (altlık + sadeleştirme, ilçe
  yoğunluk stili, mekân işareti, küme) ve `map-shared.css` (yoğunluk renkleri, işaret/küme stilleri). Harita sayfası
  (`map.js`, `map.css`) ve ana sayfa haritası (`home.js`, `home.css`) bunları kullanıyor; ana sayfadaki eski
  "pin-pill" işaretleri kaldırıldı. Ana sayfa haritası artık tüm Ankara'yı gösteriyor, ilçeler yoğunluğa göre
  renkli, ilçeye tıklayınca o ilçe seçiliyor; "Haritada keşfet" harita sayfasını açıyor.
- Ana sayfadaki menü altı şerit (Öne çıkanlar / Fırsatlar / Etkinlikler / Kaydedilenler / Haritada keşfet) ikinci bir
  menü gibi görünüyordu, kaldırıldı. "Haritada keşfet" ve "Kaydedilenler" hero bölümüne taşındı. Artık her sayfada tek menü var.
- Menünün yazı rengi sayfa gövdesinden geliyordu (ana sayfada farklı siyah); site-nav.css'te sabitlendi. Aktif sayfanın kalın
  yazısı diğer bağlantıları 1px kaydırıyordu; kalın hâlin yeri baştan ayrıldı. Ana sayfa ile takvimdeki menü artık birebir aynı.
- Ana sayfa haritasında bir mekâna tıklanınca açılan kart yalnızca ilk etkinliği büyük gösteriyordu (diğerleri altta küçük
  satırlardı). Kart artık mekân adı + "Bu mekânda N etkinlik" başlığıyla o mekândaki bütün etkinlikleri aynı şekilde listeliyor;
  her satır detayı açıyor (`home.js` selectVenue, `home.css` .pin-event). Harita sayfası zaten mekânın bütün etkinliklerini
  sağ panelde/alt listede gösteriyordu.
- Tarayıcı önbelleği eski dosyayı göstermesin diye bütün sayfalarda yerel css/js bağlantılarına `?v=20261211-9` eklendi
  (dosya değişince bu sayı artırılmalı). HTML'in kendisi de önbellekten gelebildiği için önbelleksiz yerel sunucu eklendi:
  `python3 frontend/dev_server.py` (`python3 -m http.server 5500` yerine, aynı adres).

### 11 Aralık 2026 · Seray
- Öneri motoru ölçüldü: `backend/app/services/evaluation.py` (precision@k, recall@k, hit rate@k; favorilerin
  %30'unu gizleyip öneride yakalanıyor mu bakar) ve `backend/scripts/evaluate_recommender.py` (sentetik
  80 kullanıcı ile Rastgele / Popüler / İçerik tabanlı / Hibrit karşılaştırması). Hibrit motor ilk 10 öneride
  gizlenen favorilerin %60'ını yakalıyor (rastgele %20). Sonuçlar ve yorum: `docs/oneri-degerlendirme.md` (rapor bölümü).
- `recommend()`'a `use_collaborative` seçeneği eklendi (sadece değerlendirme için; varsayılan davranış aynı).
- Yeni uç: `GET /api/users/me/ratings` (puanlanan etkinlikler). API sözleşmesi güncellendi.
- Profil sayfası: `frontend/user/profile.html` (+ `profile.js`): ad ve ilçe düzenleme, ilgi alanları özeti,
  favoriler (favoriden çıkarma, yıldızla puanlama) ve puanlananlar. Üst menüde "İlgi alanlarım" yerine "Profilim".
- Giriş, kayıt, ilgi alanı ve "Senin için" sayfaları Rota Ankara görünümüne geçti (`css/rota-theme.css`);
  kartlar liste sayfasıyla aynı yapıda, ortak kart kodu `frontend/user/event-card.js`.
- `requirements.txt`: SQLAlchemy 2.1.10 (Python 3.15'te 2.0.36 çalışmıyordu).
- Testler: `tests/test_evaluation.py` (4), `test_personalization.py`'ye 2 test.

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
### 13 Aralık 2026 · Elifnaz

**Gerçek etkinlik verilerinin entegrasyonu**
- Biletix ve Çankaya Belediyesi scraper'ları geliştirildi.
- Çankaya Belediyesi'nden yeni etkinlikler veritabanına aktarıldı.
- Etkinlik API'sine Ankara konumu, geçerli kaynak URL'si ve etkinlik tarihine dayalı filtreleme uygulandı.
- Geçmiş veya geçersiz kaynak bağlantısına sahip etkinliklerin listelenmesi engellendi.
- Etkinlik listeleme sayfasında 9 gerçek etkinliğin başarıyla görüntülendiği doğrulandı.

**Frontend geliştirmeleri**
- `frontend/events/script.js` dosyasında etkinlik kartları düzenlendi.
- Başlangıç ve bitiş tarihi bulunan etkinlikler için tarih aralığı gösterimi eklendi.
- Etkinlik görsellerinin ve bilgilerinin API üzerinden doğru şekilde görüntülendiği kontrol edildi.
- Ana sayfadaki etkinlik sorgularından birine `live_only=true` parametresi eklendi.

**Otomatik etkinlik güncelleme sistemi**
- `backend/app/scheduler.py` dosyası oluşturuldu.
- APScheduler kullanılarak 6 saatlik etkinlik güncelleme zamanlaması tanımlandı.
- Biletix ve Çankaya scraper'larının sıralı çalışması sağlandı.
- Scraper'lardan biri hata verdiğinde diğerinin çalışmaya devam etmesini sağlayan hata yönetimi eklendi.
- Zamanlayıcı yapılandırması ve hata toleransı test edildi.

**API ve testler**
- Arama API'sine isteğe bağlı `live_only` parametresi eklendi.
- Mevcut arama testleriyle uyumluluk korundu.
- `python -m pytest -q` sonucunda 77 test başarıyla tamamlandı.
- Etkinlik API'sinin HTTP 200 yanıtı verdiği doğrulandı.
- `git diff --check` ile kod biçim kontrolü başarıyla tamamlandı.

**Git**
- Branch: `feature/event-discovery`
- Değişiklikler yerel ortamda hazırlandı.
- Yeni commit ve push henüz yapılmadı.

**Devam edilecek işler**
- Ana sayfa, arama, harita ve takvim modüllerinin canlı veri entegrasyonunu ekip ile doğrulamak.
- Otomatik güncelleme sisteminin sürekli çalışacağı ortamı yapılandırmak.
- Değişiklikleri gözden geçirerek GitHub'a göndermek.
- Ekip modülleriyle son entegrasyon kontrollerini tamamlamak.


---

### 19 Aralık 2026 · Elifnaz

**GitHub ve ekip entegrasyonu**
- `origin/main` üzerindeki güncel ekip geliştirmeleri `feature/event-discovery` branch'ine entegre edildi.
- Birleştirme çakışmaları giderildi ve mevcut yerel geliştirmeler korundu.
- Güncel veritabanı yapısı ve etkinlik API'si kontrol edildi.

**Etkinlik arama ve filtreleme**
- Etkinlik listeleme sayfasındaki arama sorunları giderildi.
- SQLite için Türkçe karakter normalizasyonu geliştirildi.
- Türkçe büyük/küçük harf duyarsız arama desteği sağlandı.
- Geçmiş, devam eden ve gelecekteki etkinliklerin filtrelenmesi düzenlendi.
- Arama API'sine isteğe bağlı `active_only` parametresi eklendi.
- Mevcut API davranışı ve doğal dil aramasıyla geriye dönük uyumluluk korundu.

**Ana sayfa entegrasyonu**
- Ana sayfadaki arama çubuğunun Türkçe karakter desteği düzeltildi.
- Ana sayfanın etkinlik havuzu ve arama sorguları aynı aktif etkinlik filtresine bağlandı.
- Devam eden etkinliklerin arama sonuçlarında görüntülenmesi sağlandı.
- Arama sonuç sayısı ile görüntülenen etkinlikler arasındaki tespit edilen tutarsızlık giderildi.

**Frontend geliştirmeleri**
- Etkinlik detay sayfasına etkinlik görseli desteği eklendi.
- Başlangıç ve bitiş tarihlerinin gösterimi düzenlendi.
- Orijinal etkinlik kaynağına yönlendirme butonu geliştirildi.
- Etkinlik listeleme sayfasına sayfalama ve daha fazla etkinlik yükleme mekanizması eklendi.
- API bağlantı hatalarında kullanıcıya hata mesajı gösterilmesi sağlandı.
- Ek etkinlik yükleme hatalarında mevcut kartların korunması sağlandı.

**Testler ve kalite kontrolü**
- Etkinlik listeleme, arama, kategori filtreleme, sayfalama ve detay API'si test edildi.
- Türkçe karakter ve aktif etkinlik filtreleri için 9 yeni arama regresyon testi eklendi.
- Arama testleri: 22/22 başarılı.
- Tüm backend testleri: 100/100 başarılı.
- Backend test süresi: 28,82 saniye.
- Starlette/AnyIO kaynaklı bir deprecation uyarısı gözlemlendi; başarısız test bulunmuyor.
- Manuel frontend arama testleri başarıyla tamamlandı.
- `git diff --check` kontrolünde tespit edilen gereksiz boşluklar temizlendi.

**Git**
- Branch: `feature/event-discovery`
- Güncel geliştirmeler yerel ortamda tamamlandı.
- Commit, push ve Pull Request işlemleri bekliyor.
- Geçici test veritabanı Git kapsamına alınmayacak.

**Tespit edilen ek sorunlar ve devam edilecek işler**
- Ana sayfadaki yatay etkinlik kaydırma bileşeninin sayfa göstergesi güncellenmiyor.
- Doğal dil aramasında hafta sonu tarih aralığının gösteriminde saat dilimi kaynaklı olabilecek tutarsızlık bulunuyor.
- Aktif etkinlik filtrelemesinin saat dilimi sınır durumları ayrıca doğrulanmalı.
- Ana sayfadaki geniş kapsamlı aramaların 100 kayıt sınırı değerlendirilmeli.
- İlgili ekip üyeleriyle kalan frontend ve entegrasyon sorunları paylaşılmalı.
- Otomatik scraper sisteminin sürekli çalışacağı ortam ayrıca doğrulanmalı.
- Son Git kontrollerinin ardından değişiklikler Pull Request üzerinden ekibe sunulmalı.


---

### 19 Aralık 2026 · Elifnaz — Windows Otomatik Veri Güncelleme

**Ekip entegrasyonu ve admin yetkilendirme**
- Güncel `origin/main` değişiklikleri `feature/event-discovery` branch'ine entegre edildi.
- Etkinlik ekleme, düzenleme ve silme işlemlerindeki admin yetkilendirme değişiklikleri kontrol edildi.
- Admin yetkilendirme testleri: 8/8 başarılı.
- Tüm backend testleri: 108/108 başarılı (30,13 saniye).
- Yerel veritabanında `users.is_admin` sütununun mevcut olduğu doğrulandı.

**Windows otomatik veri güncelleme sistemi**
- `backend/run_scraper.bat` dosyası genişletildi.
- Biletix, Devlet Opera ve Balesi, CSO Ada Ankara ve Çankaya Belediyesi scraper'ları ortak güncelleme akışına dahil edildi.
- Mekan koordinatlarını tamamlayan `scripts.geocode_venues` modülü güncelleme akışına eklendi.
- Python yorumlayıcısının doğrudan proje sanal ortamından çalıştırılması sağlandı.
- Tarih ve saat bazlı log dosyaları oluşturuldu.
- Modüllerden biri hata verdiğinde diğerlerinin çalışmaya devam etmesi sağlandı.
- Başarısız modüller için sıfırdan farklı çıkış kodu üretildi.
- Windows kaynaklı UnicodeEncodeError sorunu UTF-8 yapılandırmasıyla giderildi.
- Python çıktı tamponlaması kapatılarak canlı log takibi sağlandı.

**Windows Görev Zamanlayıcısı**
- Mevcut Ankara Event Discovery Scraper görevi güncellendi.
- Günlük çalışma saati 12:00'dan 06:00'a alındı.
- Kaçırılan görevlerin uygun koşullarda telafi edilmesi doğrulandı.
- Aynı zamanlanmış görevin eş zamanlı çalışması engellendi.
- Pilde çalışma ve uyku modundan uyandırma ayarları kontrol edildi.

**Canlı testler ve veri bütünlüğü**
- Güncelleme öncesinde SQLite veritabanı yedeklendi.
- Beş güncelleme modülünün tamamı başarıyla çalıştırıldı.
- Windows Görev Zamanlayıcısı üzerinden bütünleşik çalışma testi tamamlandı.
- LastTaskResult: 0.
- Bütünleşik çalışma süresi: yaklaşık 18 dakika 50 saniye.
- Etkinlik sayısı: 477 -> 602.
- Net etkinlik artışı: 125.
- Toplam mekan sayısı: 82.
- Koordinatı bulunan mekan sayısı: 80.
- Veritabanı bütünlük kontrolü: başarılı.
- Foreign key ihlali: 0.
- Git diff kontrolü: başarılı.

**Bilinen sınırlamalar**
- Emaar Akvaryum ve CSO Ada Ana Salon mekanlarının koordinatları bulunamadı.
- Windows otomatik güncellemesi yerel bilgisayar ve açık kullanıcı oturumuna bağlıdır.
- Merkezi sunucu üzerinde sürekli çalışan bir zamanlayıcı henüz yapılandırılmamıştır.
- Scraper çıkış kodları başarılı olsa da kaynak verilerinin doğruluğu ayrıca değerlendirilmelidir.
- APScheduler ve Windows Görev Zamanlayıcısı aynı veritabanı için eş zamanlı kullanılmamalıdır.

**Git ve devam edilecek işler**
- Branch: `feature/event-discovery`.
- Windows güncelleme geliştirmeleri yerel ortamda tamamlandı.
- Log, yedek ve test veritabanı dosyaları Git kapsamına alınmayacak.
- Otomatik etiketleme geliştirmeleri geçici olarak stash içerisinde korunmaktadır.
- Dokümantasyon ve Git işlemlerinden sonra etiketleme çalışmalarına devam edilecektir.

---

### 20 Aralık 2026 · Elifnaz — Etkinlik Veri Kalitesi ve Scraper Güvenilirliği

**Etkinlik görünürlüğü**
- Etkinlik listeleme API'sinde kaynak bilgisi kontrolleri geliştirildi.
- Demo ve sentetik etkinliklerin listelenmesi engellendi.
- Örnek kaynak bağlantısına sahip etkinlikler filtrelendi.
- Kaynak bağlantısı bulunmayan scraper kayıtları filtrelendi.
- Manuel etkinliklerin kaynak bağlantısı olmadan görüntülenmesi sağlandı.
- Ankara mekan filtresi korundu.
- Etkinlik görünürlüğü için 12 yeni regresyon testi eklendi.
- Manuel etkinlik görünürlüğü için 1 yeni admin testi eklendi.

**Çankaya Belediyesi veri kaynakları**
- HTML tabanlı ve bilet API tabanlı scraper yapıları karşılaştırıldı.
- HTML scraper içerisindeki Türkçe karakter sorunları giderildi.
- Salt okunur veri toplama testinde 43 etkinlik incelendi.
- 38 geçerli etkinlik, 5 atlanan etkinlik ve 0 başarısız işlem tespit edildi.
- İki kaynak arasında saat dilimi farklılığı tespit edildi.
- Ortak scraper entegrasyonu ekip koordinasyonuna bırakıldı.

**Biletix mükerrer etkinlik kontrolü**
- Ortak etkinlik eşleştirme fonksiyonu geliştirildi.
- Kaynak URL'si üzerinden mevcut kayıt kontrolü korundu.
- Değişen URL'ler için etkinlik kodu, başlangıç tarihi ve mekan kimliği birlikte değerlendirildi.
- Farklı tarih, etkinlik kodu, mekan ve kaynaklara ait kayıtların ayrı tutulması test edildi.
- Belirsiz etkinlik eşleşmelerinde kayıt işlemi engellendi.
- Mevcut fiyat bilgisinin korunması doğrulandı.
- Mükerrer etkinlik kontrolü için 6 yeni kalıcı test eklendi.

**Mekan normalizasyonu**
- Türkçe karakterlere duyarlı mekan adı ve şehir eşleştirmesi geliştirildi.
- Büyük-küçük harf ve gereksiz boşluk farklılıkları giderildi.
- Mevcut mekanların eksik koordinatlarının tamamlanması test edildi.
- Farklı mekan ve şehirlerin ayrı tutulması doğrulandı.
- Mekan eşleştirmesi için 5 yeni kalıcı test eklendi.
- Mevcut veritabanında Opera kaynaklı 8 eşleşen mekan kaydı tespit edildi.
- Mevcut kayıtlar üzerinde silme veya birleştirme işlemi yapılmadı.

**Biletix scraper hata yönetimi**
- Total, Created, Existing, Skipped ve Failed sayaçları eklendi.
- Güncelleme sonu sonuç raporu geliştirildi.
- Başarısız etkinliklerin kaynak URL'leri loglanmaya başlandı.
- Bağlantı, veri işleme ve SQLAlchemy hataları için hata yönetimi geliştirildi.
- Yakalanan hatalardan sonra diğer etkinliklerin işlenmesi sağlandı.
- İstekler arasındaki iki saniyelik bekleme mekanizması korundu.
- Başarısız etkinlik bulunduğunda RuntimeError üretilmesi sağlandı.
- Beklenmedik boş sitemap sonucu hata olarak değerlendirildi.
- Bilinçli limit=0 kullanımı desteklendi.
- Çalışma ve hata yönetimi için 4 yeni kalıcı test eklendi.

**Windows güncelleme sistemi doğrulaması**
- Python hata çıkış kodunun 1 olduğu doğrulandı.
- Windows batch dosyasının geçici kopyalarıyla kontrollü testler gerçekleştirildi.
- Başarılı çalışma senaryosunda çıkış kodu 0 olarak doğrulandı.
- Başarısız çalışma senaryosunda çıkış kodu 1 olarak doğrulandı.
- Biletix başarısız olduğunda diğer modüllerin çalışmaya devam ettiği doğrulandı.
- Başarısız modül ve işlem bitiş logları kontrol edildi.
- Kontrollü testlerde gerçek kaynaklara istek gönderilmedi ve mevcut veritabanı değiştirilmedi.

**Testler ve kalite kontrolü**
- Önceki backend test sayısı: 108.
- Yeni eklenen kalıcı test sayısı: 28.
- Biletix testleri: 24/24 başarılı.
- Biletix test süresi: 0,80 saniye.
- Tüm backend testleri: 136/136 başarılı.
- Backend test süresi: 183,25 saniye.
- Başarısız test sayısı: 0.
- Starlette/AnyIO kaynaklı bir deprecation uyarısı gözlemlendi.
- Git diff kontrolünde tespit edilen gereksiz satır sonu boşluğu giderildi.
- Backend README dosyası güncellendi.

**Git**
- Branch: feature/event-discovery.
- Geliştirmeler yerel çalışma ortamında tamamlandı.
- Son Git kontrolü, commit ve push işlemleri bekliyor.
- Geçici test veritabanı Git kapsamına alınmayacak.
- Otomatik etiketleme geliştirmeleri stash içerisinde korunmaktadır.

**Bilinen sınırlamalar ve devam edilecek işler**
- Yeni scraper geliştirmelerinin canlı ortamda doğrulanması.
- Otomatik etiketleme geliştirmelerinin stash üzerinden geri yüklenmesi.
- Etiketlerin veritabanına kalıcı olarak kaydedilmesi.
- Kategori sınıflandırma kurallarının geliştirilmesi.
- Etiketlerin API ve frontend entegrasyonunun tamamlanması.
- Çankaya veri kaynakları arasındaki saat dilimi farkının giderilmesi.
- Ortak scraper ve zamanlayıcı kararlarının ekip ile netleştirilmesi.
- Mevcut mükerrer mekan ve etkinlik kayıtlarının güvenli şekilde değerlendirilmesi.
- Farklı kaynaklar arasındaki mükerrer etkinlik kontrolünün geliştirilmesi.
- Eş zamanlı kayıt işlemlerinin ayrıca değerlendirilmesi.
- Son canlı sistem ve frontend kontrollerinin gerçekleştirilmesi.

### 21 December 2026 - Elifnaz - Event Discovery, Group Planning and Database Compatibility

**Event data collection and scraper reliability**

- Integrated both Cankaya Municipality API and HTML event sources.
- Normalized API timestamps from UTC to Turkey local time.
- Preserved local timestamps provided by the HTML source.
- Implemented title normalization and duplicate detection.
- Prioritized API records while using HTML data for enrichment.
- Preserved distinct event sessions and venue identities.
- Integrated automated category classification and event tagging.
- Improved scraper scheduling, logging, and failure isolation.
- Investigated Passo integration and documented HTTP 403 access restrictions.
- No access restriction bypass was attempted.

**Event discovery and filtering**

- Implemented date range, price range, and venue filters.
- Added input validation and timezone normalization.
- Preserved Ankara-only discovery and event visibility rules.
- Applied filters before pagination.
- Implemented strict and start-only availability filtering.
- Excluded missing or invalid event durations in strict mode.
- Preserved existing event listing and detail functionality.

**Numeric seat availability**

- Added total_seats and available_seats to the event model.
- Preserved sold_out status and unknown numeric seat information.
- Validated incoming seat counts and capacity consistency.
- Integrated numeric seat information into event API responses.
- Added reusable seat availability components to the frontend.
- Displayed known, unknown, and sold-out states.
- Verified desktop and mobile presentation.

**Group availability and event matching**

- Implemented common availability calculation for multiple participants.
- Supported between 2 and 50 participants.
- Supported up to 30 availability intervals per participant.
- Normalized timestamps to Turkey local time.
- Merged overlapping and adjacent availability intervals.
- Calculated common availability across all participants.
- Supported multiple disjoint common intervals.
- Implemented authenticated group availability API endpoints.
- Matched events against complete common availability windows.
- Excluded sold-out events and events with insufficient known capacity.
- Supported optional filtering for sufficient known seat availability.
- Implemented stable ordering and pagination.
- Replaced large OR expressions with a VALUES CTE and correlated EXISTS.
- Verified maximum-size requests with 1500 input intervals
  and 1451 disjoint common availability windows.
- Verified maximum-size matching on SQLite and PostgreSQL.

**Group planner frontend**

- Implemented a dedicated group planning page.
- Added navigation from the homepage.
- Supported adding and removing participants and availability intervals.
- Displayed common availability periods and total common duration.
- Displayed matching events and group seat status.
- Integrated pagination and known-seat filtering.
- Added event detail navigation.
- Improved form accessibility through unique input identifiers
  and explicit label associations.
- Verified desktop and mobile layouts in light and dark themes.

**Venue coordinate reliability**

- Implemented a shared coordinate validation service.
- Rejected missing, incomplete, non-finite, and out-of-range coordinates.
- Rejected zero-zero coordinate pairs.
- Preserved existing valid coordinates during scraper updates.
- Supported repairing missing or invalid coordinates using valid source data.
- Integrated shared validation into Biletix, CSO, and Opera scrapers.
- Returned null coordinate pairs for invalid event venue coordinates.
- Audited existing local venue coordinate data.
- Corrected selected invalid or missing local coordinates.
- Preserved existing event relationships during local corrections.
- Did not automatically merge potentially distinct venue records.
- Preserved the existing geocoding implementation owned by another team member.

**Frontend reliability and reusable components**

- Integrated reusable event tags across relevant frontend views.
- Improved shared event image validation and rendering.
- Added safe handling of unavailable or invalid image URLs.
- Avoided requests to the restricted Cankaya ticket image host.
- Preserved category-based image fallbacks where applicable.
- Integrated shared image handling into the group planner.
- Improved image dimensions and responsive presentation.
- Verified relevant homepage, event list, detail, profile,
  and group planner behavior.

**PostgreSQL and SQLite compatibility**

- Configured an isolated local PostgreSQL test database.
- Added explicit test database configuration safety checks.
- Preserved SQLite as the default automated test database.
- Updated schema upgrade Boolean defaults for database compatibility.
- Verified schema upgrades and existing record preservation.
- Identified PostgreSQL Turkish casing differences.
- Implemented Turkish-aware PostgreSQL title normalization.
- Preserved dotted and dotless I distinctions.
- Added Unicode NFC normalization.
- Enabled literal percent, underscore, and slash matching.
- Preserved the existing SQLite normalization implementation.
- Added 20 permanent search regression tests.
- Cleared temporary PostgreSQL connection environment information
  after completing PostgreSQL tests.

**Testing and verification**

| Verification | Result |
| --- | --- |
| Full SQLite backend regression | 627/627 passed |
| Selected PostgreSQL regression | 296/296 passed |
| PostgreSQL schema upgrade checks | 8/8 passed |
| Test database configuration safety checks | 20/20 passed |
| Turkish normalization diagnostic checks | 22/22 passed |
| Extended event API regression on PostgreSQL | 46/46 passed |
| Failed tests in final regression runs | 0 |

- Full SQLite regression duration: 92.33 seconds.
- Selected PostgreSQL regression duration: 73.34 seconds.
- One existing Starlette/AnyIO deprecation warning remains.
- Git diff whitespace checks passed during development.
- Diagnostic and subset test results overlap with regression coverage
  and are not counted as additional unique backend tests.

**Documentation**

- Updated event listing and availability API documentation.
- Documented group availability requests and responses.
- Documented group seat matching and pagination rules.
- Documented Turkish title search behavior.
- Documented numeric seat availability and coordinate validation.
- Updated database schema documentation.
- Documented database compatibility and regression results.
- Documented Passo access limitations.

**Known limitations**

- Passo is not integrated because direct access was restricted.
- Seat counts represent stored source information, not live reservations.
- Sufficient seat counts do not guarantee adjacent seats.
- Group availability is entered manually and calculated per request.
- Registered friend relationships, invitations, and shared calendars
  are not implemented by the group planner.
- Stored event durations may not represent actual session durations.
- Numeric coordinate validation does not guarantee physical location accuracy.
- Existing venue aliases and potential duplicates require careful review.
- Full Unicode casefold equivalence across all languages is not guaranteed.
- Full-project PostgreSQL compatibility is not claimed.

**Git and remaining integration work**

- Current branch: feature/event-availability-and-seats.
- Previous event discovery improvements were developed in earlier branches.
- Current changes have been developed and tested locally.
- Final documentation and repository review are in progress.
- Temporary databases, backups, logs, and credentials must remain
  outside version control.
- Commit, push, pull request, and team integration remain pending
  for the current development branch.

## December 22, 2026 - Elifnaz: Persistent Groups and Registered Friend Availability

**Development branch:** feature/persistent-groups

**Group management and database models**

- Implemented persistent group creation, listing, retrieval,
  renaming, and deletion.
- Introduced four SQLAlchemy database models:
  - Group
  - GroupMember
  - GroupInvitation
  - GroupMemberAvailability
- Registered the new models with the existing database metadata.
- Automatically assigned group creators as owners and first members.
- Enforced a maximum group capacity of 50 members.
- Implemented foreign key relationships and cascading deletion.
- Added uniqueness and check constraints for data integrity.
- Protected private group information through authorization checks.

**Registered user invitations**

- Implemented invitations using registered user email addresses.
- Normalized email addresses before user lookup.
- Implemented received and outgoing invitation listing.
- Implemented invitation acceptance and rejection.
- Created persistent memberships upon invitation acceptance.
- Prevented self-invitations and duplicate pending invitations.
- Prevented invitations to existing group members.
- Supported reissuing previously rejected invitations.
- Enforced recipient-only invitation responses.
- Protected concurrent invitation operations through
  transactional group-level locking.
- Verified group capacity during invitation creation and acceptance.

**Persistent member availability**

- Implemented personal availability retrieval and replacement.
- Supported up to 30 input intervals per group member.
- Validated availability interval boundaries.
- Merged overlapping, adjacent, and duplicate intervals.
- Normalized availability timestamps to UTC for storage.
- Returned availability information in Turkey local time.
- Supported clearing availability through empty replacement requests.
- Preserved valid stored availability when invalid requests were submitted.
- Isolated availability records by group and membership.
- Prevented unauthorized access and modification.
- Verified concurrent availability replacement behavior.

**Common availability calculation**

- Calculated common availability across all group members.
- Excluded pending and rejected invitations from group membership.
- Implemented member readiness and missing availability counts.
- Implemented insufficient member and waiting states.
- Supported multiple common availability intervals.
- Calculated total common availability duration.
- Preserved the privacy of individual member availability.
- Reused the existing interval intersection service.

**Group event matching**

- Refactored existing event matching into a reusable implementation.
- Preserved the original manual group planner endpoints.
- Integrated persistent group availability with event discovery.
- Matched upcoming Ankara events against complete common intervals.
- Excluded events with missing or invalid durations.
- Excluded sold-out events and insufficient known seat capacity.
- Preserved optional filtering for sufficient known seats.
- Calculated required seat counts from actual group membership.
- Preserved stable event ordering and pagination.

**Homepage search result ordering**

- Preserved backend search relevance ordering on the homepage.
- Prevented random event ordering from overriding search results.
- Preserved explicit date and price sorting options.
- Verified the search result presentation in the browser.
- Integrated the search ordering fix through pull request #27.

**API integration**

- Implemented five group management endpoints.
- Implemented five invitation management endpoints.
- Implemented four persistent availability endpoints.
- Registered the group router with the FastAPI application.
- Preserved existing manual group availability API compatibility.
- Total new authenticated endpoints: 14.

**Testing and verification**

| Verification | Result |
| --- | --- |
| Dedicated persistent group tests | 37/37 passed |
| Dedicated persistent availability tests | 38/38 passed |
| Related SQLite group regression | 166/166 passed |
| Related PostgreSQL group regression | 166/166 passed |
| Full SQLite backend regression | 742/742 passed |
| Python syntax checks | Passed |
| Dependency compatibility checks | Passed |
| Tracked Git diff whitespace checks | Passed |
| Failed tests in final regression runs | 0 |

- Added 75 dedicated automated tests.
- Verified invitation acceptance and rejection concurrency.
- Verified duplicate invitation prevention under concurrency.
- Verified concurrent acceptance near maximum group capacity.
- Verified concurrent availability replacement.
- Verified isolation between different group members.
- Verified authentication and authorization requirements.
- Verified cascading deletion and database constraints.
- Full SQLite regression duration: 152.22 seconds.
- Related PostgreSQL regression duration: 77.02 seconds.
- PostgreSQL tests used an isolated local test database.
- Temporary database connection environment information was cleared.
- Three existing FastAPI and Starlette deprecation warnings remain.
- Subset test results overlap with the full regression coverage.
- Full-project PostgreSQL compatibility is not claimed.

**Documentation**

- Documented all 14 persistent group API endpoints.
- Documented request and response structures.
- Documented authentication, authorization, and error codes.
- Updated database schema documentation for four new tables.
- Documented data integrity and concurrency behavior.
- Updated the root README with persistent group features.
- Updated regression test results and implementation limitations.

**Known limitations and remaining integration**

- Persistent group frontend integration remains pending.
- Personal calendar synchronization remains pending.
- Group event selection and calendar persistence are not implemented
  in the current branch.
- Interest-based group recommendation ranking is a separate
  team integration task.
- Invitations are in-application records, not external emails.
- Group member removal and invitation cancellation are not implemented.
- Reissued invitations reuse their existing identifiers.
- The initial implementation required additional invitation version
  validation; this issue was resolved in the subsequent security update.
- Event matching depends on stored event durations and seat information.
- Event matching does not guarantee reservations or adjacent seats.
- The initial persistent group implementation was committed
  and pushed as commit 42c8377.
- Final documentation updates, pull request, and team
  integration remain pending.
- Temporary databases, credentials, backups, and logs must remain
  outside version control.

## December 22, 2026 - Elifnaz: End-to-End Persistent Group Verification

**Development branch:** feature/persistent-groups

**Isolated HTTP testing**

- Started a separate FastAPI server on port 8001.
- Used a temporary SQLite database isolated from development data.
- Disabled the embedding backend for deterministic testing.
- Registered three controlled test accounts.
- Verified group creation, ownership, and membership.
- Verified invitation creation, retrieval, and acceptance.
- Verified personal availability submission for both group members.
- Verified waiting and ready states for common availability.
- Calculated a common availability window of 180 minutes.

**Controlled event matching**

- Created ten controlled event records.
- Verified three eligible events with default seat filtering.
- Verified two eligible events with strict known-seat filtering.
- Excluded events outside the common availability window.
- Excluded sold-out events and insufficient seat capacity.
- Excluded missing and zero-duration events.
- Excluded events outside Ankara.
- Verified chronological ordering and stable pagination.
- Verified consistent results for both group members.
- Verified that outsiders cannot access group event results.

**Security and edge-case verification**

| Verification | Result |
| --- | --- |
| Authentication checks (401) | 3/3 passed |
| Owner permission checks (403) | 2/2 passed |
| Private resource access checks (404) | 3/3 passed |
| Invitation conflict checks (409) | 2/2 passed |
| Input validation checks (422) | 3/3 passed |
| Data preservation checks | 2/2 passed |
| Total additional checks | 15/15 passed |

- Confirmed that invalid availability requests do not overwrite
  previously stored valid availability.
- Confirmed that common availability remains unchanged after
  rejected requests.

**Restart and persistence verification**

- Gracefully stopped and restarted the isolated test server.
- Reused the same temporary database.
- Verified preservation of three users, one group, two memberships,
  one invitation, two availability intervals, and ten events.
- Revalidated group ownership and membership through HTTP requests.
- Revalidated the accepted invitation and both personal availability sets.
- Revalidated the 180-minute common availability window.
- Revalidated all three matching events and their ordering.

**Environment cleanup**

- Gracefully stopped the isolated test server.
- Verified that port 8001 was no longer listening.
- Removed the temporary test database and its dedicated folder.
- Confirmed that temporary environment variables were cleared.
- Confirmed that the main backend on port 8000 remained reachable.
- Preserved the existing untracked test.db file outside version control.

**Final E2E result**

- All 13 planned backend verification stages completed.
- No failures were observed in the completed E2E checks.
- Full SQLite automated regression: 742/742 passed.
- Related PostgreSQL automated regression: 166/166 passed.
- HTTP verification results are separate from automated pytest counts.
- Persistent group frontend integration and personal calendar
  synchronization remain pending.
- Interest-based group ranking remains a separate integration task.
- Pull request creation and final team integration remain pending.

## December 22, 2026 - Elifnaz: Invitation Version Security

**Development branch:** feature/persistent-groups

**Risk identification**

- Identified stale invitation responses affecting reissued invitations.
- Reproduced the issue through acceptance and rejection tests.
- Confirmed that both tests failed before the implementation change.

**Implementation**

- Introduced a mandatory timezone-aware invitation version payload.
- Used the existing creation timestamp as the invitation version.
- Normalized timestamps to UTC for comparison.
- Guaranteed strictly increasing timestamps for reissued invitations.
- Validated the version after acquiring the group transaction lock
  and refreshing the invitation record.
- Returned HTTP 409 with STALE_INVITATION for outdated requests.
- Preserved invitation status and membership after stale requests.
- Preserved existing endpoint URLs and the database schema.

**Additional automated tests**

- Two stale invitation response tests.
- Ten invalid request payload scenarios.
- Two current reissued invitation response scenarios.
- One timezone equivalence test.
- One monotonic version test with a backwards system clock.

| Verification | Result |
| --- | --- |
| Additional invitation security tests | 16/16 passed |
| Dedicated persistent group tests | 53/53 passed |
| Dedicated persistent availability tests | 38/38 passed |
| Related SQLite group regression | 182/182 passed |
| Related PostgreSQL group regression | 182/182 passed |
| Full SQLite backend regression | 758/758 passed |
| Dependency compatibility | Passed |
| Git diff whitespace validation | Passed |
| Failed tests in latest regression runs | 0 |

- Total dedicated persistent group and availability tests: 91.
- Full SQLite regression duration: 318.45 seconds.
- Related PostgreSQL regression duration: 89.43 seconds.
- Three existing FastAPI and Starlette deprecation warnings remain.
- PostgreSQL tests used the isolated event_discovery_test database.
- Temporary database connection environment information was cleared.
- Subset results overlap with the full SQLite regression.
- Full-project PostgreSQL compatibility is not claimed.

**Remaining integration**

- Frontend clients must send the original creation timestamp
  in accept and reject request bodies.
- Frontend compatibility with the updated contract remains unverified.
- Real HTTP verification of the updated contract was completed
  successfully in the subsequent verification stage.
- Personal calendar synchronization and interest-based group ranking
  remain separate integration tasks.
- Final commit, push, pull request, and team integration remain pending.

## December 22, 2026 - Elifnaz: Invitation Security HTTP Verification

**Development branch:** feature/persistent-groups

**Isolated test environment**

- Started a separate FastAPI server on port 8001.
- Used a dedicated temporary SQLite database.
- Disabled the embedding backend for isolated testing.
- Registered three controlled accounts: Owner, Friend, and Outsider.
- Verified the temporary database path and initial empty tables.
- Corrected a stale local PowerShell database path variable
  before registering the controlled accounts.

**Invitation lifecycle verification**

- Created a group with the owner as its first member.
- Created an invitation for the Friend account.
- Rejected the original invitation.
- Reissued the invitation with the same identifier.
- Verified that the new version was strictly newer.
- Verified restoration of pending status and a null response timestamp.
- Verified that rejection and reissue did not create membership.

**HTTP security results**

| Verification | Result |
| --- | --- |
| Stale acceptance and rejection (409) | 2/2 passed |
| Invalid request payloads (422) | 10/10 passed |
| Unauthorized invitation responses (404) | 4/4 passed |
| Replayed invitation responses (409) | 2/2 passed |
| Unauthorized group access (404) | 1/1 passed |
| Total negative HTTP scenarios | 19/19 passed |
| Current invitation acceptance | Passed |
| Membership integrity | Passed |
| Invitation persistence | Passed |
| SQLite integrity check | Passed |
| Foreign key verification | Passed |

- Verified STALE_INVITATION for both stale response operations.
- Verified preservation of pending invitation state after stale,
  invalid, and unauthorized requests.
- Accepted the invitation using its current version.
- Verified correct owner and member roles.
- Verified that replayed responses did not change the accepted
  invitation or create duplicate memberships.
- Verified preservation of the original acceptance timestamp.

**Final database verification**

| Table | Record count |
| --- | --- |
| users | 3 |
| groups | 1 |
| group_members | 2 |
| group_invitations | 1 |
| group_member_availability | 0 |

- Accessed the temporary database in read-only mode.
- Confirmed the accepted invitation and its current version.
- Confirmed exactly two unique group members.
- Confirmed that the outsider had no group membership.
- Confirmed no SQLite integrity or foreign key violations.

**Safe environment cleanup**

- Gracefully stopped the isolated test server.
- Verified that port 8001 was no longer listening.
- Removed only the dedicated temporary database and folder.
- Verified that the existing root test.db SHA-256 hash was unchanged.
- Cleared known temporary authentication and verification variables.
- Confirmed that the main backend on port 8000 remained healthy.

**Final verification status**

- All planned HTTP execution and cleanup stages completed.
- HTTP verification results documented.
- All 19 negative HTTP response scenarios passed.
- Current invitation acceptance and membership verification passed.
- Full SQLite automated regression: 758/758 passed.
- Related PostgreSQL automated regression: 182/182 passed.
- Additional automated invitation security tests: 16/16 passed.
- HTTP checks are separate from automated pytest counts.
- Frontend compatibility with the updated invitation response
  contract remains unverified.
- Personal calendar synchronization and interest-based group
  ranking remain separate integration tasks.
- Final commit, push, pull request, and team integration remain pending.

## December 22, 2026 - Elifnaz: Final Scheduler Verification

**Development branch:** feature/persistent-groups

**Persistent group delivery status**

- Persistent group, invitation and shared availability
  implementation was committed and pushed in 42c8377.
- Invitation response version protection and verification
  documentation were committed and pushed in a7aea91.
- Pull request creation remains pending.
- Frontend integration and personal calendar synchronization
  remain separate integration tasks.

**Scheduler implementation review**

- Verified the shared scraper runner and platform scripts.
- Verified the APScheduler six-hour interval and
  Europe/Istanbul timezone.
- Verified max_instances=1, coalesce=True and
  misfire_grace_time=3600.
- Confirmed that the previous Windows task used
  one daily trigger.

**Real execution log review**

- Log: update_20261222_131555_806568.log
- Start: December 22, 2026, 13:15:55.
- Finish: December 22, 2026, 14:05:39.
- Duration: approximately 50 minutes.
- Database schema preparation completed successfully.
- All six modules configured at execution time completed.
- Both ERROR matches were zero-valued error counters.
- No module failure marker was found.
- Emaar Akvaryum remained without coordinates.
- The event tag backfill module was introduced
  after this execution in commit 02b3fc8.

**Controlled verification**

| Verification | Result |
|---|---|
| APScheduler checks | 9/9 passed |
| Scraper runner tests | 11/11 passed |
| Runner test duration | 0.35 seconds |
| Existing root test.db SHA-256 preservation | Passed |

- Verified the current seven-module execution order.
- Verified cross-process locking and lock recovery.
- Verified continued execution after individual failures.
- Verified successful, failed and lock-conflict exit codes.
- Verified database preparation before module execution.
- Verified that database preparation failure prevents
  scraper execution.
- Three existing dependency deprecation warnings
  were reported during pytest execution.

**Windows scheduled task configuration**

- Task name: Ankara Event Discovery Scraper.
- Exported the existing task configuration to an XML
  backup outside the repository.
- The initial update attempt returned Windows access
  denied error 0x80070005.
- Verified that the failed attempt preserved the old trigger.
- Opened an administrator PowerShell session.
- Updated the existing task to four daily triggers.
- Verified enabled triggers at 00:00, 06:00, 12:00 and 18:00.
- Verified preservation of the existing execution action,
  checked settings and task principal.
- Confirmed Ready state and zero missed runs.
- First scheduled execution: December 23, 2026, 00:00.
- No additional live scraper execution was initiated.

**Remaining verification and limitations**

- Observe the first automatic run under the new configuration.
- Verify a complete live execution of the seven-module runner.
- Central server scheduling remains unconfigured.
- Local execution depends on power and session conditions.
- Final browser verification, report, presentation and
  pull request integration remain pending.

## December 22, 2026 - Elifnaz: Team Integration and Regression Verification

**Development branch:** feature/persistent-groups

**Integration preparation**

- Scheduler documentation was committed and pushed in 56036f1.
- Reviewed incoming main branch changes through eacb9bf.
- Created a backup branch before integration.
- Completed a merge simulation without conflicts.
- Integrated main using a pending non-fast-forward merge.
- Preserved incoming manual group planner frontend changes.

**Matching behavior integration**

- Identified different event duration requirements between
  manual planning and persistent group planning.
- Preserved the incoming manual planner start-only fallback
  for events with unknown or invalid end times.
- Preserved strict full-duration matching for persistent groups.
- Added the keyword-only allow_unknown_end option to the
  shared event matching implementation.
- Enabled this option for the manual endpoint and disabled
  it for the persistent group endpoint.
- Preserved seat filtering, event visibility, pagination
  and stable ordering.
- Final team agreement on a unified duration policy remains pending.

**Test environment verification**

- The initial custom SQLite test path was rejected by the
  existing test database safety configuration.
- Retained the original conftest.py safety restrictions.
- Used the approved backend/test.db SQLite test database.
- Verified the isolated local PostgreSQL event_discovery_test database.
- Verified that the existing root test.db SHA-256 hash was unchanged.
- Development database hash verification was unavailable
  because the file was locked by another process.

**Integration regression results**

| Verification | Result | Duration |
|---|---|---|
| SQLite group integration | 187/187 passed | 119.10 seconds |
| PostgreSQL group integration | 187/187 passed | 104.24 seconds |
| Full SQLite backend regression | 763/763 passed | 213.35 seconds |
| Python dependency validation | Passed | - |
| Whitespace validation | Passed | - |
| Root database preservation | Passed | - |
| Pending merge preservation | Passed | - |

- Dedicated persistent group tests: 53.
- Dedicated persistent availability tests: 38.
- Manual availability calculation tests: 26.
- Manual availability API tests: 20.
- Manual event matching tests: 50.
- Five incoming manual event matching cases increased
  the related regression count from 182 to 187.
- The full backend regression count increased from 758 to 763.
- No automated test failures were reported.
- Three existing FastAPI and Starlette deprecation warnings remain.
- Subset regression results overlap with full-suite coverage.
- Full-project PostgreSQL compatibility is not claimed.

**Remaining delivery tasks**

- Review and stage integration documentation.
- Complete the integration merge commit and push.
- Perform final browser verification.
- Complete final report and presentation updates.
- Create the pending pull request and verify CI.
- Verify persistent group frontend integration.
- Coordinate personal calendar synchronization and
  interest-based group recommendation ranking.
- Observe the first automatic six-hour scheduled execution.
- Verify a complete live execution of the seven-module runner.


## December 22, 2026 - Elifnaz: Group Calendar, Matching and Image Reliability

### Implemented features

- Added the GroupEvent model and group_events table.
- Implemented authenticated group event selection endpoints.
- Implemented the combined personal calendar endpoint.
- Preserved owner and membership authorization.
- Added duplicate selection protection and calendar deduplication.
- Extended persistent matching to include unknown end times.
- Preserved strict matching through require_known_end.
- Added group_time_status to matching responses.
- Added one image retry before fallback.
- Integrated shared image handling into map thumbnails.
- Updated frontend cache versions.
- Reviewed the existing rating implementation without changing
  recommendation-engine behavior.

### Real-data matching investigation

The local database contained 501 upcoming Ankara events.
Only 46 had positive stored durations, while 455 had identical
start and end times.

A two-person availability window on December 23, 2026,
from 18:00 to 22:00 was evaluated.

- Previous strict policy: 0 events.
- Updated flexible policy: 8 possible events.
- All eight matches had unknown end times and seat availability.
- No source event records were modified.

### Verification before main integration

| Verification | Result |
| --- | --- |
| Full SQLite backend regression | 808/808 passed |
| Group SQLite regression | 232/232 passed |
| Dedicated group calendar tests | 43/43 passed |
| Previous PostgreSQL calendar integration | 238/238 passed |
| Frontend unit tests | 36/36 passed |
| JavaScript syntax checks | 25/25 passed |
| Controlled browser image checks | 8/8 passed |
| Python dependency check | Passed |
| Root database safety check | Passed |

Full SQLite regression duration: 318.38 seconds.
Group regression duration: 147.24 seconds.

Three existing FastAPI and Starlette deprecation warnings remain.
Subset test counts overlap with the full regression suite.

### Remaining integration verification

- Integrate the latest main branch while preserving team changes.
- Repeat regression tests after integration.
- Verify the updated matching policy on PostgreSQL.
- Verify group selection and personal calendar frontend flows.
- Display unknown time and seat information clearly.
- Confirm updated behavior on team members' environments.
- Verify the first scheduled execution under the updated schedule.

## December 22, 2026 - Elifnaz: Final Integrated Regression

### Main integration

- Created a safety backup of local commit f6e2797.
- Integrated main commit 64991ab, including PR #35.
- Preserved the incoming persistent group invitation interface.
- Resolved the map.html script reference conflict.
- Preserved shared image handling and incoming map updates.
- Verified script loading order and selected team files.
- Confirmed that no unresolved merge conflicts remain.

### Final verification results

| Verification | Result | Duration |
| --- | --- | --- |
| Full SQLite backend regression | 810/810 passed | 225.22 seconds |
| Selected PostgreSQL regression | 264/264 passed | 172.08 seconds |
| Frontend unit tests | 36/36 passed | - |
| JavaScript syntax checks | 26/26 passed | - |
| Python dependency check | Passed | - |
| Staged tree preservation | Passed | - |
| Root database preservation | Passed | - |

- Total successful automated test executions: 1110.
- No failed automated tests.
- SQLite and PostgreSQL test coverage overlaps.
- JavaScript syntax checks are counted separately.
- PostgreSQL verification covered selected modules only.
- PostgreSQL tests used the isolated event_discovery_test database.
- Three existing FastAPI and Starlette deprecation warnings remain.
- No database files or credentials were added to version control.

### Remaining delivery and team integration

- Complete the merge commit, push, and pull request.
- Verify CI before merging the pull request.
- Connect group event selection to the frontend.
- Connect the personal calendar to GET /api/users/me/calendar.
- Display group_time_status and group_seat_status appropriately.
- Verify the integrated group workflow in a real browser.
- Confirm behavior on team members' environments.
- Verify the first automatic execution under the updated schedule.
- Verify a complete live execution of the seven-module scraper runner.

## December 23, 2026 - Elifnaz: Persistent Group Planner UX

### Implementation scope

- Created feature/group-planner-ux from the integrated main branch.
- Implemented assigned group planning tasks 1, 2 and 5.
- Added a Groups section to the user profile page.
- Added direct navigation to the persistent group planner.
- Removed the legacy quick-planning frontend tab.
- Preserved the existing manual planning API for compatibility.
- Enabled automatic loading of persistent groups and invitations.
- Added an event selection button to each common availability window.
- Integrated persistent group event selection into the frontend.
- Preserved existing group owner and membership authorization.
- Left unrelated personal availability and calendar tasks unchanged.

### Event selection and interface reliability

- Retrieved all matching event pages for the selected time window.
- Applied Turkey timezone handling and interval boundary checks.
- Preserved the existing unknown-end matching policy.
- Prevented duplicate event cards across multiple API pages.
- Prevented repeated submissions while event selection is pending.
- Displayed previously selected events to group members.
- Disabled selection buttons for already saved events.
- Added stale-response guards for group switching.
- Reset event pagination state when changing groups.
- Added responsive event picker and selected-event layouts.
- Updated frontend asset cache versions.
- Preserved all existing backend implementations.

### Registered-user browser verification

- Verified the workflow with two registered test accounts.
- Verified accepted invitations and group membership.
- Verified a shared availability window of four hours.
- Initially retrieved eight possible matching events.
- Selected and saved an existing event as the group owner.
- Verified selection persistence after a hard page reload.
- Verified selected-event visibility for the second group member.
- Verified that non-owner members cannot select group events.
- Verified duplicate selection prevention in the interface.
- Verified separate event results for disjoint availability windows.
- Verified the mobile layout at a 393-pixel viewport width.
- Verified dark-theme presentation without horizontal overflow.
- Restored the original shared availability window.
- Repeated browser verification after the final JavaScript changes.
- Observed no console errors during the final browser checks.

The selected event remained in the saved group event list
after its start time passed. The upcoming matching result
count decreased from eight to seven.

### Automated verification

| Verification | Result |
| --- | --- |
| Full backend regression | 810/810 passed |
| Frontend regression | 57/57 passed |
| Dedicated group planner tests | 21/21 passed |
| Image component tests | 29/29 passed |
| Map utility tests | 7/7 passed |
| JavaScript syntax validation | Passed |
| Git whitespace validation | Passed |
| Root test database preservation | Passed |

- Total successful backend and frontend test executions: 867.
- Failed automated tests: 0.
- Backend regression duration: 296.34 seconds.
- Final frontend regression duration: approximately 236 milliseconds.
- Three existing FastAPI and Starlette deprecation warnings remain.
- Dedicated frontend test counts overlap with the frontend regression.
- Multi-page retrieval and stale picker response tests use simulated
  API responses.
- Exhaustive concurrent operation testing is not claimed.

### Scope and remaining limitations

- Event selection associates an existing event with a group.
- Event selection does not create a new source event.
- Event selection does not reserve seats or purchase tickets.
- Unknown event duration and seat availability remain possible.
- Personal calendar frontend integration remains a separate team task.
- Interest-based group recommendation ranking remains separate.
- No backend implementation changes were required for this UX update.
- Root test.db must remain excluded from version control.

### Delivery status

- Implementation and local verification completed.
- README and worklog updated.
- Commit, push, pull request, CI and main integration pending.


### Final integration with main - December 23, 2026

#### Integration scope

- Integrated origin/main at commit a7f99a9.
- Resolved five conflict blocks in two frontend files.
- Preserved the team's group calendar and member management.
- Preserved independent availability functionality.
- Preserved personal calendar and map integrations.
- Kept assigned feature development limited to tasks 1, 2 and 5.
- Added compatibility fixes to shared frontend code.
- Synchronized selected events with the group calendar.
- Added request invalidation and stale-response guards.
- Protected availability controls during loading.
- Updated frontend asset cache versions.
- Made no additional backend implementation changes.

#### Final automated verification

| Verification | Result |
| --- | --- |
| Full SQLite backend regression | 823/823 passed |
| Frontend regression | 63/63 passed |
| Total automated tests | 886/886 passed |
| JavaScript syntax validation | 32/32 passed |
| Failed automated tests | 0 |
| Unresolved merge conflicts | 0 |
| Git whitespace validation | Passed |
| Root test database preservation | Passed |

- Backend pytest duration: 289.86 seconds.
- Final frontend regression duration: 245.40 milliseconds.
- Three existing dependency deprecation warnings remain.
- Syntax checks are counted separately from automated tests.
- The latest full backend regression used isolated SQLite.

#### Final integrated browser verification

- Verified persistent group navigation from the profile.
- Verified two registered group members.
- Verified individual availability visualization.
- Verified four hours of shared availability.
- Verified previously selected event visibility.
- Selected a second event and verified immediate calendar synchronization.
- Verified availability removal without affecting the other member.
- Verified that selected events remained after availability removal.
- Restored the original 18:00-22:00 availability interval.
- Verified successful HTTP 200 availability responses.
- Observed one HTTP 401 response before successful responses.
- The exact cause of the HTTP 401 was not established.
- Member removal, departure and rapid group switching were
  not exhaustively verified in a real browser.
- Personal calendar browser verification remains outside
  the assigned feature scope.

#### Current delivery status

- Assigned tasks 1, 2 and 5 implemented.
- Main integration and conflict resolution completed locally.
- Final automated regression completed.
- Relevant browser acceptance checks completed.
- Merge commit, push, pull request and CI remain pending.
- Root test.db remains excluded from version control.
