# Yapay Zeka

Platformun yapay zeka bileşeni, etkinlik metinlerini **anlam vektörlerine**
(cümle gömmeleri, *sentence embeddings*) çeviren çok dilli bir dil modelidir.
Aynı vektörler üç özelliği besler: kişiye özel öneriler, benzer etkinlikler ve
doğal dille arama. Kod `backend/app/services/embeddings.py` dosyasındadır.

## Model

| | |
|---|---|
| Model | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` |
| Tür | Transformer tabanlı cümle gömme modeli (12 katman, 384 boyut) |
| Dil | 50+ dil, Türkçe dahil |
| Çalıştırma | `fastembed` (ONNX Runtime), CPU, PyTorch gerekmez |
| Boyut | ~220 MB, ilk açılışta bir kez `backend/.model_cache/` klasörüne iner |
| Hız | 492 etkinlik ~8 sn (bir kez); sonra vektörler diskten okunur |

Neden bu model: ücretsiz ve yerelde çalışıyor (API anahtarı, maliyet ve internet
bağımlılığı yok), Türkçeyi anlıyor ve dizüstü bilgisayarda hızlı. Anlamca yakın
iki metnin vektörleri de yakındır: "gülmek istiyorum" sorgusu, başlığında bu
kelimeler geçmeyen stand-up gösterilerini bulur.

**Yedek:** Paket kurulamaz veya model indirilemezse sistem kelime köklerinden
TF-IDF vektörlerine düşer (`backend/.env`: `EMBEDDING_BACKEND=auto | model | tfidf | off`).
Demo her durumda çalışır, `off` eski davranışa döner.

## Nerede kullanılıyor?

1. **Öneri motoru** (`app/services/recommender.py`). Kullanıcının favori, puan ve
   tıklama sinyallerinden ağırlıklı bir **zevk profili vektörü** çıkarılır
   ("ilgilenmiyorum" ve düşük puan negatif ağırlıkla girer, o tarzdan uzaklaştırır).
   Her aday etkinlik bu profile benzerliğiyle puanlanır ve kategori tercihi,
   iş birlikçi filtreleme, yakınlık ve popülerlikle birleştirilir:

   | Sinyal | Pay (iş birlikçi varken) | Pay (yokken) |
   |---|---|---|
   | Kategori tercihi | 0.25 | 0.30 |
   | **Anlam profili (YZ)** | **0.35** | **0.45** |
   | İş birlikçi filtreleme | 0.25 | – |
   | Tarih yakınlığı | 0.10 | 0.15 |
   | Popülerlik | 0.05 | 0.10 |

   Liste en sonda çeşitlendirilir (bkz. Değerlendirme): kategori oranları
   kullanıcının ilgi oranlarını izler, 20 önerinin 2'si keşif önerisidir ve
   birbirinin tekrarı olan etkinlikler art arda gelmez. Etkinliği olmayan bir
   kategoriye ilgi (ör. "sergi"), adı onu içeren kategoriye aktarılır ("Müze / Sergi").

   Öneri gerekçesi açıklanabilir: en büyük katkı anlam profilinden geliyorsa,
   adaya en çok benzeyen, kullanıcının beğendiği etkinlik gösterilir:
   *"Beğendiğin “Hamlet” etkinliğine benziyor"*.

2. **Benzer etkinlikler** (`app/services/similarity.py`). Ortak beğeni sinyaline
   (0.5) içerik benzerliği (0.4) ve aynı kategori bonusu (0.1) eklenir. Hiç
   beğenisi olmayan yeni bir etkinlik için de konusu ve tarzı benzeyenler bulunur.

3. **Doğal dille arama** (`app/api/routes/search.py`). Kural tabanlı ayrıştırıcı
   tarih, fiyat ve kategoriyi çıkarır; kalan serbest metin vektöre çevrilip
   etkinliklerle karşılaştırılır. Kelimesi geçen etkinlikler üstte kalır, kelimesi
   geçmeyen ama anlamca yakın olanlar (en fazla 15) eklenir.

4. **Akıllı etiketler** (`app/services/ai_tags.py`). Elifnaz'ın etiket tabloları
   kullanılır, yeni tablo yoktur. Kelime etiketleri (Çocuk, Atölye, Caz, Stand-up...)
   artık bütün etkinliklere uygulanıyor (eskiden yalnızca scraper'ın yeni eklediklerine).
   Metinde kelime olarak geçmeyen nitelikler sıfır örnekli sınıflandırmayla
   (*zero-shot*) atanır: "Eğlenceli", "Gece hayatı", "Aile" etiketlerinin her biri
   için birkaç örnek cümle yazıldı, etkinliğin vektörü bunlara yeterince benziyorsa
   etiket eklenir. "Romantik" için model güvenilir değildi (genel konserleri de
   romantik buluyordu), bu etiket açıklamadaki aşk / sevgili / romantik
   kelimelerinden atanır. Aramada "çocuklarla", "sevgilimle", "gülmek istiyorum"
   gibi ifadeler etiketlere çevrilir ve o etiketi taşıyan etkinlikler en üste gelir.
   "çocuk etkinlikleri" araması 4 yerine 65 sonuç veriyor. Etiketler uygulama
   açılışında güncellenir; elle çalıştırmak için `python -m scripts.backfill_event_tags`.
   Kaynak bilgisi de kullanılır: Biletix adresindeki `family` grubu Aile/Çocuk etiketi
   verir. Açıklamada yaş yazıyorsa ("Yaş Sınırı: 13+", "(5-7 Yaş)") `min_age`/`max_age`
   olarak kaydedilir (yaklaşan 439 etkinliğin 22'sinde var). "5 yaşındaki çocuğum için"
   araması yaşı uymayanları eler, aralığı uyanları öne alır, yaş bilgisi olmayanları
   elemez. Sitelerde "genel izleyici" gibi bir alan yok; DOB API'sinin tür alanları boş.
   Saat ve ilçe (`app/services/query_context.py`): "bu akşam", "sabah", "hafta içi"
   başlangıç saatine/gününe göre süzer; "Çankaya'da", "keçiörendeki" mekan koordinatını
   ana sayfanın ilçe sınırlarıyla (frontend/js/ankara-districts.js) eşleştirir.
   Sınır: etiketler açıklamalar kadar iyidir, ruh hali etiketlerinde hata payı vardır
   ve elimizde etiketli test verisi olmadığı için yalnızca elle örnek kontrol yapıldı.

### Uygulama ayrıntıları

- Etkinlik metni: başlık + kategori + mekan + açıklamanın ilk 600 karakteri.
- Etkinlik-etkinlik benzerliğinde başlık ve açıklama ayrı kodlanıp ortalanır
  (uzun opera librettoları başlığı bastırıyordu) ve vektörler merkezlenir
  (ortalama vektör çıkarılır; aksi halde kısa metinli bazı etkinlikler herkese
  benzer çıkıyordu, bkz. *hubness*). Şehir adı "Ankara" ayırt edici olmadığı
  için bu metinlerden çıkarılır.
- Aynı gösterinin farklı seansları "benzer" diye önerilmez.
- Vektörler bellekte ve diskte önbelleklenir; yalnızca yeni veya metni değişen
  etkinlikler yeniden kodlanır. Uygulama açılışında arka planda hazırlanır.

## Değerlendirme

`python -m scripts.evaluate_recommender` (backend klasöründe). Gizle-öner-ölç:
her kullanıcının favorilerinin %30'u gizlenir, motor kalan sinyallerle öneri
üretir, gizlenenlerin ilk k öneride yakalanma oranı ölçülür. Gerçek kullanıcı
sayısı az olduğu için sentetik veri kullanılır (80 kullanıcı, 75 etkinlik).
Etkinliklerin kategoriye görünmeyen gizli bir tarzı vardır (ör. konserde caz /
rock / klasik) ve tarz gerçek veride olduğu gibi yalnızca açıklamada görünür.

Sonuç (seed=42, model). Kategori@10: ilk 10 öneride ortalama kaç farklı kategori var.

| Strateji | P@5 | R@5 | HR@5 | P@10 | R@10 | HR@10 | Kategori@10 |
|---|---|---|---|---|---|---|---|
| Rastgele | 0.015 | 0.037 | 0.075 | 0.022 | 0.119 | 0.200 | 4.60 |
| Popüler (cold start) | 0.020 | 0.056 | 0.100 | 0.020 | 0.113 | 0.200 | 4.65 |
| İçerik tabanlı | 0.087 | 0.244 | 0.400 | 0.084 | 0.481 | 0.688 | 1.30 |
| Hibrit (içerik + iş birlikçi), önceki motor | 0.087 | 0.244 | 0.412 | 0.087 | 0.506 | 0.675 | 1.59 |
| Yapay zeka (içerik + anlam profili) | 0.105 | 0.287 | 0.487 | 0.095 | 0.556 | 0.750 | 1.44 |
| Hibrit + yapay zeka, çeşitlilik yok | 0.122 | 0.344 | 0.537 | 0.092 | 0.531 | 0.725 | 1.52 |
| **Hibrit + yapay zeka + çeşitlilik (canlı motor)** | 0.092 | 0.269 | 0.438 | 0.085 | 0.494 | 0.675 | **3.29** |

Yapay zeka katmanı ilk 5 önerideki isabeti (R@5) önceki motora göre 0.244'ten
0.344'e çıkarıyor (%41 artış); en az bir isabet alan kullanıcı oranı %41'den
%54'e yükseliyor. Üç farklı tohumda (42, 7, 123) R@5'te önceki motoru her
seferinde geçti.

Ancak saf puan sıralaması tek tip listeler üretiyordu: ilk 10 öneride ortalama
1.5 kategori; gerçek veride konser ve tiyatro ilgisi olan bir kullanıcıya 20
önerinin 20'si de konser çıkıyordu. Canlı motor bu yüzden listeyi kalibre eder
(Steck, *Calibrated Recommendations*, RecSys 2018): kategori oranları
kullanıcının ilgi oranlarını izler (konser %55, tiyatro %35 → 20 önerinin ~10'u
konser, ~5'i tiyatro), 20 önerinin 2'si hiç ilgi gösterilmemiş kategorilerden
keşif önerisidir, sıralamada da aynı kategoriden ve anlamca birbirine çok
benzeyen etkinlikler art arda gelmez (MMR). Kategori çeşitliliği 1.52'den
3.29'a çıkıyor; bedeli R@5'te 0.344'ten 0.269'a düşüş, yine de önceki motorun
(0.244) üstünde. Bu bilinen doğruluk-çeşitlilik ödünleşimidir: değerlendirme
gizlenen favorileri ölçtüğü için en sevilen kategoride ısrar etmeyi ödüllendirir,
kullanıcının sıkılmasını ölçmez. Üç tohumun ortalamasında R@5 kaybı küçüktür
(0.317 → 0.304).

TF-IDF yedeğiyle (`--backend tfidf`) sonuçlar benzerdir, çünkü sentetik
açıklamalarda tarz kelimeleri tekrarlanıyor; gerçek veride ise model eş
anlamlıları ve kavramları yakalıyor ("gülmek istiyorum" → stand-up,
"çocuklarla" → çocuk atölyeleri), TF-IDF yalnızca ortak kelimeleri.

Sınırlar: sentetik veri modelin gücünü kesin ölçmez, gerçek kullanıcı verisi
biriktikçe `--db` ile tekrar ölçülmeli. Küçük model (MiniLM) bazen genel
sorgularda ("dans gösterisi") alakasız sonuçlar da getirebiliyor.
