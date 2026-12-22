# Demo ve Sunum Planı (Hafta 8)

> Hazırlayan: İrem. Herkes kendi bölümünü sunar; bu doküman sırayı ve
> konuşulacak noktaları koordine etmek için bir taslaktır — kendi üslubunuza
> göre değiştirin.

## Demo öncesi hazırlık (sunumdan ~10 dk önce)

1. `cd backend && source .venv/bin/activate && uvicorn app.main:app --reload`
2. **Temiz ve tutarlı bir demo için:** `python -m scripts.seed_demo` çalıştırın
   (aynı isimde veri varsa tekrar eklemez, bozuk/yarım veri kalmışsa düzeltir).
3. Frontend'i açın: Live Server (port 5500) veya XAMPP.
4. Üç farklı demo kullanıcısıyla giriş yapılabileceğini unutmayın (`ayse@demo.com`
   vb., şifre `demo1234`) — kişiselleştirme ve öneri kısmı için birden fazla
   profil göstermek faydalı.
5. Tarayıcı sekmelerini önceden hazırlayın: ana sayfa, giriş, "Senin için",
   harita, takvim — sunum sırasında sekme değiştirmek demodan daha hızlı olur.

## Akış ve kim sunar

### 1. Açılış — proje tanıtımı (1-2 dk, birlikte veya İrem)
- Problem: Ankara'da etkinlik bulmak dağınık (Biletix, Passo, belediye siteleri
  ayrı ayrı). Çözüm: tek platform + yapay zekâ destekli keşif/öneri/arama.
