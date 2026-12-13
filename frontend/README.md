# Frontend

Düz HTML + CSS + JavaScript. Sayfalar FastAPI backend'ine (`http://127.0.0.1:8000/api`) `fetch` ile bağlanır.

## Çalıştırma

1. Backend'i başlat: `cd backend && uvicorn app.main:app --reload`
2. Sayfaları VS Code Live Server (port 5500) veya XAMPP (`http://localhost/-ai-event-discovery/frontend/...`) ile aç.
   Backend CORS ayarı localhost'taki her portu kabul eder.

## Klasörler

| Klasör | Sahibi | İçerik |
|--------|--------|--------|
| `events/` | Elifnaz | Etkinlik listesi, arama/filtre, detay sayfası, ortak stil (`style.css`) |
| `user/` | Seray | Giriş, kayıt, ilgi alanı seçimi (cold start), "Senin için" önerileri, profil (favoriler ve puanlar) |
| `js/` | Ortak | `api.js`: FastAPI istemcisi (token, otomatik yenileme, hata formatı) |
| `search/` | İrem | Harita görünümü (`map.html`), takvim görünümü (`calendar.html`), doğal dil arama çubuğu |
| `prototypes/` | — | Harita prototipi (referans, gerçek veriye bağlı değil) |

## Ortak API istemcisi (`js/api.js`)

```html
<script src="../js/api.js"></script>
<script>
  const res = await Api.get("/recommendations");     // giriş varsa token'ı kendisi ekler
  await Api.post("/users/me/favorites/5");
  if (!Api.isLoggedIn()) { ... }
  Api.requireLogin("../user/login.html");             // giriş zorunlu sayfalar için
</script>
```

Hatalar `Api.ApiError` olarak gelir: `error.status`, `error.code`, `error.message`
(backend'in `{ "error": { "code", "message" } }` formatından).

## Kullanıcı akışı (Seray)

`user/register.html` → `user/interests.html` (ilgi alanı seçimi) → `user/for-you.html`
`user/profile.html`: ad/ilçe düzenleme, ilgi alanları özeti, favoriler (çıkarma, yıldızla puanlama) ve puanlananlar.
Kullanıcı sayfaları da `css/rota-theme.css` ile harita sayfasının görünümünü kullanır; kart yapısı `user/event-card.js`'te.
Giriş yapmadan `for-you.html` açılırsa popüler etkinlikler gösterilir.
Kartlardaki "Favori", "İlgilenmiyorum" ve "Detayları Gör" butonları öneri motoruna sinyal gönderir.

## Harita ve takvim görünümü (İrem)

`search/map.html` ve `search/calendar.html`, `/api/search` endpoint'ini kullanır (kategori,
tarih aralığı, doğal dil `q` filtreleri). Harita görünümü etkinlikleri mekân koordinatında
(`event.venue.latitude/longitude`) gösterir; koordinatı olmayan etkinlikler listede ayrı
belirtilir. Ankara ilçe sınırları `js/ankara-districts.js`'ten gelir (harita prototipinden
çıkarılan paylaşılan veri). Takvim görünümü aydaki etkinlikleri günlere dağıtır; bir etkinliğe
tıklamak `events/detail.html?id=` sayfasına yönlendirir.
