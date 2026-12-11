# Ankara mahalle sınırları

Harita sayfası (`frontend/search/map.html`) mahalle sınırlarını buradan okur.
Dosyalar `backend/scripts/build_neighborhoods.py` ile OpenStreetMap'ten bir kez indirilir:

```
cd backend
python -m scripts.build_neighborhoods            # 25 ilçe, birkaç dakika sürer
python -m scripts.build_neighborhoods cankaya    # sadece bir ilçe
```

- `<ilce-id>.json`: o ilçenin mahalleleri (GeoJSON, sadeleştirilmiş).
- `index.json`: dosyası olan ilçelerin listesi. Betik her çalıştığında güncellenir.

Bir ilçenin dosyası yoksa harita o ilçe için Overpass API'ye tarayıcıdan bir kez istek atar
ve sonucu tarayıcıda 30 gün saklar. Veri: © OpenStreetMap katkıcıları (ODbL).
