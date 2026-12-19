from datetime import datetime, timedelta, timezone

from app.services.query_parser import parse_query

CATEGORIES = {"konser": 1, "tiyatro": 2, "sergi": 3}

# Sabit bir referans an: 2026-03-02 (Pazartesi)
NOW = datetime(2026, 3, 2, 10, 0, tzinfo=timezone.utc)


def test_category_is_detected():
    result = parse_query("bu hafta sonu bir tiyatro oyunu", NOW, CATEGORIES)
    assert result.category_id == 2


def test_no_category_match_leaves_it_none():
    result = parse_query("yarın ne var", NOW, CATEGORIES)
    assert result.category_id is None


def test_cheap_sets_price_max():
    result = parse_query("ucuz bir konser", NOW, CATEGORIES)
    assert result.price_max == 150
    assert result.price_min is None


def test_free_overrides_cheap_price_cap():
    result = parse_query("ücretsiz konser", NOW, CATEGORIES)
    assert result.price_max == 0


def test_expensive_sets_price_min():
    result = parse_query("pahalı bir konser", NOW, CATEGORIES)
    assert result.price_min == 500
    assert result.price_max is None


def test_tomorrow_date_range():
    result = parse_query("yarın konser", NOW, CATEGORIES)
    tomorrow = NOW + timedelta(days=1)
    assert result.date_from.date() == tomorrow.date()
    assert result.date_to.date() == tomorrow.date()


def test_weekend_date_range_covers_saturday_and_sunday():
    result = parse_query("bu hafta sonu ucuz bir konser", NOW, CATEGORIES)
    assert result.date_from.weekday() == 5  # Cumartesi
    assert result.date_to.weekday() == 6  # Pazar
    assert result.date_from.date() < result.date_to.date()


def test_this_week_date_range_ends_on_sunday():
    result = parse_query("bu hafta bir tiyatro", NOW, CATEGORIES)
    assert result.date_from.date() == NOW.date()
    assert result.date_to.weekday() == 6


def test_this_month_date_range():
    result = parse_query("bu ay sergi", NOW, CATEGORIES)
    assert result.date_from.date() == NOW.date()
    assert result.date_to.month == 3
    assert result.date_to.day == 31


def test_december_month_range_ends_on_last_day_of_year():
    december_now = datetime(2026, 12, 15, tzinfo=timezone.utc)
    result = parse_query("bu ay konser", december_now, CATEGORIES)
    assert result.date_to.year == 2026
    assert result.date_to.month == 12
    assert result.date_to.day == 31


def test_leftover_text_becomes_keywords():
    result = parse_query("caz gecesi ucuz konser", NOW, CATEGORIES)
    assert result.keywords == "caz gecesi"


def test_full_example_from_api_contract():
    result = parse_query("bu hafta sonu ucuz bir konser", NOW, CATEGORIES)
    assert result.category_id == CATEGORIES["konser"]
    assert result.price_max == 150
    assert result.date_from.weekday() == 5
    assert result.date_to.weekday() == 6
    assert result.keywords is None


def test_category_match_is_excluded_from_keywords_even_with_db_casing():
    # DB'deki gerçek kategori adları büyük harfle başlar (ör. "Bale");
    # sorgudaki küçük harfli "bale" ile eşleşip leftover'a sızmamalı,
    # yoksa kategori filtresine gereksiz bir başlık/açıklama araması eklenir
    # ve hiçbir eser adı "bale" kelimesini içermediği için sonuç hep boş çıkar.
    result = parse_query("bale", NOW, {"Bale": 6, "Konser": 1})
    assert result.category_id == 6
    assert result.keywords is None


def test_uygun_is_a_cheap_synonym():
    result = parse_query("en uygun fiyatlı etkinlikler", NOW, CATEGORIES)
    assert result.price_max == 150
    assert result.keywords is None
