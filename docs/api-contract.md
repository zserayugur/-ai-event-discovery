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

### Event listing filters

GET /events supports the following optional filters.

| Parameter | Description |
|-----------|-------------|
| search | Event title search |
| category | Category name |
| city | City name (discovery remains Ankara-only) |
| date_from | Earliest event start datetime |
| date_to | Latest event start datetime |
| price_min | Minimum known ticket price |
| price_max | Maximum known ticket price |
| venue_id | Positive venue ID |
| include_past | Include past events (default: false) |
| page | Page number (default: 1) |
| limit | Page size (default: 10, maximum: 100) |

#### Filter rules

- Date filters apply to event start times.
- Date and price boundaries are inclusive.
- Date parameters use ISO 8601 datetime values.
- Datetimes without offsets use Turkey time (UTC+3).
- Explicit timezone offsets are normalized consistently.
- Equal date or price boundaries are allowed.
- Reversed date or price ranges return HTTP 422.
- Negative prices and invalid venue IDs return HTTP 422.
- Events with unknown prices are excluded when price filters are used.
- Unknown positive venue IDs return an empty result.
- All supplied filters are combined using AND conditions.
- Filters are applied before pagination.
- Existing event visibility and availability rules remain active.
- Filter behavior has been verified on SQLite and PostgreSQL.
- All 29 dedicated event filter tests passed on PostgreSQL.

#### Example

GET /api/events?category=Konser&price_min=0&price_max=500&page=1&limit=10

### Event availability filtering

GET /events supports optional availability parameters.

| Parameter | Description |
|-----------|-------------|
| available_from | Availability start (ISO 8601) |
| available_to | Availability end (ISO 8601) |
| availability_mode | strict (default) or start_only |

#### Rules

- Both boundaries must be supplied together.
- The end must be later than the start.
- Invalid parameters return HTTP 422.
- Datetimes without offsets use Turkey time (UTC+3).
- Explicit timezone offsets are converted consistently.
- Strict mode checks the complete stored event interval.
- Strict mode excludes missing or invalid event durations.
- Start-only mode checks only the event start time.
- The start boundary is inclusive.
- The end boundary is exclusive for event start times.
- Existing filters and pagination remain compatible.
- Requests without boundaries retain existing behavior.

#### Example

GET /api/events?available_from=2026-12-25T18:00:00%2B03:00&available_to=2026-12-25T22:00:00%2B03:00&availability_mode=strict

#### Limitations

- Stored event durations are not independently verified.
- Multi-session events may represent broader date ranges.
- Start-only mode does not guarantee full availability.
- Group availability calculation is outside this endpoint.
- Availability filtering has been verified on SQLite and PostgreSQL.
- All 15 dedicated event availability tests passed on PostgreSQL.

### Group availability and event matching

