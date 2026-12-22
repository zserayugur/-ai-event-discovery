"""Etkinlik saatleri için tek saat dilimi kuralı.

Veritabanında etkinlik tarihleri (events.start_date / end_date) Ankara yerel
saatiyle ve saat dilimi bilgisi OLMADAN tutulur: "2026-12-26 20:00" sahnenin
Ankara'daki saatidir. SQLite saat dilimi bilgisini zaten saklamaz; eskiden
UTC ve +03:00 değerler karışık yazıldığı için (Çankaya API'si UTC verir, diğer
kaynaklar yerel saat) saatler 3 saat kayabiliyordu.

- LocalDateTime: modeldeki sütun tipi. Saat dilimli bir datetime yazılırsa (ya da
  sorguda karşılaştırılırsa) önce Ankara saatine çevrilip dilim bilgisi atılır.
- now_local(): "şimdi"yi aynı biçimde (Ankara saati, dilimsiz) verir; Python
  tarafında etkinlik tarihleriyle karşılaştırırken bunu kullanın.

Türkiye 2016'dan beri yaz saati uygulamıyor, bu yüzden sabit +03:00 yeterli
(zoneinfo'ya gerek yok; Windows'ta tzdata paketi istemez).
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import DateTime
from sqlalchemy.types import TypeDecorator

TR_TZ = timezone(timedelta(hours=3))


def to_local(dt: datetime | None) -> datetime | None:
    """Saat dilimli datetime'ı Ankara saatine çevirip dilimsiz döner; dilimsizse olduğu gibi bırakır."""
    if dt is None or dt.tzinfo is None:
        return dt
    return dt.astimezone(TR_TZ).replace(tzinfo=None)


def now_local() -> datetime:
    return datetime.now(TR_TZ).replace(tzinfo=None)


class LocalDateTime(TypeDecorator):
    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return to_local(value)
