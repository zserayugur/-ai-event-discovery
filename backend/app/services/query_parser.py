"""Doğal dil arama altyapısı (İrem).

Hafta 3: Türkçe serbest metin sorgularını (örn. "bu hafta sonu ucuz bir
konser") /search endpoint'inin zaten desteklediği filtrelere (category_id,
date_from, date_to, price_min/price_max) çeviren kural tabanlı bir
ayrıştırıcı. Hafta 4'te bu modül /search endpoint'ine bağlanacak ve sonuç
`meta.parsed_filters` olarak kullanıcıya gösterilecek (bkz. docs/api-contract.md).

Neden kural tabanlı (LLM yerine): bu aşamada harici bir API anahtarı/maliyeti
gerektirmeyen, deterministik ve test edilmesi kolay bir çözüm hedeflendi.
Arayüz (ParsedQuery) sabit kalacağı için ileride bir LLM tabanlı ayrıştırmaya
geçilmesi bu modülün dışındaki kodu etkilemez.
"""
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.database import normalize_turkish

CHEAP_PRICE_MAX = 150
EXPENSIVE_PRICE_MIN = 500

FREE_KEYWORDS = {"ücretsiz", "bedava"}
CHEAP_KEYWORDS = {"ucuz", "uygun", "ekonomik"}
EXPENSIVE_KEYWORDS = {"pahalı"}

# Ayrıştırılan anahtar kelimeler çıkarıldıktan sonra kalan metindeki gürültü.
# "fiyat/fiyatlı" ucuz/pahalı/uygun gibi asıl sinyal kelimesi zaten
# yakalandıktan sonra kalan anlamsız ek — başlıkta arandığında hep boş sonuç
# verir ("en uygun fiyatlı etkinlikler" gibi sorgularda).
_STOPWORDS = {"bir", "bu", "ve", "en", "etkinlik", "etkinlikler", "fiyat", "fiyatlı", "fiyatli"}


@dataclass
class ParsedQuery:
    keywords: str | None = None
    category_id: int | None = None
    # Aynı kelimeye uyan bütün kategoriler (ör. "sergi" -> "sergi" ve "Müze / Sergi").
    category_ids: list[int] = field(default_factory=list)
    date_from: datetime | None = None
    date_to: datetime | None = None
    price_min: float | None = None
    price_max: float | None = None
    matched_terms: list[str] = field(default_factory=list)


def _day_bounds(day: datetime) -> tuple[datetime, datetime]:
    start = day.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1) - timedelta(microseconds=1)
    return start, end


def _extract_date_range(words: set[str], now: datetime) -> tuple[datetime | None, datetime | None, list[str]]:
    if "yarın" in words:
        start, end = _day_bounds(now + timedelta(days=1))
        return start, end, ["yarın"]

    if "bugün" in words:
        start, end = _day_bounds(now)
        return start, end, ["bugün"]

    if {"hafta", "sonu"} <= words or "haftasonu" in words:
        terms = ["haftasonu"] if "haftasonu" in words else ["hafta", "sonu"]
        if now.weekday() == 6:  # pazar: hafta sonunun kalanı yalnızca bugün
            start, end = _day_bounds(now)
            return start, end, terms
        days_until_saturday = (5 - now.weekday()) % 7
        saturday = now + timedelta(days=days_until_saturday)
        start, _ = _day_bounds(saturday)
        _, end = _day_bounds(saturday + timedelta(days=1))
        return start, end, terms

    if "hafta" in words:
        days_until_sunday = (6 - now.weekday()) % 7
        start, _ = _day_bounds(now)
        _, end = _day_bounds(now + timedelta(days=days_until_sunday))
        return start, end, ["hafta"]

    if "ay" in words:
        start, _ = _day_bounds(now)
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        if now.month == 12:
            next_month_start = midnight.replace(year=now.year + 1, month=1, day=1)
        else:
            next_month_start = midnight.replace(month=now.month + 1, day=1)
        end = next_month_start - timedelta(microseconds=1)
        return start, end, ["ay"]

    return None, None, []


# Kelimeyi ayırırken noktalama atılır: "sonu," -> "sonu", "konser!" -> "konser".
_WORD_RE = re.compile(r"\w+")

# Kategori adından sonra gelebilecek Türkçe ekler: konserler, konsere, konserde,
# tiyatroya, tiyatrolar, sergileri, operadaki... ("operasyon" gibi kelimeler eşleşmez.)
_SUFFIX_RE = re.compile(r"(l[ae]r)?(y?[aeıiuü]|n?[ıiuü]n|[dt][ae]n?|[dt][ae]ki|s[ıiuü])?")


def _tokens(text: str) -> list[str]:
    return _WORD_RE.findall(normalize_turkish(text))


def _category_words(name: str) -> list[str]:
    """Kategori adının aranabilir kelimeleri: "Müze / Sergi" -> ["müze", "sergi"]."""
    return [w for w in _tokens(name) if w != "ve"]


def _matches_category_word(word: str, category_word: str) -> bool:
    if word == category_word:
        return True
    if len(category_word) < 4 or not word.startswith(category_word):
        return False
    return _SUFFIX_RE.fullmatch(word[len(category_word):]) is not None


def parse_query(text: str, now: datetime, category_ids_by_name: dict[str, int]) -> ParsedQuery:
    """`text` serbest metnini filtrelere çevirir.

    `category_ids_by_name`, DB'deki kategori adlarının id'lere eşlemesidir —
    parser'ı DB'den bağımsız test edebilmek için dışarıdan verilir. Büyük/küçük
    harf ve Türkçe ekler önemli değildir ("Konserler" -> "konser" kategorisi).
    """
    result = ParsedQuery()
    tokens = _tokens(text)
    words = set(tokens)

    # İlk eşleşen kelime kategori kelimesidir; o kelimeye uyan bütün kategoriler
    # alınır (ör. veritabanında hem "konser" hem "Konser" varsa ikisi de).
    for word in tokens:
        hits = [
            cid
            for name, cid in category_ids_by_name.items()
            if any(_matches_category_word(word, cw) for cw in _category_words(name))
        ]
        if hits:
            result.category_ids = sorted(set(hits))
            result.category_id = result.category_ids[0]
            # Eşleşen kelime serbest metin aramasına sızmasın (bkz. testler).
            result.matched_terms.append(word)
            break

    if words & FREE_KEYWORDS:
        result.price_max = 0
        result.matched_terms.extend(words & FREE_KEYWORDS)
    elif words & CHEAP_KEYWORDS:
        result.price_max = CHEAP_PRICE_MAX
        result.matched_terms.extend(words & CHEAP_KEYWORDS)
    elif words & EXPENSIVE_KEYWORDS:
        result.price_min = EXPENSIVE_PRICE_MIN
        result.matched_terms.extend(words & EXPENSIVE_KEYWORDS)

    date_from, date_to, date_terms = _extract_date_range(words, now)
    result.date_from, result.date_to = date_from, date_to
    result.matched_terms.extend(date_terms)

    consumed = set(result.matched_terms) | _STOPWORDS
    leftover = [w for w in tokens if w not in consumed]
    result.keywords = " ".join(leftover) or None

    return result
