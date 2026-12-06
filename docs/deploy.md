# Deploy (Taslak)

> Bu doküman İrem'in Hafta 7 görevi kapsamında hazırlandı. Takım henüz bir
> hosting hesabı seçmediği için gerçek bir siteye deploy edilmedi; aşağıdaki
> adımlar hazır olduğunda (ör. bir Render hesabıyla) uygulanabilir.

## CI

`.github/workflows/backend-tests.yml`: her push ve `main`'e açılan her pull
request'te backend testleri (`pytest`) otomatik çalışır. Testler SQLite
kullandığı için ek bir veritabanı servisi gerekmez.

## Backend deploy (örnek: Render.com, ücretsiz katman)

1. GitHub reposunu Render'da bir **Web Service** olarak bağla.
2. Ayarlar:
   - **Root directory:** `backend`
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. Ortam değişkenleri (`.env.example`'daki alanlar):
   - `DATABASE_URL` — geliştirmede SQLite yeterli ama Render'ın dosya sistemi
     her deploy'da sıfırlanır; **kalıcı veri için ücretsiz bir Render Postgres
     eklentisi oluşturup** oradan verilen `postgresql://...` bağlantı
     dizesini kullan (önündeki `postgresql://`'u `postgresql+psycopg2://`
     yap, `psycopg2-binary` zaten `requirements.txt`'te var).
   - `JWT_SECRET` — uzun, rastgele bir değer (prod'da `.env.example`'daki
     varsayılanı kullanma).
   - `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS` — isteğe bağlı, varsayılanlar yeterli.
4. Deploy sonrası `GET /api/health` ile servisin ayakta olduğunu doğrula.

## Frontend deploy

Frontend düz HTML/CSS/JS olduğu için herhangi bir statik hosting yeterli
(GitHub Pages, Netlify, Render Static Site). Deploy etmeden önce **iki
manuel adım** gerekiyor:

1. `frontend/js/api.js` içindeki `API_BASE` sabiti şu an
   `http://127.0.0.1:8000/api`'ye sabit — deploy edilen backend'in gerçek
   URL'siyle güncellenmeli (örn. `https://<servis-adın>.onrender.com/api`).
2. Backend'deki CORS ayarı (`backend/app/main.py`, `CORSMiddleware`) şu an
   sadece localhost'u kabul ediyor; `allow_origins` listesine deploy edilen
   frontend'in gerçek origin'i eklenmeli.

## Sunum/demo için alternatif

Ders projesinin değerlendirmesi kod ve commit geçmişi üzerinden yapıldığından,
gerçek bir public deploy şart değilse sunumda yerel ortamda çalıştırmak
(`backend/README.md`'deki kurulum adımları) yeterlidir. Bu doküman, takım
isterse gerçek bir deploy'a geçmek için referans olması amacıyla hazırlandı.
