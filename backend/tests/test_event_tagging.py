import pytest

from app.scrapers.biletix_scraper import extract_event_tags


@pytest.mark.parametrize(
    "title, description, expected",
    [
        ("Bu atölyede", "", {"Atölye"}),
        ("Sanat atölyesinde", "", {"Sanat", "Atölye"}),
        ("Çocukların dünyası", "", {"Çocuk"}),
        ("Çocuklara özel", "", {"Çocuk"}),
        ("Dansla renklenen", "", {"Dans"}),
        ("Müzikli ve danslı", "", {"Dans"}),
        ("Müzeler", "", {"Müze"}),
        ("Müzede buluşma", "", {"Müze"}),
        ("Pop Art", "", set()),
        ("POP ART ATÖLYESİ", "", {"Atölye"}),
        ("Pop-Art", "", set()),
        ("Popüler Etkinlik", "", set()),
        ("Pop Art ve pop müzik", "", {"Pop"}),
        ("Pop müzik konseri", "", {"Pop", "Konser"}),
        ("PARFÜM ATÖLYESİ", "", {"Parfüm", "Atölye"}),
        ("Seramik Atölyesi", "", {"Seramik", "Atölye"}),
        ("Mum Yapımı Atölyesi", "", {"Mum", "Atölye"}),
        ("Çocuk Tiyatrosu", "", {"Çocuk", "Tiyatro"}),
        (
            "KLASİK MÜZİK KONSERİ",
            "",
            {"Klasik Müzik", "Konser"},
        ),
        ("Fındıkkıran Balesi", "", {"Bale"}),
        ("Opera Gecesi", "", {"Opera"}),
        ("Stand-up Gösterisi", "", {"Stand-up"}),
        ("Caz Festivali", "", {"Caz", "Festival"}),
        (
            "Yılbaşı DJ Parti",
            "Pop müzik ve dans",
            {"DJ", "Yılbaşı", "Parti", "Pop", "Dans"},
        ),
        (None, None, set()),
    ],
)
def test_extract_event_tags(title, description, expected):
    actual = extract_event_tags(title, description)

    assert set(actual) == expected
    assert len(actual) == len(set(actual))
