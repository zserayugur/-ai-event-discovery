# API Sözleşmesi (Taslak)

> Bu doküman 1. hafta ortak görevi kapsamında hazırlanan bir **taslaktır**. Ekip
> toplantısında gözden geçirilip onaylandıktan sonra nihai hale gelecektir. İlgili
> veri modelleri için bkz. [db-schema.md](./db-schema.md).

## Genel Kurallar

- Base URL: `/api`
- Kimlik doğrulama gereken endpoint'ler `Authorization: Bearer <token>` header'ı bekler.
- Başarılı yanıt formatı: `{ "data": ..., "meta": { ... } }`
- Hata formatı: `{ "error": { "code": "...", "message": "..." } }`
- Liste endpoint'leri sayfalama kullanır: `?page=1&limit=20`, yanıtta `meta.total`, `meta.page`, `meta.limit` döner.

## Elifnaz — Etkinlik Verisi ve Keşif

| Method | Endpoint | Açıklama |
|--------|----------|----------|
| GET | `/events` | Etkinlikleri listeler. Query: `category`, `city`, `date_from`, `date_to`, `price_min`, `price_max`, `venue_id`, `page`, `limit` |
| GET | `/events/:id` | Etkinlik detayı |
| POST | `/events` | Etkinlik ekle → `201`. **Sadece yönetici** (`is_admin`). Girişsiz `401 UNAUTHORIZED`, yönetici değilse `403 FORBIDDEN` |
| PATCH | `/events/:id` | Etkinliği güncelle (gönderilen alanlar). **Sadece yönetici**, hatalar `POST` ile aynı |
| DELETE | `/events/:id` | Etkinliği sil → `204`. **Sadece yönetici**, hatalar `POST` ile aynı |
| GET | `/categories` | Kategori listesi |
| GET | `/venues` | Mekân listesi |
| GET | `/venues/:id` | Mekân detayı |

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
| GET | `/users/me/interests` | İlgi alanlarını getirir: `{ categories: [{ id, name, weight }] }` |
| PUT | `/users/me/interests` | İlgi alanlarını günceller (cold start ekranı). Body: `category_ids: []` → `onboarding_done = true` olur |
| GET | `/users/me/favorites` | Favori etkinlikler (Elifnaz'ın event özet formatıyla, sayfalı) |
| POST | `/users/me/favorites/:eventId` | Favoriye ekle → `201` |
| DELETE | `/users/me/favorites/:eventId` | Favoriden çıkar → `204` |
| POST | `/events/:id/rating` | Etkinliği puanla. Body: `rating: 1-5` |
| GET | `/users/me/ratings` | Puanlanan etkinlikler (profil sayfası), en son puanlanan üstte. Her öğe: `{ event, rating, rated_at }` |
| POST | `/interactions` | Örtük geri bildirim. Body: `event_id`, `type` (`view`, `click`, `dismiss`, `ticket_click`) → `202` |
| GET | `/recommendations` | "Senin için önerilenler". Query: `limit`. Her öğe: `{ event, score, reason }`. Hibrit öneri: içerik tabanlı (ilgi alanı + favori/puan/tıklama kategorileri) + kullanıcı tabanlı iş birlikçi filtreleme (`app/services/collaborative.py`, `reason: "Benzer zevkteki kullanıcılar beğendi"`). Yapay zeka katmanı (`app/services/embeddings.py`): kullanıcının beğendiği etkinliklerin çok dilli dil modeliyle çıkarılan anlam vektörlerinden bir zevk profili kurulur, adaylar bu profile benzerlikle de puanlanır (`reason: "Beğendiğin “X” etkinliğine benziyor"`). Giriş yapılmamışsa veya hiç sinyal yoksa popüler ve yakın tarihli etkinlikler döner (cold start) |

## İrem — Akıllı Arama ve Etkileşim

| Method | Endpoint | Açıklama |
|--------|----------|----------|
| GET | `/search` | Anahtar kelime + filtre (`category_id`, `date_from`, `date_to`, `price_min`, `price_max`, `page`, `limit`) bazlı arama. `q` ayrıca doğal dil olarak okunur (örn. "bu hafta sonu ucuz bir konser"); kural tabanlı ayrıştırıcı (`app/services/query_parser.py`) buradan filtre çıkarır. Açık query parametreleri her zaman önceliklidir. Filtrelerden sonra kalan serbest metin anlam vektörleriyle de eşlenir: kelimesi geçmeyen ama anlamca yakın etkinlikler de döner, sonuçlar alakaya göre sıralanır. Yanıt: sayfalı `events` listesi + `meta.parsed_filters` (doğal dilden anlaşılan filtreler, şeffaflık için) + `meta.ranking` (`"semantic"` alaka sırası, `"keyword"` anlam katmanı kapalıyken kelime eşleşmesi ve tarih sırası, serbest metin yoksa `null`) |
| GET | `/events/:id/similar` | Benzer etkinlikler ("bunu sevenler şunu da sevdi"). İş birlikçi filtreleme (`app/services/similarity.py`): etkinliği favorileyen/yüksek puanlayan/bilet linkine tıklayan kullanıcıların beğendiği diğer etkinlikler sıralanır. Anlam katmanı açıkken içerik benzerliği de puana katılır (`reason: "Konusu ve tarzı benziyor"`); aynı gösterinin başka seansları listelenmez. Anlam katmanı kapalıyken sinyal yoksa (cold start) aynı kategorideki en yakın tarihli etkinliklere düşülür. Query: `limit` |
| GET | `/notifications` | Kullanıcının bildirimleri |
| POST | `/notifications/subscribe` | Belirli bir etkinlik/kategori için hatırlatma talebi. Body: `event_id` veya `category_id`, `remind_before` |
| PUT | `/notifications/:id/read` | Bildirimi okundu işaretle |

## Açık Sorular

- ~~`search` endpoint'i `events` listelemesiyle aynı response şemasını mı kullanacak, yoksa ek alanlar (`relevance_score` vb.) içerecek mi?~~ → Aynı `EventSummaryOut` listesi + `meta.parsed_filters` (ek alan, `relevance_score` yok — sıralama şimdilik `start_date`'e göre).
  → (2026-12-21, Seray) Serbest metin varken anlamsal arama sonuçları alakaya göre sıralar; hangisinin kullanıldığı `meta.ranking` alanında. `relevance_score` hâlâ yok.
- Harita görünümü için `/events` yanıtında `venue.lat`/`venue.lng` her zaman dolu gelecek mi, yoksa ayrı bir `/events/map` endpoint'i mi gerekir?
  → (2026-12-10, Seray) Ayrı endpoint gerekmedi: harita `/search` sonuçlarındaki `venue.latitude`/`venue.longitude` alanlarını kullanır, koordinatı boş olan etkinlikleri haritaya koymaz. Etkinlik özetine (`EventSummaryOut`) isteğe bağlı `source` alanı eklendi (`"Biletix"`, `"demo"`...); harita demo kayıtları "Demo" olarak işaretler. Scraper'ın eklediği mekânlarda koordinat henüz yok.
- ~~Token tipi: JWT mi, session mı?~~ → JWT (access + refresh token), bkz. Seray bölümü.
