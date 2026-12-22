# API Sözleşmesi

> 1. hafta ortak görevi olarak taslak halinde yazıldı, proje boyunca güncellendi.
> **Son güncelleme (2026-12-22):** belge koddaki (`backend/app/api/routes/`) uçlarla
> karşılaştırılıp koda uyduruldu; yapılmayan uçlar en alttaki "Yapılmayanlar"
> bölümüne taşındı. Etkileşimli belge: backend çalışırken `http://127.0.0.1:8000/docs`.
> İlgili veri modelleri için bkz. [db-schema.md](./db-schema.md).

## Genel Kurallar

- Base URL: `/api`
- Kimlik doğrulama gereken endpoint'ler `Authorization: Bearer <token>` header'ı bekler.
- Başarılı yanıt formatı: `{ "data": ... }`; sayfalı listelerde ek olarak `"meta": { ... }`.
- Hata formatı: `{ "error": { "code": "...", "message": "..." } }`. Geçersiz istek
  gövdesi/parametresi her uçta `422 VALIDATION_ERROR` döner.
  - İstisna: `/events` uçlarının kendi hataları (404 bulunamadı, tarih kontrolü 422)
    FastAPI'nin varsayılan biçimindedir: `{ "detail": "..." }`. Ortak istemci
    (`frontend/js/api.js`) iki biçimi de okur.
- Sayfalama: `?page=1&limit=20`. Yanıtta `meta.total`, `meta.page`, `meta.limit` döner.
  - İstisna: `GET /events` sayfalamayı `pagination` alanında verir:
    `{ "page", "limit", "total", "total_pages" }`.
- Tarihler: etkinlik saatleri (`start_date`, `end_date`) Ankara yerel saatiyle ve saat
  dilimi eki olmadan döner (`"2026-12-26T20:00:00"`). İstekte saat dilimli tarih
  (örn. tarayıcının `toISOString()` çıktısı, `...Z`) gönderilebilir; sunucu Ankara
  saatine çevirir (`app/core/timeutil.py`).
- **Etkinlik özeti** (favori, öneri, arama, benzer etkinlik listelerindeki `event`):
  `id`, `title`, `category: { id, name }`, `tags: []`, `start_date`, `price`, `sold_out`,
  `rating`, `rating_count`, `image_url`, `source`,
  `venue: { id, name, address, city, latitude, longitude } | null`.

## Elifnaz — Etkinlik Verisi ve Keşif

| Method | Endpoint | Açıklama |
|--------|----------|----------|
| GET | `/events` | Ankara'daki yaklaşan etkinlikleri listeler (demo kayıtları ve kaynağı belirsiz kayıtlar hariç), `start_date`'e göre sıralı. Query: `search` (başlıkta arar), `category` (kategori **adı**), `city`, `include_past` (varsayılan `false`), `page`, `limit` (varsayılan 10, en çok 100). Her öğe etkinlik özetinden farklı olarak `category`'yi düz ad olarak verir ve `description`, `end_date`, `venue_id` içerir. Tarih, fiyat ve mekân filtreleri için `/search` kullanılır |
| GET | `/events/:id` | Etkinlik detayı: liste alanlarına ek olarak `source_url` (bilet linki). Yoksa `404` |
| POST | `/events` | Etkinlik ekle → `201`. **Sadece yönetici** (`is_admin`). Girişsiz `401 UNAUTHORIZED`, yönetici değilse `403 FORBIDDEN` |
| PATCH | `/events/:id` | Etkinliği güncelle (gönderilen alanlar). **Sadece yönetici**, hatalar `POST` ile aynı |
| DELETE | `/events/:id` | Etkinliği sil → `204`. **Sadece yönetici**, hatalar `POST` ile aynı |
| GET | `/categories` | Kategori listesi: `[{ id, name }]`, ada göre sıralı |

Mekân bilgisi ayrı uçtan değil, her etkinliğin `venue` alanından gelir.

## Seray — Kullanıcı ve Kişiselleştirme

