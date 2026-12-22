# Veritabanı Şeması (Taslak)

> Bu doküman 1. hafta ortak görevi kapsamında hazırlanan bir **taslaktır**. Ekip
> toplantısında gözden geçirilip onaylandıktan sonra nihai hale gelecektir.

## Tablolar

### `users` (Seray)
| Alan | Tip | Açıklama |
|------|-----|----------|
| id | UUID / INT PK | |
| email | string, unique | |
| password_hash | string | |
| name | string | |
| district | string, nullable | Ankara ilçesi (konuma göre öneri için) |
| onboarding_done | bool | ilgi alanı seçimi (cold start ekranı) tamamlandı mı |
| is_admin | bool, default false | etkinlik ekleme/düzenleme/silme yetkisi (`scripts/make_admin.py`) |
| created_at | datetime | |
| updated_at | datetime | |

### `interests` (Seray)
Kullanıcının ilgi alanı seçtiği kategoriler.
| Alan | Tip | Açıklama |
|------|-----|----------|
| user_id | FK → users.id | |
| category_id | FK → categories.id | |
| weight | float | varsayılan 1.0, kullanıcı etkileşimleriyle güncellenir |

### `categories` (Elifnaz)
| Alan | Tip | Açıklama |
|------|-----|----------|
| id | INT PK | |
| name | string | konser, tiyatro, sergi, festival, spor, atölye vb. |

### `tags` (Elifnaz — AI tarafından üretilir)
| Alan | Tip | Açıklama |
|------|-----|----------|
| id | INT PK | |
| name | string | açıklamadan çıkarılan etiketler |

### `event_tags`
| Alan | Tip | Açıklama |
|------|-----|----------|
| event_id | FK → events.id | |
| tag_id | FK → tags.id | |

### `venues` (Elifnaz)
| Alan | Tip | Açıklama |
|------|-----|----------|
| id | INT PK | |
| name | string | |
| address | string | |
| city | string | varsayılan: Ankara |
| lat | float | harita görünümü için (İrem) |
| lng | float | harita görünümü için (İrem) |

### `events` (Elifnaz)
| Alan | Tip | Açıklama |
|------|-----|----------|
| id | UUID / INT PK | |
| title | string | |
| description | text | |
| category_id | FK → categories.id | |
| venue_id | FK → venues.id | |
| start_date | datetime | |
| end_date | datetime, nullable | |
| price | decimal, nullable | null = unknown price; 0 = free |
| source | string | biletix, passo, belediye vb. |
| source_url | string | |
| image_url | string, nullable | |
| sold_out | boolean, default false | Latest stored sold-out status |
| total_seats | integer, nullable | Known total event capacity |
| available_seats | integer, nullable | Known available seat count |
| created_at | datetime | |
| updated_at | datetime | |

#### Event price and seat data rules

- A null price represents an unknown price.
- A numeric price of zero represents a free event.
- Unknown numeric seat information is stored as null.
- Valid total capacity must be greater than zero.
- Available seats must be non-negative.
- Available seats must not exceed known total capacity.
- Invalid incoming seat information is not accepted as valid capacity data.
- Seat counts represent the latest stored source information.
- Stored seat counts do not guarantee live availability or reservations.

#### Venue coordinate validation

- Latitude and longitude are validated together.
- Latitude must be between -90 and 90 degrees.
- Longitude must be between -180 and 180 degrees.
- Missing, non-finite, invalid, incomplete, and zero-zero pairs
  are rejected by the shared validation service.
- Existing valid coordinate pairs are preserved during scraper updates.
- Missing or invalid coordinates may be repaired using valid incoming data.
- Invalid coordinate pairs are exposed as null coordinates in event responses.
- Numeric validation does not establish physical location accuracy.
- No coordinate column type migration was introduced by this improvement.

#### Schema upgrade compatibility

- Existing databases are upgraded by the shared schema upgrade mechanism.
- Missing supported columns are added without deleting existing records.
- Boolean defaults use SQL-compatible FALSE values.
- Repeated schema upgrades are idempotent.
- Existing event and user records are preserved.
- PostgreSQL schema upgrade verification: 8/8 checks passed.
- Full SQLite backend regression: 627/627 tests passed.
- Selected PostgreSQL regression: 296/296 tests passed.

#### Group availability persistence

- Group availability is calculated per request.
- Participant names and availability intervals are not persisted.
- No additional friend, invitation, or shared calendar tables
  were introduced by the group planner.
- Event matching uses existing event durations, venue relationships,
  sold-out status, and numeric seat information.

### `favorites` (Seray)
| Alan | Tip | Açıklama |
|------|-----|----------|
| user_id | FK → users.id | |
| event_id | FK → events.id | |
| created_at | datetime | |

### `ratings` (Seray)
| Alan | Tip | Açıklama |
|------|-----|----------|
| user_id | FK → users.id | |
| event_id | FK → events.id | |
| rating | int (1-5) | |
| created_at | datetime | |

### `interactions` (Seray)
Öneri motoru için örtük geri bildirim kayıtları.
| Alan | Tip | Açıklama |
|------|-----|----------|
| id | INT PK | |
| user_id | FK → users.id | |
| event_id | FK → events.id | |
| type | string | view, click, dismiss, ticket_click |
| created_at | datetime | index: (user_id, created_at) |

### `recommendations_cache` (Seray, opsiyonel)
Hesaplanan önerileri ve "neden önerildi" açıklamasını saklar.
| Alan | Tip | Açıklama |
|------|-----|----------|
| user_id | FK → users.id | |
| event_id | FK → events.id | |
| score | float | |
| reason | string | örn. "Tiyatro ilgin nedeniyle" |
| generated_at | datetime | |

### `notifications` (İrem)
| Alan | Tip | Açıklama |
|------|-----|----------|
| id | UUID / INT PK | |
| user_id | FK → users.id | |
| event_id | FK → events.id, nullable | |
| type | string | reminder, new_event, price_drop vb. |
| message | string | |
| sent_at | datetime, nullable | |
| read_at | datetime, nullable | |

## İlişkiler (özet)

- `events` → `venues` (N:1), `events` → `categories` (N:1)
- `events` ↔ `tags` (N:N, `event_tags` üzerinden)
- `users` ↔ `events` → `favorites`, `ratings` (N:N)
- `users` ↔ `categories` → `interests` (N:N, cold start için kullanılır)
- `users` ↔ `events` → `interactions` (N:N, öneri motoru için)
- `users` → `notifications` (1:N)

## Açık Sorular

- Etkinlik fiyatları tek para birimi (TRY) mi olacak?
- Scraper kaynaklarında aynı etkinlik tekrar geldiğinde (dedup) hangi alan benzersiz kabul edilecek? (öneri: `source` + `source_url`)
