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
- An event with a known end time must fit completely inside at least one common interval.
- Event start must be before the common interval end.
- Event end may equal the common interval end.
- When the end time is missing or not after the start time, it is treated as unknown
  and only the event start must fall inside a common interval.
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
- All 96 dedicated group availability, API, and event matching tests passed on PostgreSQL.
- Maximum-size requests were verified on both database engines.

### Persistent groups and registered friend availability

Implemented on December 22, 2026.

The persistent group system extends the existing manual group planner
with registered users, invitations, stored memberships, and personal
availability intervals.

All endpoints require a valid Bearer access token.

#### Group management endpoints

| Method | Endpoint | Purpose | Success |
| --- | --- | --- | --- |
| POST | `/api/groups` | Create a group | 201 |
| GET | `/api/groups` | List the current user's groups | 200 |
| GET | `/api/groups/{group_id}` | Retrieve group details | 200 |
| PATCH | `/api/groups/{group_id}` | Rename a group | 200 |
| DELETE | `/api/groups/{group_id}` | Delete a group | 204 |

Create and rename request:

```json
{
  "name": "Weekend Group"
}
```

- Group names contain 1 to 100 characters after trimming.
- The creator automatically becomes the owner and first member.
- A group supports a maximum of 50 members, including the owner.
- Only members can access group details.
- Only the owner can rename or delete the group.
- Group deletion removes associated memberships, invitations,
  and stored member availability.

Group summaries include:

- `id`
- `name`
- `owner_id`
- `is_owner`
- `member_count`
- `max_members`
- `created_at`

Group details additionally include a `members` list containing
`user_id`, `name`, `role`, and `joined_at`.

#### Invitation endpoints

| Method | Endpoint | Purpose | Success |
| --- | --- | --- | --- |
| POST | `/api/groups/{group_id}/invitations` | Invite a registered user | 201 |
| GET | `/api/groups/{group_id}/invitations` | List group invitations | 200 |
| GET | `/api/groups/invitations/me` | List received invitations | 200 |
| POST | `/api/groups/invitations/{invitation_id}/accept` | Accept an invitation | 200 |
| POST | `/api/groups/invitations/{invitation_id}/reject` | Reject an invitation | 200 |

Invitation request:

```json
{
  "email": "friend@example.com"
}
```

- Only group owners can send and list group invitations.
- Email lookup uses normalized email addresses.
- Invitations can only target registered users.
- Self-invitations and duplicate pending invitations are rejected.
- Existing group members cannot be invited again.
- Only the intended recipient can accept or reject an invitation.
- Invitation statuses are `pending`, `accepted`, and `rejected`.
- Acceptance creates a persistent group membership.
- Pending and rejected invitations do not create memberships.
- Rejected invitations can be reissued using the existing invitation record.
- Group capacity is checked during invitation creation and acceptance.
- Concurrent invitation operations are protected by transactional locking.

Invitation responses include the invitation ID, group ID and name,
inviter and invitee IDs and names, status, creation time,
and response time.

#### Invitation response version validation

Both accept and reject endpoints require a JSON request body.

Example request:

    {"created_at": "2026-12-22T12:00:00.123456+00:00"}

The timestamp is illustrative. Clients must send the actual
created_at value returned by the invitation API.

- The creation timestamp acts as the invitation version.
- The timestamp must include timezone information.
- Equivalent timezone representations are normalized to UTC.
- Unknown request fields are rejected.
- Reissued invitations retain their existing identifiers but receive
  a strictly newer creation timestamp.
- Version validation occurs after acquiring the group transaction
  lock and refreshing the invitation record.
- Stale requests cannot change invitation status or group membership.
- Missing or invalid request bodies return HTTP 422.
- Stale invitation versions return HTTP 409 with STALE_INVITATION.
- Already answered invitations return HTTP 409 when the supplied
  version matches the current invitation.
- Unauthorized recipients receive HTTP 404 for valid response requests.

Example stale invitation response:

    {
      "error": {
        "code": "STALE_INVITATION",
        "message": "This invitation has changed. Refresh and try again."
      }
    }

**Frontend compatibility requirement**

The endpoint URLs remain unchanged, but the request body is mandatory.
Clients must forward the original created_at string without converting
it through JavaScript Date, which may truncate microsecond precision.

After receiving STALE_INVITATION, clients should refresh the invitation
list and request a new explicit user decision.

No database schema migration is required.

**Actual HTTP verification**

- The updated invitation response contract was independently
  verified through real HTTP requests on December 22, 2026.
- Both stale acceptance and rejection requests returned HTTP 409
  with STALE_INVITATION.
- All ten invalid payload scenarios returned HTTP 422.
- All four unauthorized invitation response scenarios returned
  HTTP 404.
- The current invitation version was accepted successfully.
- Both repeated response requests returned HTTP 409.
- Unauthorized group access returned HTTP 404.
- Negative HTTP response scenarios: 19/19 passed.
- Invitation state, version, response timestamp, and membership
  integrity were preserved after rejected requests.