Kimlik doğrulama JWT ile yapılır: `access_token` (30 dk) ve `refresh_token` (7 gün).
Şifreler bcrypt ile hash'lenir, en az 8 karakter olmalıdır.

**Yönetici (admin):** `users.is_admin` alanı `true` olan kullanıcı etkinlik ekleyip
düzenleyebilir ve silebilir. Kayıtta her kullanıcı `false` başlar; yetki API'den
verilemez, backend klasöründe `python -m scripts.make_admin <email>` ile açılır
(`--remove` ile geri alınır). Demo verisinde `admin@demo.com` / `demo1234` yöneticidir.
Yeni uçlarda kullanmak için: `dependencies=[Depends(require_admin)]` (`app/api/deps.py`).

| Method | Endpoint | Açıklama |
|--------|----------|----------|
| POST | `/auth/register` | Kayıt. Body: `email`, `password`, `name` → `201`, `{ user, access_token, refresh_token }`. Hata: `409 EMAIL_TAKEN` |
| POST | `/auth/login` | Giriş. Body: `email`, `password` → `{ user, access_token, refresh_token }`. Hata: `401 INVALID_CREDENTIALS` |
| POST | `/auth/refresh` | Body: `refresh_token` → yeni `access_token`. Hata: `401 INVALID_TOKEN` |
| POST | `/auth/logout` | Çıkış → `204` |
| GET | `/users/me` | Profil bilgisi (`onboarding_done` ve `is_admin` dahil) |
| PUT | `/users/me` | Profil güncelleme. Body: `name`, `district` |
| GET | `/users/me/interests` | İlgi alanlarını getirir: `data` doğrudan liste, `[{ id, name, weight }]`, ağırlığa göre sıralı |
| PUT | `/users/me/interests` | İlgi alanlarını günceller (cold start ekranı). Body: `category_ids: []` (en az bir) → `onboarding_done = true` olur, güncel liste döner. Hata: `422 UNKNOWN_CATEGORY` |
| GET | `/users/me/favorites` | Favori etkinlikler (etkinlik özeti listesi, sayfalı: `meta`), en son eklenen üstte. Query: `page`, `limit` (varsayılan 20) |
| POST | `/users/me/favorites/:eventId` | Favoriye ekle → `201`, `{ event_id, favorite: true }`. Zaten favoriyse hata vermez. Hata: `404 EVENT_NOT_FOUND` |
| DELETE | `/users/me/favorites/:eventId` | Favoriden çıkar → `204` |
| POST | `/events/:id/rating` | Etkinliği puanla (tekrar puanlamak öncekini değiştirir). Body: `rating: 1-5` → `{ event_id, rating }`. Hata: `404 EVENT_NOT_FOUND` |
| GET | `/users/me/ratings` | Puanlanan etkinlikler (profil sayfası), en son puanlanan üstte. Her öğe: `{ event, rating, rated_at }` |
| POST | `/interactions` | Örtük geri bildirim. Body: `event_id`, `type` (`view`, `click`, `dismiss`, `ticket_click`) → `202`, gövdesiz. `dismiss` verilen etkinlik bir daha önerilmez |
| GET | `/recommendations` | "Senin için önerilenler". Giriş isteğe bağlı. Query: `limit` (varsayılan 20, en çok 50). Her öğe: `{ event, score, reason }`. Hibrit öneri: içerik tabanlı (ilgi alanı + favori/puan/tıklama kategorileri) + kullanıcı tabanlı iş birlikçi filtreleme (`app/services/collaborative.py`, `reason: "Benzer zevkteki kullanıcılar beğendi"`). Yapay zeka katmanı (`app/services/embeddings.py`): kullanıcının beğendiği etkinliklerin çok dilli dil modeliyle çıkarılan anlam vektörlerinden bir zevk profili kurulur, adaylar bu profile benzerlikle de puanlanır (`reason: "Beğendiğin “X” etkinliğine benziyor"`). Giriş yapılmamışsa veya hiç sinyal yoksa popüler ve yakın tarihli etkinlikler döner (cold start) |

## İrem — Akıllı Arama ve Etkileşim

