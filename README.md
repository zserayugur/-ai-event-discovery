# Yapay Zekâ Destekli Etkinlik Keşif ve Öneri Platformu (Ankara)

## Amaç ve Kapsam

Bu proje, Ankara'da düzenlenen etkinlikleri (konser, tiyatro, sergi, festival vb.) farklı
kaynaklardan (Biletix, Passo, belediye siteleri vb.) toplayan, bunları yapay zekâ ile
kategorize eden ve kullanıcıya kişiselleştirilmiş öneriler sunan bir web platformudur.

Kullanıcılar:
- Ankara'daki etkinlikleri arayabilir, filtreleyebilir ve harita/takvim üzerinde görebilir,
- Doğal dil ile arama yapabilir (örn. "bu hafta sonu ucuz bir konser"),
- İlgi alanlarına göre kişiselleştirilmiş etkinlik önerileri alabilir,
- Favori etkinliklerini kaydedebilir ve puanlayabilir.

## Takım ve Görev Dağılımı

| Kişi | Alan | Sorumluluklar |
|------|------|----------------|
| Elifnaz | Etkinlik Verisi ve Keşif | Scraper, etkinlik/mekân verisi, listeleme & filtreleme API'leri, otomatik kategorizasyon, ana sayfa/liste/detay sayfaları |
| Seray | Kullanıcı ve Kişiselleştirme | Auth, profil, favoriler, öneri motoru (içerik tabanlı + iş birlikçi filtreleme), cold start, "Senin için önerilenler" |
| İrem | Akıllı Arama ve Etkileşim | Doğal dille arama, benzer etkinlik önerisi, arama/bildirim servisleri, harita & takvim görünümü, responsive tasarım, CI/deploy |

Ortak işler: API sözleşmesi & DB şeması (1. hafta, üçü birlikte), UI tasarım sistemi (Elifnaz),
test yazımı (herkes kendi özelliği için), rapor/README (herkes kendi bölümü, Seray birleştirir),
sunum ve demo (İrem hazırlar).

## Event Data Sources and Access Limitations

The current event discovery pipeline integrates the following sources:

| Source | Integration status |
|---|---|
| Biletix | Integrated |
| State Opera and Ballet | Integrated |
| CSO Ada Ankara | Integrated |
| Cankaya Municipality API | Integrated |
| Cankaya Municipality HTML | Integrated |
| Biletinial | Integrated for event enrichment |
| Passo | Not integrated due to access restrictions |

### Passo Access Limitation

On December 21, 2026, direct HTTP requests to the Passo homepage,
Turkish homepage, robots.txt and sitemap.xml returned HTTP 403
responses with a Cloudflare access restriction page.

No usable event links or structured JSON-LD event data could be
retrieved through these requests.

Therefore, Passo is not included in the automated scraper runner.
This avoids introducing an unreliable data collection module.

Future integration requires an authorized API or another permitted
and reliable data access method.

No access restriction bypass was attempted.

## Event Discovery and Group Planning

### Event discovery features

- Automated event collection from integrated data sources.
- Scheduled scraper execution every six hours.
- Duplicate detection and event data normalization.
- Automatic category classification and event tagging.
- Turkish-aware event title search.
- Date, price, category, and venue filtering.
- Strict and start-only availability filtering.
- Event listing, pagination, and detail views.
- Numeric seat availability and sold-out indicators.
- Shared venue coordinate validation and repair.
- Reusable event tag, seat, and image components.
- Responsive desktop and mobile presentation.

### Group availability planner

The legacy manual group availability API supports entering
availability intervals for multiple participants and discovering
suitable Ankara events.

The current frontend uses persistent groups with registered users.
The legacy quick-planning interface is no longer exposed.

- Supports 2 to 50 participants.
- Supports up to 30 availability intervals per participant.
- Calculates common availability across all participants.
- Supports multiple disjoint common availability windows.
- Matches events that fit completely within a common interval; events without a
  known end time are matched by their start time.
- Excludes sold-out events and insufficient known seat capacity.
- Supports optional filtering for sufficient known seats.
- Provides paginated results and event detail navigation.
- Supports desktop and mobile layouts in light and dark themes.

Frontend entry point: `frontend/events/group-planner.html`.

### Persistent groups and registered friend availability

The platform now provides a persistent backend for group planning
with registered users.

