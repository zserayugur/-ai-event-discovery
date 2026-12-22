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

Sonuç (seed=42, model):

| Strateji | P@5 | R@5 | HR@5 | P@10 | R@10 | HR@10 |
|---|---|---|---|---|---|---|
| Rastgele | 0.015 | 0.037 | 0.075 | 0.022 | 0.119 | 0.200 |
| Popüler (cold start) | 0.020 | 0.056 | 0.100 | 0.020 | 0.113 | 0.200 |
| İçerik tabanlı | 0.087 | 0.244 | 0.400 | 0.084 | 0.481 | 0.688 |
| Hibrit (içerik + iş birlikçi), önceki motor | 0.087 | 0.244 | 0.412 | 0.087 | 0.506 | 0.675 |
| Yapay zeka (içerik + anlam profili) | 0.105 | 0.287 | 0.487 | 0.095 | 0.556 | 0.750 |
| **Hibrit + yapay zeka (canlı motor)** | **0.122** | **0.344** | **0.537** | 0.092 | 0.531 | 0.725 |

Yapay zeka katmanı ilk 5 önerideki isabeti (R@5) önceki motora göre 0.244'ten
0.344'e çıkarıyor (%41 artış); en az bir isabet alan kullanıcı oranı %41'den
%54'e yükseliyor. Üç farklı tohumda (42, 7, 123) canlı motor R@5'te önceki
motoru her seferinde geçti. TF-IDF yedeğiyle (`--backend tfidf`) sonuçlar
benzerdir, çünkü sentetik açıklamalarda tarz kelimeleri tekrarlanıyor; gerçek
veride ise model eş anlamlıları ve kavramları yakalıyor ("gülmek istiyorum" →
stand-up, "çocuklarla" → çocuk atölyeleri), TF-IDF yalnızca ortak kelimeleri.

Sınırlar: sentetik veri modelin gücünü kesin ölçmez, gerçek kullanıcı verisi
biriktikçe `--db` ile tekrar ölçülmeli. Küçük model (MiniLM) bazen genel
sorgularda ("dans gösterisi") alakasız sonuçlar da getirebiliyor.
