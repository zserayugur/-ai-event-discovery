# Öneri Motorunun Değerlendirmesi

**Hazırlayan:** Seray (kullanıcı ve kişiselleştirme) · Rapordaki "Öneri sistemi" bölümünün değerlendirme kısmı

## 1. Neyi ölçtük?

"Senin için" listesini üreten öneri motorunun (`backend/app/services/recommender.py`), kullanıcının
gerçekten beğeneceği etkinlikleri listenin üst sıralarına koyup koyamadığını ölçtük. Dört strateji
karşılaştırıldı:

| Strateji | Açıklama |
|---|---|
| Rastgele | Yaklaşan etkinliklerden rastgele seçim. Alt sınır olarak kullanıldı. |
| Popüler (cold start) | Giriş yapmamış ya da hiç sinyali olmayan kullanıcıya gösterilen liste: favori sayısı (%60) + tarihin yakınlığı (%40). |
| İçerik tabanlı | Kullanıcının ilgi alanları ile favori/puan/tıklama verdiği etkinliklerin kategorilerinden bir kategori tercihi çıkarılır. Puan: tercih %70, yakınlık %20, popülerlik %10. |
| Hibrit | Canlıdaki motor. İçerik tabanlı puana kullanıcı tabanlı iş birlikçi filtreleme eklenir (`collaborative.py`, kosinüs benzerliği, en yakın 20 komşu). Paylar: tercih %45, iş birlikçi %30, yakınlık %15, popülerlik %10. |

## 2. Yöntem

Çevrimdışı "gizle, öner, ölç" yöntemi (`backend/app/services/evaluation.py`):

1. En az 2 favorisi olan her kullanıcının favorilerinin %30'u (en az 1) gizlenir. Bunlar test kümesidir.
2. Motor, kalan sinyallerle kullanıcıya öneri listesi üretir.
3. Gizlenen etkinliklerin listenin ilk *k* sırasında çıkıp çıkmadığına bakılır.
4. Veritabanı değişikliği geri alınır, sıradaki kullanıcıya geçilir. Bütün stratejiler aynı gizlenen
   favorileri görür, karşılaştırma bu yüzden adildir.

Ölçütler (kullanıcılar üzerinden ortalama):

- **Precision@k:** ilk *k* önerinin ne kadarı gerçekten beğenilen (gizlenen) etkinlik.
- **Recall@k:** gizlenen etkinliklerin ne kadarı ilk *k* öneride yakalandı.
- **Hit rate@k (HR@k):** ilk *k* öneride en az bir isabet olan kullanıcıların oranı.

### Veri

Platformun henüz gerçek kullanıcısı yok; demo verisinde (`scripts/seed_demo.py`) 4 kullanıcı var ve
bu, anlamlı bir ölçüm için az. Bu yüzden ölçüm **sentetik veriyle** yapıldı
(`backend/scripts/evaluate_recommender.py`, bellekte ayrı bir SQLite veritabanı kurar, asıl veriye dokunmaz):

- 5 kategori × 15 = 75 yaklaşan etkinlik, 80 kullanıcı.
- Her kullanıcı 1–2 kategoriyi sever ve kayıtta bunların en az birini ilgi alanı olarak seçer.
- Her etkinliğin kategorinin göstermediği gizli bir "tarzı" vardır (ör. konserde caz / rock / klasik);
  kullanıcılar bir tarzı daha çok sever. Favorilerin ~%60'ı sevdiği kategori ve tarzdan, ~%25'i sevdiği
  kategorinin diğer tarzlarından, ~%15'i tamamen rastgeledir (gürültü).

Gizli tarz, gerçek hayattaki "aynı kategoride farklı zevkler" durumunu taklit etmek için eklendi. İçerik
tabanlı motor bunu göremez; iş birlikçi filtreleme ise aynı tarzı seven kullanıcıların favorileri üzerinden
dolaylı olarak yakalayabilir. Bu varsayım hibrit yöntemin lehinedir; sonuçları okurken bunu hesaba katmak gerekir.

## 3. Sonuçlar

Üç farklı rastgelelik tohumu (42, 7, 2026) ile çalıştırılıp ortalaması alındı. Her çalıştırmada 80 kullanıcının hepsi ölçüldü.

| Strateji | P@5 | R@5 | HR@5 | P@10 | R@10 | HR@10 |
|---|---|---|---|---|---|---|
| Rastgele | 0.030 | 0.098 | 0.150 | 0.030 | 0.198 | 0.292 |
| Popüler (cold start) | 0.024 | 0.077 | 0.121 | 0.030 | 0.185 | 0.296 |
| İçerik tabanlı | 0.086 | 0.267 | 0.379 | 0.090 | 0.558 | 0.721 |
| **Hibrit (içerik + iş birlikçi)** | **0.105** | **0.327** | **0.471** | **0.096** | **0.602** | **0.750** |

Tekrar üretmek için (backend klasöründe):

```bash
python -m scripts.evaluate_recommender --seed 42
python -m scripts.evaluate_recommender --seed 7
python -m scripts.evaluate_recommender --seed 2026
```

## 4. Yorum

- **Kişiselleştirme belirgin fark yaratıyor.** İçerik tabanlı motor, ilk 10 öneride gizlenen favorilerin
  %56'sını yakalıyor; rastgele listede bu oran %20. Kullanıcıların %72'si ilk 10 öneride en az bir isabet görüyor.
- **İş birlikçi sinyal özellikle listenin en üstünü iyileştiriyor.** Hibrit motor ilk 5'te recall'u
  0.267'den 0.327'ye, hit rate'i 0.379'dan 0.471'e çıkarıyor. İlk 10'da fark küçülüyor (0.558 → 0.602),
  çünkü 10 öneride içerik tabanlı motor da kullanıcının sevdiği kategorinin etkinliklerinin çoğunu zaten kapsıyor.
- **Popüler liste bu veride rastgeleden iyi değil.** Sentetik veride popülerlik tarzlara eşit dağıldığı
  için popüler liste kişiye özel bilgi taşımıyor. Popüler liste yalnızca hiç sinyali olmayan kullanıcı için
  makul bir başlangıç (cold start); kullanıcı ilgi alanı seçer seçmez içerik tabanlı puana geçiliyor.
- Precision değerleri düşük görünüyor ama bu yöntemin doğal sonucu: kullanıcı başına yalnızca 1–3 etkinlik
  gizlendiği için P@5'in ulaşabileceği üst sınır da düşük (ör. 2 gizli etkinlikte en fazla 0.4).

## 5. Sınırlar ve sonraki adımlar

- Sonuçlar sentetik veriye dayanıyor; gerçek kullanıcı davranışı farklı olabilir. Gerçek kullanıcı verisi
  biriktiğinde aynı betik `--db` seçeneğiyle gerçek veritabanında çalıştırılabilir.
- Ölçüm yalnızca favorileri hedef alıyor; puan ve tıklama sinyalleri motorun girdisi olarak kullanılıyor
  ama test kümesinde yok.
- Ağırlıklar (ör. hibrit paylar 0.45 / 0.30 / 0.15 / 0.10) elle seçildi. Bu betik ile farklı ağırlıklar
  denenip en iyisi seçilebilir.
- Zaman boyutu yok: gerçek sistemde etkinlikler geçip gidiyor; gizlenen favori yerine "sonradan favorilenen"
  etkinliklerle zamana göre ayırmak daha gerçekçi olur.