- Read-only database verification confirmed exactly three users,
  one group, two memberships, and one accepted invitation.
- SQLite integrity and foreign key checks passed.
- The isolated server and temporary database were safely removed.
- Frontend compatibility with the mandatory version payload
  remains unverified.

#### Persistent availability endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/groups/{group_id}/availability/me` | Retrieve personal availability |
| PUT | `/api/groups/{group_id}/availability/me` | Replace personal availability |
| GET | `/api/groups/{group_id}/availability/common` | Calculate common availability |
| GET | `/api/groups/{group_id}/availability/events` | List matching events |

Availability replacement request:

```json
{
  "intervals": [
    {
      "start": "2027-01-25T18:00:00+03:00",
      "end": "2027-01-25T22:00:00+03:00"
    }
  ]
}
```

- Only group members can use these endpoints.
- Each member can submit up to 30 input intervals.
- PUT replaces the complete availability set for the current member.
- An empty interval list clears existing availability.
- Invalid intervals are rejected without replacing valid stored data.
- Overlapping, adjacent, and duplicate intervals are merged.
- Naive datetimes are interpreted as Turkey local time.
- Availability is stored in UTC and returned in Turkey time.
- Availability is isolated by group and member.
- Members cannot modify another member's availability.
- Concurrent replacements preserve complete availability sets.

Personal availability responses contain:

- `group_id`
- `user_id`
- `interval_count`
- `has_availability`
- `intervals`
- `timezone`

Each returned interval includes `start`, `end`, and
`duration_minutes`.

#### Common availability response

