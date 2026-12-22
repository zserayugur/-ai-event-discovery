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

- The original manual group planner calculates availability per request.
- Manually entered participant names and intervals are not persisted.
- The persistent group system stores registered group memberships,
  invitations, and individual member availability intervals.
- Common availability is calculated dynamically from stored intervals.
- Event matching uses existing event durations, venue relationships,
  sold-out status, and numeric seat information.
- Personal calendar backend is implemented; frontend verification remains pending.

### `groups` (Elifnaz)

Persistent groups created by registered users.

| Field | Type | Description |
| --- | --- | --- |
| id | Integer, PK | Unique group identifier |
| owner_id | Integer, FK | References users.id |
| name | String(100) | Group name |
| created_at | DateTime | Creation timestamp |

- Each group has one owner.
- The owner automatically becomes the first group member.
- Group names are validated by the API.
- Each group supports up to 50 members.
- Deleting the owner cascades to owned groups.

### `group_members` (Elifnaz)

Stores registered users who belong to a persistent group.

| Field | Type | Description |
| --- | --- | --- |
| id | Integer, PK | Unique membership identifier |
| group_id | Integer, FK | References groups.id |
| user_id | Integer, FK | References users.id |
| joined_at | DateTime | Membership creation timestamp |

Constraints and relationships:

- Unique constraint on group_id and user_id.
- Duplicate group memberships are prevented.
- Foreign keys use cascading deletion.
- Group ownership is determined through groups.owner_id.
- Accepted invitations create membership records.
- Pending and rejected invitations do not create memberships.

### `group_invitations` (Elifnaz)

Stores invitations sent to registered users.

| Field | Type | Description |
| --- | --- | --- |
| id | Integer, PK | Unique invitation identifier |
| group_id | Integer, FK | References groups.id |
| inviter_id | Integer, FK | References users.id |
| invitee_id | Integer, FK | References users.id |
| status | String(20) | pending, accepted, or rejected |
| created_at | DateTime | Invitation creation timestamp |
| responded_at | DateTime, nullable | Acceptance or rejection timestamp |

Constraints and relationships:

- Unique constraint on group_id and invitee_id.
- Allowed statuses are pending, accepted, and rejected.
- The default invitation status is pending.
- Inviter and invitee must be different users.
- Pending invitations must have a null responded_at value.
- Accepted and rejected invitations require a response timestamp.
- Foreign keys use cascading deletion.
- A composite index supports invitee and status lookups.
- Rejected invitations may be reissued using the existing record.
- The creation timestamp also acts as the invitation version.
- Reissuing an invitation assigns a strictly newer timestamp,
  even when the system clock has moved backwards.
- Invitation response operations validate the expected version
  after acquiring the group transaction lock.
- Stale responses cannot modify the current invitation
  or create a group membership.
- Membership creation and invitation acceptance are transactional.

### `group_member_availability` (Elifnaz)

Stores personal availability intervals for individual group members.

| Field | Type | Description |
| --- | --- | --- |
| id | Integer, PK | Unique availability identifier |
| member_id | Integer, FK | References group_members.id |
| start_at | DateTime | Availability start in UTC |
| end_at | DateTime | Availability end in UTC |
| created_at | DateTime | Record creation timestamp |

Constraints and relationships:

- The end timestamp must be strictly after the start timestamp.
- Unique constraint on member_id, start_at, and end_at.
- The member_id foreign key is indexed.
- Deleting a membership removes its availability records.
- Deleting a group cascades through its memberships.
- Availability is isolated by group membership.

#### Availability storage rules

- Each member may submit up to 30 input intervals per request.
- Overlapping, adjacent, and duplicate intervals are merged.
- Incoming timestamps are normalized before storage.
- Naive timestamps are interpreted as Turkey local time.
- Availability timestamps are stored in UTC.
- API responses use Europe/Istanbul time.
- Availability replacement is performed transactionally.
- Empty replacement requests clear the member's availability.
- Invalid requests do not replace valid stored intervals.
- Concurrent replacements preserve complete availability sets.

#### Persistent group relationships

- users to groups: one-to-many ownership.
- groups to group_members: one-to-many.
- users to group_members: one-to-many.
- groups to group_invitations: one-to-many.
- users to group_invitations: inviter and invitee relationships.
- group_members to group_member_availability: one-to-many.
- users to groups: many-to-many through group_members.
- groups to group_events: one-to-many.
- events to group_events: one-to-many.
- groups to events: many-to-many through group_events.

#### Data integrity and concurrency

- Database constraints prevent duplicate memberships and invitations.
- Foreign keys preserve referential integrity.
- Group-level transactional locking protects invitation operations.
- Group capacity is checked during invitation creation and acceptance.
- Availability replacement uses transactional locking.
- SQLite and PostgreSQL concurrency tests passed.
- Existing manual group availability endpoints remain supported.
- Common availability is calculated from stored member intervals.
- Matching results are calculated dynamically.
- Explicit group event selections are persisted separately.

#### Schema compatibility and verification

Verification completed on December 22, 2026.

- Five persistent group tables are now available.
- Models are registered with the existing SQLAlchemy metadata.
- Missing tables are created through the existing startup mechanism.
- No existing event or personalization tables were replaced.
- Dedicated persistent group tests: 37/37 passed.
- Historical persistent availability tests: 38/38 passed.
- Historical SQLite regression: 166/166 passed.
- Historical PostgreSQL regression: 166/166 passed.
- Historical full SQLite backend regression: 742/742 passed.
- Latest persistent availability tests: 40/40 passed.
- Final full SQLite backend regression: 810/810 passed.
- Final selected PostgreSQL regression: 264/264 passed.
- PostgreSQL testing used an isolated local test database.
- Full-project PostgreSQL compatibility is not claimed.

#### Current limitations

- Personal calendar frontend integration remains pending.
- Group event selections are persisted in group_events.
- Personal calendar entries are derived from favorites and group selections.
- Member removal and invitation cancellation are not implemented.
- Reissued invitations reuse their existing identifiers.
- Invitation version validation uses the existing creation timestamp.
- Invitation version validation requires no additional column.
- Event matching does not reserve seats or purchase tickets.

### group_events (Elifnaz)

Stores events explicitly selected by persistent groups.

| Field | Type | Description |
| --- | --- | --- |
| id | Integer, PK | Unique selection identifier |
| group_id | Integer, FK | References groups.id |
| event_id | Integer, FK | References events.id |
| created_at | DateTime | Selection creation timestamp |

Constraints and relationships:

- Unique constraint on group_id and event_id.
- Both foreign keys are indexed.
- Both foreign keys use cascading deletion.
- Duplicate selections are prevented.
- Group owners manage selections.
- Group members can retrieve selections.
- Personal calendars combine group selections and favorites.
- Duplicate calendar entries are eliminated.
- Selection does not modify event seat counts.

Verification:

- SQLite and PostgreSQL schema compatibility checked.
- Dedicated group calendar tests: 43/43 passed.
- Previous PostgreSQL integration: 238/238 passed.
- Pre-integration SQLite group regression: 232/232 passed.
- Final full SQLite regression: 810/810 passed.
- Final selected PostgreSQL regression: 264/264 passed.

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