- Create, list, rename, and delete persistent groups.
- Automatically register the group creator as owner and first member.
- Invite registered users through their email addresses.
- Accept or reject received group invitations.
- Require the current invitation version for response operations.
- Prevent stale responses from modifying reissued invitations.
- Support up to 50 members per group.
- Store individual availability intervals for each group member.
- Support up to 30 input intervals per member.
- Merge overlapping, adjacent, and duplicate intervals.
- Store availability timestamps in UTC.
- Return availability information in Turkey local time.
- Calculate common availability across all group members.
- Exclude pending and rejected invitations from group calculations.
- Display readiness information through the common availability API.
- Match upcoming Ankara events against common availability windows.
- Filter sold-out events and insufficient known seat availability.
- Protect group operations through authentication and authorization.
- Preserve data integrity during concurrent invitation and
  availability operations.

The persistent group backend introduces five database tables
and 17 authenticated group API endpoints.

The existing manual group planning API remains supported
for backward compatibility. Its quick-planning frontend tab
has been removed.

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

Group event selection and the combined personal calendar API
are implemented. Group event selection is integrated into the
persistent group planning interface. Personal calendar frontend
verification remains a separate integration task.

### Persistent group planning interface

- Access persistent groups through the Groups section on the
  user profile page.
- Open the persistent group planner directly without legacy tabs.
- Load group memberships and received invitations automatically.
- Display common availability windows for registered group members.
- Allow group owners to open an event picker for each common window.
- Retrieve all matching event pages and filter results by the
  selected availability window.
- Prevent duplicate event cards across paginated results.
- Save selected existing events through the group events API.
- Display saved group events to all group members.
- Disable repeated selection of already saved events.
- Prevent duplicate submissions while a selection is pending.
- Preserve selected events after page reloads.
- Keep previously selected events visible after their start time.
- Protect group switching against stale asynchronous responses.
- Support responsive desktop and mobile layouts in light and
  dark themes.

Selecting an event creates a group event association.
It does not create a new source event, reserve seats,
or purchase tickets.

### Group planning interface verification

Latest interface verification: December 23, 2026.

| Verification | Result |
| --- | --- |
| Full backend regression | 810/810 passed |
| Frontend regression | 57/57 passed |
| Dedicated group planner tests | 21/21 passed |
| Image component tests | 29/29 passed |
| Map utility tests | 7/7 passed |
| Registered two-member browser workflow | Passed |
| Group owner event selection | Passed |
| Member visibility of selected events | Passed |
| Selection persistence after page reload | Passed |
| Duplicate selection prevention | Passed |
| Multiple common availability windows | Passed |
| Mobile layout and dark theme | Passed |
| Simulated multi-page event retrieval | Passed |
| Simulated stale picker response handling | Passed |
| Final browser regression | Passed |

The December 23 backend regression completed in 296.34 seconds.
All 867 backend and frontend test executions passed.

The 21 dedicated group planner tests are included in the
57 frontend tests and must not be counted twice.

Pagination and stale picker response tests use simulated API
responses. Exhaustive concurrent operation testing is not claimed.

The browser scenario initially returned eight possible events.
After the selected event's start time passed, seven upcoming
matches remained while the previously selected event was
preserved in the group's saved event list.

### Database compatibility and testing

The event discovery and group planning features have been
verified using SQLite and an isolated local PostgreSQL database.

Latest verification: December 22, 2026.

| Test scope | Result |
| --- | --- |
| Full SQLite backend regression | 810/810 passed |
| Dedicated persistent group tests | 53/53 passed |
| Dedicated persistent availability tests | 40/40 passed |
| Invitation version security tests | 16/16 passed |
| Related SQLite group regression | 232/232 passed |
| Group calendar tests | 43/43 passed |
| Frontend unit tests | 36/36 passed |
| JavaScript syntax checks | 26/26 passed |
| Controlled browser image checks | 8/8 passed |
| Previous PostgreSQL group regression | 187/187 passed |
| Previous PostgreSQL calendar integration | 238/238 passed |
| Final selected PostgreSQL regression | 264/264 passed |
| Previous selected PostgreSQL regression | 296/296 passed |
| PostgreSQL schema upgrade checks | 8/8 passed |
| Test database configuration safety checks | 20/20 passed |
| Turkish normalization diagnostic checks | 22/22 passed |