```json
{
  "data": {
    "group_id": 1,
    "participant_count": 2,
    "ready_member_count": 2,
    "missing_member_count": 0,
    "all_members_ready": true,
    "status": "available",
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

| Status | Meaning |
| --- | --- |
| `insufficient_members` | Fewer than two group members |
| `waiting_for_members` | At least one member has no stored availability |
| `no_common_availability` | All members are ready but no common interval exists |
| `available` | At least one common availability interval exists |

Common availability is calculated across all group members.
Pending invitations are excluded from the participant count.
Individual availability intervals of other members are not exposed
by the common availability endpoint.

#### Persistent group event matching

Example:

`GET /api/groups/1/availability/events?page=1&limit=10&require_known_seats=true`

The endpoint reuses the existing group event matching implementation.

The manual and persistent group endpoints share the event matching
implementation and permit unknown event durations by default.

- Events with known positive durations must fit completely within
  a common availability window.
- Events with unknown durations may match when their start time
  falls inside a common availability window.
- The persistent endpoint supports require_known_end=true
  for strict full-duration matching.
- group_time_status=confirmed indicates stored time compatibility.
- group_time_status=unknown_end indicates a possible match.
- Seat filtering, Ankara visibility, ordering and pagination
  remain unchanged.
- Unknown duration does not guarantee full event availability.
- No estimated end times are written to the database.

- Only eligible upcoming Ankara events are considered.
- Events with known durations must fit completely within a common interval.
- Unknown durations are included by default when the start matches.
- require_known_end=true excludes unknown durations.
- Sold-out events and insufficient known capacity are excluded.
- Unknown seat availability is included by default.
- `require_known_seats=true` requires sufficient known seats.
- Results use stable ordering and pagination.
- Required seat count equals the group member count.

The response includes common availability information, `data.events`,
and a top-level `pagination` object.



#### Group event selection and personal calendar

All endpoints require authentication.

| Method | Endpoint | Access | Success |
| --- | --- | --- | --- |
| POST | /api/groups/{group_id}/events | Group owner | 201 |
| GET | /api/groups/{group_id}/events | Group member | 200 |
| DELETE | /api/groups/{group_id}/events/{event_id} | Group owner | 204 |
| GET | /api/users/me/calendar | Current user | 200 |

Selection request example: {"event_id": 29}

- The event must exist.
- Duplicate selections return HTTP 409.
- Unknown events return HTTP 404.
- Non-owner members cannot add or remove selections.
- Non-members cannot access group selections.
- A group may select multiple events.
- Selection is not restricted to current matching results.
- Selection does not reserve seats or purchase tickets.

Group selection responses contain selection identifiers,
group identifiers, event identifiers, creation timestamps,
and nested event information.

Group selection listing supports page and limit.
The default limit is 20 and the maximum is 100.
The response contains data and pagination.

The personal calendar endpoint returns:

- Personal favorite events.
- Events selected by groups the current user belongs to.
- Unique event identifiers across all sources.
- Stable ordering by event start time and identifier.
- data containing EventSummaryOut objects.
- meta containing total, page, and limit.

The calendar uses the same event summary format as favorites.

Example: GET /api/users/me/calendar?page=1&limit=100

No separate personal calendar table is required.

| HTTP status | Error code |
| --- | --- |
| 404 | EVENT_NOT_FOUND |
| 404 | GROUP_EVENT_NOT_FOUND |
| 409 | GROUP_EVENT_ALREADY_SELECTED |
| 403 | GROUP_OWNER_REQUIRED |
| 404 | GROUP_NOT_FOUND |

#### Matching certainty fields

Both group matching endpoints return group_time_status.

| Value | Meaning |
| --- | --- |
| confirmed | Stored start and end times fit the common interval |
| unknown_end | Start time fits but the end time is unknown |

The existing group_seat_status field remains independent
of time certainty.

Unknown-end results must not be displayed as guaranteed
full-duration matches.

The latest matching policy has passed SQLite and PostgreSQL
regression tests after main integration.
Final browser verification remains pending.

#### Error responses

| HTTP status | Error code |
| --- | --- |
| 401 | `UNAUTHORIZED` |
| 401 | `INVALID_TOKEN` |
| 403 | `GROUP_OWNER_REQUIRED` |
| 404 | `GROUP_NOT_FOUND` |
| 404 | `INVITEE_NOT_FOUND` |
| 404 | `INVITATION_NOT_FOUND` |
| 409 | `ALREADY_GROUP_MEMBER` |
| 409 | `GROUP_FULL` |
| 409 | `INVITATION_ALREADY_PENDING` |
| 409 | `INVITATION_ALREADY_RESPONDED` |
| 409 | `GROUP_WRITE_CONFLICT` |
| 422 | `SELF_INVITATION` |
| 422 | `INVALID_AVAILABILITY` |
| 422 | `VALIDATION_ERROR` |

#### Verification and limitations

- 53 dedicated persistent group tests passed.
- 40 dedicated persistent availability tests passed.
- All 232 related group tests passed on SQLite.
- Previous PostgreSQL group regression: 187/187 passed.
- Previous PostgreSQL calendar integration: 238/238 passed.
- Final selected PostgreSQL regression: 264/264 passed.
- The complete SQLite backend suite passed: 810/810 tests.
- All 16 additional invitation version security tests passed
  on both SQLite and PostgreSQL.
- Real HTTP verification was completed on December 22, 2026,
  using an isolated FastAPI server and temporary SQLite database.
- In the historical strict-duration HTTP scenario, ten controlled
  event records produced three matches
  and two strict known-seat matches.
- Stable pagination and member result consistency were verified.
- All 15 additional security and edge-case checks passed.
- Invalid availability requests preserved previously stored data.
- Group ownership, memberships, accepted invitations, availability,
  and matching event results survived a server restart.
- The temporary test environment was removed after verification.
- HTTP verification is separate from automated regression counts.
- The existing manual group planner remains supported.
- Invitations are in-application records, not external email messages.
- Reissued invitations reuse the existing invitation identifier.
- Stale invitation responses are rejected with HTTP 409.
- Frontend integration must use the required invitation version payload.
- Group membership removal and invitation cancellation are not
  currently supported.
- Persistent group frontend integration remains a team integration task.
- Personal calendar synchronization is pending.
- Event matching does not reserve or purchase tickets.
- Interest-based group ranking is outside this implementation.
- Full-project PostgreSQL compatibility is not claimed.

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

#### Grup takvimi (Seray)

`GET /api/groups/{group_id}/calendar`: yalnızca grup üyeleri; üye olmayana `404 GROUP_NOT_FOUND`.

| Alan | İçerik |
| --- | --- |
| `members` | `user_id`, `name`, `is_me`, `intervals` (müsaitlik girmeyen üyede boş liste) |
| `overlaps` | En az iki kişinin müsait olduğu aralıklar: `start`, `end`, `duration_minutes`, `user_ids`, `is_everyone` |
| `events` | Grubun seçtiği etkinlikler (`GET /api/groups/{group_id}/events` ile aynı biçim, sayfalama yok) |

`availability/common` tüm üyeleri beklerken `overlaps` beklemez.

`GET /api/users/me/group-calendar`: kişinin tüm gruplardaki kendi müsaitlikleri
(`availability`: `group_id`, `group_name`, `start`, `end`, `duration_minutes`) ve bu grupların seçtiği
etkinlikler (`events`: `group_id`, `group_name`, `event_id`). Etkinliğin ayrıntısı
`GET /api/users/me/calendar` yanıtındadır.

#### Üye çıkarma ve gruptan ayrılma (Seray)

`DELETE /api/groups/{group_id}/members/{user_id}` → `204`. Grup sahibi başka üyeleri çıkarabilir, diğer
üyeler yalnızca kendileri ayrılabilir. Üyenin müsaitlikleri ve eski daveti silinir; yeniden davet edilebilir.

| HTTP | Kod | Durum |
| --- | --- | --- |
| 403 | `GROUP_OWNER_REQUIRED` | Sahibi olmayan biri başkasını çıkarmaya çalıştı |
| 404 | `GROUP_NOT_FOUND` | Grup yok ya da istek atan üye değil |
| 404 | `GROUP_MEMBER_NOT_FOUND` | Çıkarılacak kişi grupta değil |
| 409 | `GROUP_OWNER_CANNOT_LEAVE` | Sahibi ayrılamaz, grubu silebilir |
