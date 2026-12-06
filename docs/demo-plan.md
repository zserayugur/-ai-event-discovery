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

### 2. Kişi 1 (Elifnaz) — Etkinlik verisi ve keşif
- Scraper'ın ne yaptığını kısaca anlat (Biletix'ten JSON-LD ile veri çekme,
  kategori/etiket çıkarımı) — **demoda canlı çalıştırmak zorunlu değil**,
  kod üzerinden gösterilebilir (bkz. "Olası sorular" altındaki veri notu).
- Ana sayfa: etkinlik listesi, arama kutusu, kategori filtresi.
- Bir etkinliğe tıkla → detay sayfası.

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

**"Bu etkinlikler gerçek mi?"**
Hayır — demoda `scripts/seed_demo.py` ile eklenen örnek veri kullanılıyor.
Gerçek veri için Biletix scraper'ı (`app/scrapers/biletix_scraper.py`) yazıldı
ve çalışıyor, ama şu an sitemap'teki ilk 10 URL'yle sınırlı ve yalnızca şehri
tam olarak "Ankara" olan etkinlikleri alıyor — düzenli ve kapsamlı çalışacak
şekilde ölçeklendirilmesi devam eden bir iş (bkz. `docs/worklog.md`).
Bunu saklamak yerine "yol haritamızda" demek daha güçlü bir cevap.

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

**"Testleriniz var mı, kaç tane?"**
`pytest -q` ile gösterin — şu an 57 test geçiyor, her özellik için ayrı test
dosyaları var.

**"Deploy ettiniz mi?"**
Henüz canlıya almadık; `docs/deploy.md`'de Render.com örneğiyle adımlar
belgelendi, bir hosting hesabı seçilince uygulanabilir. CI zaten GitHub
Actions ile her commit'te testleri otomatik çalıştırıyor.