- Full SQLite regression duration: 225.22 seconds.
- Final selected PostgreSQL regression duration: 172.08 seconds.
- Related SQLite group regression duration: 147.24 seconds.
- Previous PostgreSQL group regression duration: 104.24 seconds.
- Failed tests in the latest regression runs: 0.
- Python syntax and dependency checks passed.
- Three existing FastAPI and Starlette deprecation warnings remain.

The selected PostgreSQL tests cover event discovery, filtering,
availability, group matching, seat information, coordinate
handling, persistent memberships, invitations, and concurrency.

PostgreSQL tests use an isolated local test database.
Full-project PostgreSQL compatibility is not claimed.

Subset and diagnostic results overlap with regression coverage
and must not be added together as unique test counts.

### Invitation version security: HTTP verification

On December 22, 2026, the updated invitation response contract
was verified through real HTTP requests against a separate
FastAPI server and an isolated temporary SQLite database.

| Verification | Result |
| --- | --- |
| Invitation rejection and reissue | Passed |
| Stale accept and reject requests (409 STALE_INVITATION) | 2/2 passed |
| Invalid request payloads (422) | 10/10 passed |
| Unauthorized invitation responses (404) | 4/4 passed |
| Replayed invitation responses (409) | 2/2 passed |
| Unauthorized group access (404) | 1/1 passed |
| Total negative HTTP scenarios | 19/19 passed |
| Current invitation acceptance | Passed |
| Membership and invitation persistence | Passed |
| SQLite integrity and foreign key checks | Passed |
| Isolated environment cleanup | Passed |

The reissued invitation retained its identifier and received
a strictly newer creation timestamp. Stale and invalid requests
did not modify invitation state or group membership.

The current invitation version was accepted successfully.
The final group contained exactly two unique members.

The temporary database was removed after verification.
The existing root test.db file remained unchanged, as verified
by its SHA-256 hash, and the main backend remained healthy.

These HTTP checks are separate from automated pytest counts.
Frontend invitation compatibility was verified through
the registered two-member browser workflow.
Final personal calendar frontend verification remains pending.

### End-to-end backend verification

On December 22, 2026, persistent group workflows were verified
through real HTTP requests against an isolated FastAPI server
and a temporary SQLite database.

| Verification | Result |
| --- | --- |
| Registered user and group workflow | Passed |
| Invitation acceptance and membership | Passed |
| Personal and common availability | Passed |
| Controlled event filtering | 10/10 correct |
| Historical strict-duration matching | 3 expected events |
| Historical strict-duration and known-seat matching | 2 expected events |
| Member result consistency | Passed |
| Pagination and stable ordering | Passed |
| Additional security and edge-case checks | 15/15 passed |
| Persistence after server restart | Passed |
| Temporary test environment cleanup | Passed |

The test scenario verified a shared availability window of
180 minutes for two registered group members.

After restarting the server, group ownership, memberships,
accepted invitations, personal availability, common availability,
and matching event results remained intact.

The temporary database was removed after verification.
The main development backend remained reachable.

These checks verify backend behavior and do not establish
completion of persistent group frontend integration,
personal calendar synchronization, or interest-based ranking.

### Group calendar and image reliability

- Group event selections are stored in group_events.
- Group owners can add and remove selected events.
- Group members can retrieve selected events.
- Personal calendars combine favorites and group selections.
- Duplicate calendar entries are eliminated by event identifier.
- Removing group selections does not remove personal favorites.
- Shared image handling validates image URLs.
- Failed image requests receive one retry before fallback.
- Map thumbnails use the shared image component.
- Category-based image fallbacks remain supported.

A read-only matching comparison was performed using the local
development database for December 23, 2026, 18:00-22:00,
with two participants.

| Matching policy | Result |
| --- | --- |
| Previous strict policy | 0 events |
| Updated flexible policy | 8 possible events |

All eight results had unknown end times and seat availability.
They are possible matches, not guaranteed full-duration matches.

The latest SQLite, selected PostgreSQL, and frontend regression
tests passed after integration with main (64991ab).
The updated matching policy was verified on both database engines.

### Current limitations

- Seat counts reflect the latest stored source information.
- Live seat availability and adjacent seats are not guaranteed.
- The legacy manual planning API does not persist participant data.
  Its quick-planning frontend interface is no longer exposed.
- The persistent group backend stores memberships, invitations,
  and individual availability intervals.
- The persistent group invitation interface and group event
  selection workflow have passed registered-user browser checks.
