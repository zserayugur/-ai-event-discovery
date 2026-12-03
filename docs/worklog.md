# Worklog

Ekibin yaptığı işlerin tarih sırasıyla kaydı. Her iş bittiğinde en üste yeni bir satır eklenir.
Ayrıntılar için ilgili commit'e ve `docs/` altındaki dökümanlara bakılabilir.

**Ekip:** Elifnaz (veri ve keşif) · Seray (kullanıcı ve kişiselleştirme) · İrem (akıllı arama, harita, deploy)

---

## 2. Hafta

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
- **Seray:** İş birlikçi filtreleme, frontend'de giriş, ilgi alanı seçimi ve "Senin için" ekranı
- **İrem:** Harita ekranını gerçek etkinlik verisine bağlamak, takvim görünümü, deploy ve CI
