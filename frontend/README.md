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
| `user/` | Seray | Giriş, kayıt, ilgi alanı seçimi (cold start), "Senin için" önerileri |
| `js/` | Ortak | `api.js`: FastAPI istemcisi (token, otomatik yenileme, hata formatı) |
| `prototypes/` | — | Harita prototipi |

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
Giriş yapmadan `for-you.html` açılırsa popüler etkinlikler gösterilir.
Kartlardaki "Favori", "İlgilenmiyorum" ve "Detayları Gör" butonları öneri motoruna sinyal gönderir.