- Personal calendar backend and frontend integration are implemented.
  Final personal calendar browser verification remains pending.
- Interest-based group recommendation ranking is a separate
  team integration task.
- Invitations are in-application records, not external emails.
- Member removal and voluntary group departure are implemented.
  Invitation cancellation remains unsupported.
- Reissued invitations reuse their existing identifiers.
- Reissued invitations require the latest creation timestamp
  when accepting or rejecting them.
- Frontend clients must preserve the original timestamp precision.
- Event matching does not reserve seats or purchase tickets.
- Event matching depends on stored event start and end times.
- Stored event durations may not reflect actual session durations.
- Numeric coordinate validation does not guarantee physical
  venue location accuracy.
- Full Unicode casefold equivalence across all languages
  is not guaranteed.
- Passo integration remains unavailable due to access restrictions.

### Technical documentation

- [API Contract](docs/api-contract.md)
- [Database Schema](docs/db-schema.md)
- [Development Worklog](docs/worklog.md)

## Proje Yapısı

```
.
├── backend/   # API, veritabanı, servisler
├── frontend/  # Web arayüzü
├── ai/        # Kategorizasyon, öneri motoru, doğal dil arama modelleri
├── data/      # Scraper'lar ve veri temizleme script'leri
└── docs/      # API sözleşmesi, DB şeması ve diğer teknik dökümanlar
```

Her klasörün kendi README'si, o alandaki kurulum ve kullanım bilgilerini içerir.

## Kurulum ve Kullanım

- Backend kurulumu: [backend/README.md](backend/README.md) (FastAPI + SQLAlchemy, `uvicorn app.main:app --reload`)
- Frontend kurulumu: [frontend/README.md](frontend/README.md) (düz HTML/CSS/JS, Live Server veya XAMPP ile açılır)
- Deploy: [docs/deploy.md](docs/deploy.md)

## Geliştirme Süreci

Geliştirme süreci GitHub Issues ve commit geçmişi üzerinden takip edilir. Her haftalık görev
bir Issue olarak açılır ve ilgili commit'ler açıklayıcı mesajlarla bu Issue'lara referans verir.
Ayrıntılı, tarih sıralı çalışma kaydı için bkz. [docs/worklog.md](docs/worklog.md).
Her push ve `main`'e açılan pull request'te backend testleri GitHub Actions ile otomatik çalışır
(`.github/workflows/backend-tests.yml`).

## Takım Üyeleri

- Elifnaz: Etkinlik Verisi ve Keşif
- Seray: Kullanıcı ve Kişiselleştirme
- İrem: Akıllı Arama ve Etkileşim

### Automated scheduler verification

The local Windows scheduled task and the APScheduler
implementation support six-hour event refresh scheduling.

The verified Windows configuration uses four daily
triggers at 00:00, 06:00, 12:00 and 18:00
in the Europe/Istanbul timezone.

| Verification | Result |
|---|---|
| Controlled scheduler checks | 9/9 passed |
| Scraper runner regression tests | 11/11 passed |
| Previous six-module real execution | Passed |
| Current seven-module controlled execution | Passed |
| Windows scheduled task configuration | Passed |

The shared runner provides cross-platform locking,
database preparation, UTF-8 execution logs and
continued execution after individual module failures.

The previous real execution completed in approximately
50 minutes. The event tag backfill module was added
after that execution.

The first automatic run under the updated Windows
configuration and a complete live seven-module run
remain unverified.

Central server scheduling is not configured.
See backend/README.md for operational details.


### Final group planner integration verification

The assigned group planner UX tasks (1, 2 and 5) were
integrated with the team's group calendar and member
management implementations.

| Verification | Result |
| --- | --- |
| Full SQLite backend regression | 823/823 passed |
| Frontend regression | 63/63 passed |
| Total backend and frontend tests | 886/886 passed |
| JavaScript syntax validation | 32/32 passed |
| Merge conflict resolution | 5/5 resolved |
| Root test database preservation | Passed |

Browser verification confirmed profile navigation, persistent
group planning, shared availability, event selection and
immediate group calendar synchronization.

Independent availability removal and restoration were also
verified without removing the other member's availability
or previously selected events.

Three existing dependency deprecation warnings remain.
One HTTP 401 response was observed during availability
saving, followed by successful HTTP 200 responses.
Its exact cause was not established.

Member removal, voluntary departure, rapid group switching
and the personal calendar were not exhaustively browser-tested.