The group planner allows authenticated users to enter availability
intervals for multiple participants and discover suitable Ankara events.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/api/group-availability` | Calculate common availability |
| POST | `/api/group-availability/events` | Calculate availability and find matching events |

Both endpoints require a valid Bearer access token.

#### Request body

Both endpoints accept the same JSON structure:

```json
{
  "participants": [
    {
      "name": "Participant A",
      "intervals": [
        {
          "start": "2027-01-25T18:00:00+03:00",
          "end": "2027-01-25T22:00:00+03:00"
        }
      ]
    },
    {
      "name": "Participant B",
      "intervals": [
        {
          "start": "2027-01-25T19:00:00+03:00",
          "end": "2027-01-25T21:00:00+03:00"
        }
      ]
    }
  ]
}
```

#### Validation and calculation rules

- A group must contain between 2 and 50 participants.
- Participant names must contain 1 to 100 characters after trimming.
- Each participant may provide up to 30 availability intervals.
- Empty interval lists are accepted and produce no common availability.
- Each interval must have an end time strictly after its start time.
- Unknown request fields are rejected.
- Datetimes are normalized to Turkey time (UTC+03:00).
- Naive datetimes are interpreted as Turkey local time.
- Overlapping and adjacent intervals are merged per participant.
- Common availability is calculated across all participants.
- Intervals that only touch at their boundaries do not overlap.
- Multiple disjoint common intervals are supported.

#### Common availability response

```json
{
  "data": {
    "participant_count": 2,
    "has_common_availability": true,
    "common_intervals": [
      {
        "start": "2027-01-25T19:00:00+03:00",
        "end": "2027-01-25T21:00:00+03:00",
        "duration_minutes": 120.0
      }
    ],
    "total_common_minutes": 120.0,
    "timezone": "Europe/Istanbul"
  }
}
```

When no common availability exists, the interval list is empty,
the total duration is zero, and `has_common_availability` is false.

#### Event matching query parameters

| Parameter | Type | Default | Description |
| --- | --- | --- | --- |
| `page` | integer | 1 | Page number, minimum 1 |
| `limit` | integer | 10 | Results per page, between 1 and 100 |
| `require_known_seats` | boolean | false | Include only events with sufficient known seat availability when true |

#### Event matching rules

- Existing Ankara event discovery visibility rules are preserved.
- Only events that have not started are considered.
- An event must fit completely inside at least one common interval.
- Event start must be before the common interval end.
- Event end may equal the common interval end.
- Missing or invalid event end times are excluded.
- Sold-out events are excluded.
- Events with known insufficient available seats are excluded.
- Events with a valid positive total capacity below the group size are excluded, even when available seats are unknown.
- Events with unknown seat availability are included by default.
- When `require_known_seats=true`, unknown seat availability is excluded.
- Filtering is applied before pagination.
- Results are ordered by event start time and event ID.
- Common availability windows are represented using a VALUES CTE.
- Event matching uses a correlated EXISTS condition instead of
  a large OR expression.
- This avoids SQLite expression tree depth errors.
- Maximum-size requests with 50 participants, 1500 input intervals,
  and 1451 disjoint common intervals were verified through API tests.
- Large-window matching preserves seat filtering, stable ordering,
  pagination totals, and unique event results.

#### Group seat status

| Status | Meaning |
| --- | --- |
| `sufficient` | Valid available seat count is at least the group size |
| `insufficient` | Sold out, valid positive total capacity below the group size, or valid available seat count below the group size |
| `unknown` | Available seat count is missing or invalid |

An available seat count is valid when it is non-negative and,
if total capacity is known, capacity is positive and the available
count does not exceed capacity.

The matching endpoint returns only sufficient or unknown statuses,
depending on the selected filter.

Each matching event includes the standard event summary fields plus:

- `group_seat_status`: seat availability classification.
- `required_seats`: number of participants in the group.

The response contains the common availability fields and
`data.events`, together with a top-level `pagination` object
containing `page`, `limit`, `total`, and `total_pages`.

If no matching events exist, `data.events` is empty and
both `total` and `total_pages` are zero.

#### Example

`POST /api/group-availability/events?page=1&limit=10&require_known_seats=true`

Use the same JSON request body shown above.

#### Error responses

| HTTP status | Error code | Meaning |
| --- | --- | --- |
| 401 | `UNAUTHORIZED` | Authentication required |
| 401 | `INVALID_TOKEN` | Invalid access token |
| 422 | `VALIDATION_ERROR` | Invalid request fields or query parameters |
| 422 | `INVALID_AVAILABILITY` | Invalid availability interval |

#### Frontend integration

- Entry point: `frontend/index.html`.
- Group planner: `frontend/events/group-planner.html`.
- Supports multiple participants and multiple availability intervals.
- Displays common intervals, matching events, and group seat status.
- Supports pagination and known-seat filtering.
- Provides links to individual event detail pages.
- Desktop and mobile layouts support light and dark themes.

#### Limitations

- Participant names and availability are entered manually.
- Registered friend relationships, invitations, and shared calendars
  are not implemented by these endpoints.
- Group availability is calculated per request and is not persisted.
- Event matching depends on stored event start and end times.
- Stored event ranges may not represent actual session durations.
- Seat availability reflects the latest stored source information.
- Sufficient seat counts do not guarantee adjacent seats or reservations.
- Group availability and event matching have been verified on SQLite and PostgreSQL.
- All 91 dedicated group availability, API, and event matching tests passed on PostgreSQL.
- Maximum-size requests were verified on both database engines.

### Turkish title search

- Title search is case-insensitive with Turkish-aware normalization.
- Turkish dotted and dotless I characters remain distinct.
- Unicode NFC normalization supports composed and decomposed characters.
- Leading and trailing search whitespace is removed.
- Partial title matching is supported.
- Percent, underscore, and slash characters are treated literally.
- Turkish accents are preserved rather than removed.
- SQLite uses the registered Python normalization function.
- PostgreSQL uses built-in normalization and character conversion functions.
- PostgreSQL database locale changes and additional extensions are not required.
- Turkish normalization behavior has been verified on both database engines.
- Full Unicode casefold equivalence across all languages is not guaranteed.

### Numeric seat availability

Event listing and detail responses include the following fields.

| Field | Type | Description |
| --- | --- | --- |
| `sold_out` | boolean | Latest stored sold-out status |
| `total_seats` | integer or null | Known total event capacity |
| `available_seats` | integer or null | Known available seat count |

- Unknown numeric seat information is represented by null.
- Unknown availability must not be interpreted as zero available seats.
- Incoming numeric seat information is validated before storage.
- Valid total capacity must be positive.
- Available seats must be non-negative and must not exceed known capacity.
- Seat information represents the latest stored source data.
- Real-time availability, adjacent seats, and reservations are not guaranteed.

### Venue coordinate validation

- Event responses validate venue latitude and longitude as a pair.
- Coordinates must be finite numeric values within valid geographic ranges.
- Missing, invalid, incomplete, and zero-zero coordinate pairs are rejected.
- Invalid coordinate pairs are returned as null coordinates.
- Biletix, CSO, and Opera scraper integrations use shared coordinate validation.
- Missing or invalid stored coordinates may be repaired using valid incoming data.
- Existing valid coordinate pairs are preserved.
- Numeric coordinate validation does not guarantee the physical accuracy of a venue location.

### Database compatibility and regression testing

Verification completed on December 21, 2026.

| Verification | Result |
| --- | --- |
| Full SQLite backend regression | 627/627 passed |
| Selected PostgreSQL regression | 296/296 passed |
| PostgreSQL schema upgrade checks | 8/8 passed |
| Test database configuration safety checks | 20/20 passed |
| Turkish normalization diagnostic checks | 22/22 passed |

- PostgreSQL regression testing used an isolated local test database.
- PostgreSQL coverage included event discovery, filtering, availability,
  group matching, seat information, coordinate validation, and scraper
  coordinate handling.
- The full backend test suite was executed on SQLite.
- Full-project PostgreSQL compatibility is not claimed.
- No regression test failures were observed in the final test runs.
- One existing Starlette/AnyIO deprecation warning remains.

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
| GET | `/recommendations` | "Senin için önerilenler". Query: `limit`. Her öğe: `{ event, score, reason }`. Hibrit öneri: içerik tabanlı (ilgi alanı + favori/puan/tıklama kategorileri) + kullanıcı tabanlı iş birlikçi filtreleme (`app/services/collaborative.py`, `reason: "Benzer zevkteki kullanıcılar beğendi"`). Giriş yapılmamışsa veya hiç sinyal yoksa popüler ve yakın tarihli etkinlikler döner (cold start) |

## İrem — Akıllı Arama ve Etkileşim

| Method | Endpoint | Açıklama |
|--------|----------|----------|
| GET | `/search` | Anahtar kelime + filtre (`category_id`, `date_from`, `date_to`, `price_min`, `price_max`, `page`, `limit`) bazlı arama. `q` ayrıca doğal dil olarak okunur (örn. "bu hafta sonu ucuz bir konser"); kural tabanlı ayrıştırıcı (`app/services/query_parser.py`) buradan filtre çıkarır. Açık query parametreleri her zaman önceliklidir. Yanıt: sayfalı `events` listesi + `meta.parsed_filters` (doğal dilden anlaşılan filtreler, şeffaflık için) |
| GET | `/events/:id/similar` | Benzer etkinlikler ("bunu sevenler şunu da sevdi"). İş birlikçi filtreleme (`app/services/similarity.py`): etkinliği favorileyen/yüksek puanlayan/bilet linkine tıklayan kullanıcıların beğendiği diğer etkinlikler sıralanır. Sinyal yoksa (cold start) aynı kategorideki en yakın tarihli etkinliklere düşülür. Query: `limit` |
| GET | `/notifications` | Kullanıcının bildirimleri |
| POST | `/notifications/subscribe` | Belirli bir etkinlik/kategori için hatırlatma talebi. Body: `event_id` veya `category_id`, `remind_before` |
| PUT | `/notifications/:id/read` | Bildirimi okundu işaretle |

## Açık Sorular

- ~~`search` endpoint'i `events` listelemesiyle aynı response şemasını mı kullanacak, yoksa ek alanlar (`relevance_score` vb.) içerecek mi?~~ → Aynı `EventSummaryOut` listesi + `meta.parsed_filters` (ek alan, `relevance_score` yok — sıralama şimdilik `start_date`'e göre).
- Harita görünümü için `/events` yanıtında `venue.lat`/`venue.lng` her zaman dolu gelecek mi, yoksa ayrı bir `/events/map` endpoint'i mi gerekir?
  → (2026-12-10, Seray) Ayrı endpoint gerekmedi: harita `/search` sonuçlarındaki `venue.latitude`/`venue.longitude` alanlarını kullanır, koordinatı boş olan etkinlikleri haritaya koymaz. Etkinlik özetine (`EventSummaryOut`) isteğe bağlı `source` alanı eklendi (`"Biletix"`, `"demo"`...); harita demo kayıtları "Demo" olarak işaretler. Scraper'ın eklediği mekânlarda koordinat henüz yok.
- ~~Token tipi: JWT mi, session mı?~~ → JWT (access + refresh token), bkz. Seray bölümü.