- Takım ve sorumluluk dağılımı (kök `README.md`'deki tablo).

### 2. Person 1 (Elifnaz) - Event Data and Discovery

**1. Event collection and data processing**

- Explain the integrated event sources: Biletix, State Opera
  and Ballet, CSO Ada Ankara, and Cankaya Municipality.
- Explain Biletinial enrichment.
- Briefly demonstrate structured event data extraction.
- Explain automatic category classification and event tagging.
- Explain duplicate detection and timezone normalization.
- Describe automated scraper execution every six hours.
- Mention logging and failure isolation.
- Live scraper execution is not required during the presentation.

**2. Event discovery and filtering**

- Open the homepage and display collected Ankara events.
- Demonstrate Turkish-aware event title search.
- Demonstrate category filtering.
- Explain date, price, venue, and availability filters.
- Demonstrate event listing and pagination.
- Open an event detail page.
- Show event information, tags, venue, and ticket source link.

**3. Numeric seat availability**

- Show an event with known seat information, if available.
- Demonstrate unknown and sold-out states where available.
- Explain the difference between total capacity and available seats.
- Clarify that seat counts represent the latest stored source data,
  not guaranteed real-time availability.

**4. Group availability planner**

- Sign in with a valid user account.
- Open the group planner from the homepage.
- Add at least two participants.
- Enter overlapping availability intervals.
- Calculate common availability.
- Display matching events and group seat status.
- Demonstrate the known-seat filter.
- Open a matching event detail page.
- Explain that participants and intervals are entered manually.

**5. Persistent groups and registered friend availability**

- Explain the difference between manual and persistent group planning.
- Explain that both planners permit possible matches when
  event end times are unknown.
- Explain strict filtering with require_known_end=true.
- Distinguish confirmed time matches from unknown-end matches.
- Explain that unknown duration and seats are not guarantees.
- Present the local December 23 comparison: 0 strict matches
  versus 8 possible matches under the updated policy.
- Explain persistent group creation using registered user accounts.
- Demonstrate creating a group with the authenticated owner account.
- Invite another registered user using their email address.
- Switch to the invited user's account.
- Retrieve the received invitation and its creation timestamp.
- Accept the invitation using its original creation timestamp
  in the required JSON request body.
- Show that the accepted user becomes a group member.
- Submit personal availability intervals for both members.
- Retrieve common availability and member readiness information.
- Display events matching the complete common availability window.
- Explain group seat requirements and known-seat filtering.
- Explain authentication, ownership, and membership restrictions.
- Explain that group data remains stored in the database.
- Demonstrate owner-controlled group event selection.
- Demonstrate the combined personal calendar API.
- Explain duplicate elimination across favorites and group selections.
- Present 43 group calendar tests and 36 frontend unit tests.
- Present the final selected PostgreSQL regression: 264/264 passed.
- Use the FastAPI Swagger interface if the persistent group
  frontend integration is not ready.
- Do not present personal calendar synchronization or interest-based
  group ranking as completed until team integration is verified.

**6. Technical implementation and verification**

- Explain shared venue coordinate validation.
- Explain Turkish-aware search on SQLite and PostgreSQL.
- Explain the VALUES CTE approach for large availability requests.
- Explain the five persistent group database tables.
- Explain the 17 authenticated persistent group API endpoints.
- Explain transactional locking and database integrity constraints.
- Explain invitation version validation and stale response protection.
- Present the 16 additional invitation security tests.
- Present the 91 newly added automated tests.
- Present the full SQLite regression result: 810/810 passed.
- Present the related SQLite group regression: 232/232 passed.
- Present the previous PostgreSQL group regression: 187/187 passed.
- Mention the previous selected PostgreSQL regression: 296/296 passed.
- Mention the PostgreSQL schema upgrade result: 8/8 passed.
- Clarify that subset test results overlap with regression coverage.

**7. End-to-end backend verification**

- Explain the isolated HTTP testing environment.
- Present the successful registered-user invitation workflow.
- Present the independent invitation version HTTP verification.
- Demonstrate rejection and reissue with the same invitation ID
  and a strictly newer version.
- Demonstrate stale acceptance and rejection returning HTTP 409
  with STALE_INVITATION.
- Present ten invalid payload checks returning HTTP 422.
- Present four unauthorized response checks returning HTTP 404.
- Demonstrate successful acceptance using the current version.
- Demonstrate two replay checks returning HTTP 409.
- Present the unauthorized group access check returning HTTP 404.
- Present the total negative HTTP result: 19/19 passed.
- Confirm exactly two unique group members after acceptance.
- Present successful database integrity and foreign key checks.
- Clarify that HTTP results are separate from pytest counts.
- Clarify that frontend compatibility remains unverified.
- Present the 180-minute common availability scenario.
- Explain the ten controlled event records and filtering results.
- Present historical strict-duration HTTP results: three matches
  and two matches with known-seat filtering.
- Present the 15 successful security and edge-case checks.
- Explain how invalid requests preserve existing availability.
- Explain how restarting the server verified database persistence.
- Clarify that the temporary test database was safely removed.
- Distinguish automated regression results from HTTP verification.
- Do not claim that pending frontend or calendar integration
  was covered by these backend checks.

**Demo preparation for Person 1**

- Use previously collected real event records.
- Verify that upcoming events exist before the presentation.
- Select a valid event with a usable stored duration.
- Prepare overlapping participant intervals around that event.
- Prepare examples of known and unknown seat information.
- Confirm that the manual group planner works with the selected account.
- Prepare two registered accounts for persistent group demonstration.
- Prepare valid authentication tokens for API demonstrations.
- Prepare overlapping availability intervals for both accounts.
- Verify group creation, invitation acceptance, and event matching.
- Prepare the Swagger interface at http://127.0.0.1:8000/docs
  as a fallback for incomplete frontend integration.
- Use demonstration accounts rather than personal credentials.
- Do not depend on live external scraper requests.
- Do not assume that seeded demo events appear in public discovery.

**Known limitations to explain if asked**

- Passo is not integrated because direct access was restricted.
- Stored event durations may not represent actual session durations.
- Seat availability is not a reservation guarantee.
- The original manual planner does not persist participant data.
- Persistent groups, invitations, and member availability are
  implemented in the backend.
- The persistent group invitation interface is integrated from main.
  Final browser verification remains pending.
- Personal calendar backend is implemented; frontend verification remains pending.
- Interest-based group ranking is a separate team integration task.
- Invitations are in-application records, not external emails.
- Member removal and invitation cancellation are not implemented.
- Reissued invitations reuse their existing identifiers but require
  the latest creation timestamp for response operations.
- Frontend compatibility with the updated invitation response
  contract must be verified before the final demonstration.
- Full-project PostgreSQL compatibility is not claimed.

### 3. Kişi 2 (Seray) — Kullanıcı ve kişiselleştirme
- Kayıt ol / giriş yap akışı.
- İlgi alanı seçimi (cold start ekranı).
- "Senin için" sayfası: öneri nedeni ("X ilgin nedeniyle", "Şu sıralar
  popüler" gibi) göster — **iki farklı demo kullanıcıyla** farklı önerilerin
  çıktığını göstermek, kişiselleştirmenin gerçekten çalıştığını kanıtlar.
- Favori ekleme / "ilgilenmiyorum" sinyali ver, önerinin değiştiğini göster.

### 4. Kişi 3 (İrem) — Akıllı arama ve etkileşim
- **Doğal dil arama:** arama çubuğuna `"bu hafta sonu ucuz bir konser"` yaz,
  sonuçların doğru filtrelendiğini ve `parsed_filters`'ın (API yanıtında,
  isterseniz tarayıcı DevTools → Network'te) ne anladığını gösterdiğini anlat.
- **Benzer etkinlikler:** bir etkinlik detayında "bunu sevenler şunu da
  sevdi" listesini göster; birkaç kullanıcı aynı etkinlikleri favorilediyse
  bunun nasıl ortaya çıktığını kısaca anlat (iş birlikçi filtreleme).
- **Harita görünümü:** kategori/tarih filtreleriyle pin'lerin değiştiğini,
  bir pin'e tıklayınca detay panelinin açıldığını göster.
- **Takvim görünümü:** aya göz at, bir güne tıkla, o günün etkinliklerini göster.
- **CI:** GitHub'da Actions sekmesini aç, her push'ta testlerin otomatik
  çalıştığını göster (yeşil tik). `docs/deploy.md`'ye değinmek yeterli,
  canlı bir deploy şart değil.

### 5. Teknik özet (birlikte, ~1 dk)
- API sözleşmesi + DB şeması 1. haftada birlikte belirlendi (`docs/api-contract.md`,
  `docs/db-schema.md`).
- Backend'de toplam test sayısını göster: `pytest -q` çıktısındaki "N passed".
- Commit/Issue geçmişinin düzenli olduğunu GitHub'da göster (haftalık issue'lar,
  her birinin ilgili commit'lere referans vermesi).

### 6. Sorular ve gelecek işler
- Aşağıdaki "Olası sorular" bölümüne bakın.
- Yol haritası: scraper'ın gerçek veride ölçeklenmesi, gerçek bir deploy,
  öneri değerlendirmesi (precision@k).

## Olası sorular ve dürüst cevaplar

**"Are these real events?"**

The event discovery pipeline collects real event records from
integrated external sources. Seeded demonstration records may
also exist for testing other application features.

Public event discovery excludes demo and synthetic records,
example source URLs, and scraper records without valid source
links according to the existing visibility rules.

The Person 1 demonstration should use previously collected
real events rather than depend on live scraper execution.

Passo is not currently integrated because direct requests
returned HTTP 403 access restrictions.

**"Öneri motoru nasıl çalışıyor?"**
İçerik tabanlı (ilgi alanı + favori + puan + tıklama sinyalleri) ve iş
birlikçi filtreleme (benzer kullanıcıların beğendikleri) hibrit olarak
çalışıyor; hiç sinyal yoksa (yeni kullanıcı) popüler ve yakın tarihli
etkinliklere düşülüyor (cold start).

**"Doğal dil arama bir LLM mi kullanıyor?"**
Hayır, kural tabanlı bir ayrıştırıcı ("ucuz", "bu hafta sonu" gibi kalıpları
filtreye çeviriyor). Maliyetsiz, deterministik ve test edilmesi kolay olduğu
için bu yaklaşım seçildi; arayüz sabit kalacağı için ileride bir LLM'e
geçmek mümkün.

**"How many automated tests do you have?"**

Latest local verification on December 22, 2026:

- Full SQLite backend regression: 810/810 passed.
- Final selected PostgreSQL regression: 264/264 passed.
- Frontend unit tests: 36/36 passed.
- JavaScript syntax checks: 26/26 passed.
- Dedicated persistent group tests: 53/53 passed.
- Dedicated persistent availability tests: 40/40 passed.
- Related SQLite group regression: 232/232 passed.
- Previous PostgreSQL group regression: 187/187 passed.
- Previous selected PostgreSQL regression: 296/296 passed.
- PostgreSQL schema upgrade verification: 8/8 passed.
- No failures in the latest regression runs.
- Three existing FastAPI and Starlette deprecation warnings remain.
- Full SQLite regression duration: 225.22 seconds.
- Final selected PostgreSQL duration: 172.08 seconds.
- Related SQLite group regression duration: 147.24 seconds.
- Related PostgreSQL group regression duration: 104.24 seconds.

The 91 new tests are included in the full SQLite regression.
Subset results must not be added together as unique test counts.

PostgreSQL results cover selected test modules and must not
be presented as a full PostgreSQL backend regression.

**"Deploy ettiniz mi?"**
Henüz canlıya almadık; `docs/deploy.md`'de Render.com örneğiyle adımlar
belgelendi, bir hosting hesabı seçilince uygulanabilir. CI zaten GitHub
Actions ile her commit'te testleri otomatik çalıştırıyor.

## Scheduler Demonstration Evidence

The Person 1 presentation can demonstrate automated
event refresh without executing live external requests.

Show the following verified evidence:

- Four enabled Windows daily triggers:
  00:00, 06:00, 12:00 and 18:00.
- APScheduler six-hour configuration.
- Shared runner module order and failure isolation.
- Previous successful six-module execution log.
- Controlled scheduler checks: 9/9 passed.
- Scraper runner regression tests: 11/11 passed.
- Preserved task action, checked settings and principal.

Explain that the event tag backfill module was added
after the recorded live execution.

The current seven-module runner passed controlled tests,
but a complete live seven-module execution has not yet
been verified.

The updated Windows configuration was verified before
its first scheduled automatic execution.

Do not claim that central server scheduling is deployed
or that every external event source is fully covered.

Use existing logs and test results during the presentation
instead of waiting for a live scraper execution.