| Method | Endpoint | Açıklama |
|--------|----------|----------|
| GET | `/search` | Anahtar kelime + filtre (`category_id`, `date_from`, `date_to`, `price_min`, `price_max`, `active_only`, `page`, `limit`) bazlı arama. `/events`'ten farklı olarak geçmiş etkinlikleri de kapsar; yalnızca bitmemiş etkinlikler için `active_only=true` veya `date_from` verilir. `q` ayrıca doğal dil olarak okunur (örn. "bu hafta sonu ucuz bir konser"); kural tabanlı ayrıştırıcı (`app/services/query_parser.py`) buradan filtre çıkarır. Açık query parametreleri her zaman önceliklidir. Filtrelerden sonra kalan serbest metin anlam vektörleriyle de eşlenir: kelimesi geçmeyen ama anlamca yakın etkinlikler de döner, sonuçlar alakaya göre sıralanır. Yanıt: sayfalı `events` listesi + `meta.parsed_filters` (doğal dilden anlaşılan filtreler, şeffaflık için) + `meta.ranking` (`"semantic"` alaka sırası, `"keyword"` anlam katmanı kapalıyken kelime eşleşmesi ve tarih sırası, serbest metin yoksa `null`) |
| GET | `/events/:id/similar` | Benzer etkinlikler ("bunu sevenler şunu da sevdi"). İş birlikçi filtreleme (`app/services/similarity.py`): etkinliği favorileyen/yüksek puanlayan/bilet linkine tıklayan kullanıcıların beğendiği diğer etkinlikler sıralanır. Anlam katmanı açıkken içerik benzerliği de puana katılır (`reason: "Konusu ve tarzı benziyor"`); aynı gösterinin başka seansları listelenmez. Anlam katmanı kapalıyken sinyal yoksa (cold start) aynı kategorideki en yakın tarihli etkinliklere düşülür. Query: `limit` |

## Diğer

| Method | Endpoint | Açıklama |
|--------|----------|----------|
| GET | `/health` | Sağlık kontrolü → `{ "data": { "status": "ok" } }` |

## Yapılmayanlar

İlk taslakta planlanan ama proje süresince yapılmayan uçlar (kodda yoktur):

- `GET /venues`, `GET /venues/:id`: mekân bilgisi etkinliklerin `venue` alanında geldiği için gerek kalmadı.
- `GET /events` için `date_from`, `date_to`, `price_min`, `price_max`, `venue_id` filtreleri: bu filtreler `/search`'te var.
- Bildirimler: `GET /notifications`, `POST /notifications/subscribe`, `PUT /notifications/:id/read`.

## Açık Sorular

- ~~`search` endpoint'i `events` listelemesiyle aynı response şemasını mı kullanacak, yoksa ek alanlar (`relevance_score` vb.) içerecek mi?~~ → Aynı `EventSummaryOut` listesi + `meta.parsed_filters` (ek alan, `relevance_score` yok — sıralama şimdilik `start_date`'e göre).
  → (2026-12-21, Seray) Serbest metin varken anlamsal arama sonuçları alakaya göre sıralar; hangisinin kullanıldığı `meta.ranking` alanında. `relevance_score` hâlâ yok.
- Harita görünümü için `/events` yanıtında `venue.lat`/`venue.lng` her zaman dolu gelecek mi, yoksa ayrı bir `/events/map` endpoint'i mi gerekir?
  → (2026-12-10, Seray) Ayrı endpoint gerekmedi: harita `/search` sonuçlarındaki `venue.latitude`/`venue.longitude` alanlarını kullanır, koordinatı boş olan etkinlikleri haritaya koymaz. Etkinlik özetine (`EventSummaryOut`) isteğe bağlı `source` alanı eklendi (`"Biletix"`, `"demo"`...); harita demo kayıtları "Demo" olarak işaretler. Scraper'ın eklediği mekânlarda koordinat henüz yok.
- ~~Token tipi: JWT mi, session mı?~~ → JWT (access + refresh token), bkz. Seray bölümü.
