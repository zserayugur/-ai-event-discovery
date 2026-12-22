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

**5. Technical implementation and verification**

- Explain shared venue coordinate validation.
- Explain Turkish-aware search on SQLite and PostgreSQL.
- Explain the VALUES CTE approach for large availability requests.
- Present the full SQLite regression result: 627/627 passed.
- Present the selected PostgreSQL regression result: 296/296 passed.
- Mention the PostgreSQL schema upgrade result: 8/8 passed.

**Demo preparation for Person 1**

- Use previously collected real event records.
- Verify that upcoming events exist before the presentation.
- Select a valid event with a usable stored duration.
- Prepare overlapping participant intervals around that event.
- Prepare examples of known and unknown seat information.
- Confirm that the group planner works with the selected account.
- Do not depend on live external scraper requests.
- Do not assume that seeded demo events appear in public discovery.

**Known limitations to explain if asked**

- Passo is not integrated because direct access was restricted.
- Stored event durations may not represent actual session durations.
- Seat availability is not a reservation guarantee.
- Registered friend relationships and calendar synchronization
  are not implemented by the group planner.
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

Latest local verification on December 21, 2026:

- Full SQLite backend regression: 627/627 passed.
- Selected PostgreSQL regression: 296/296 passed.
- PostgreSQL schema upgrade verification: 8/8 passed.
- No failures in the final regression runs.
- One existing Starlette/AnyIO deprecation warning remains.

PostgreSQL results cover selected test modules and must not
be presented as a full PostgreSQL backend regression.

**"Deploy ettiniz mi?"**
Henüz canlıya almadık; `docs/deploy.md`'de Render.com örneğiyle adımlar
belgelendi, bir hosting hesabı seçilince uygulanabilir. CI zaten GitHub
Actions ile her commit'te testleri otomatik çalıştırıyor.
