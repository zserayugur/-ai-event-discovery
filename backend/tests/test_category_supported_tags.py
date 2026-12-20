import pytest

from app.services.tag_service import (
    extract_category_supported_tags,
)


@pytest.mark.parametrize(
    "title,description,category,expected",
    [
        ("Nurettin Rençber", None, "Konser", {"Konser"}),
        ("Seksendört", None, "Konser", {"Konser"}),
        ("Ayna", None, "Konser", {"Konser"}),
        ("Madrigal", None, "Konser", {"Konser"}),
        ("Çizmeli Kedi", None, "Tiyatro", {"Tiyatro"}),
        ("Kan Kardeşler", None, "Müzikal", {"Müzikal"}),
        ("Don Giovanni", None, "Opera", {"Opera"}),
        ("Bir Kıyı Gezintisi", None, "Sergi", {"Sergi"}),
        ("Bremen Mızıkacıları", None, "Çocuk Etkinliği", {"Çocuk"}),
        ("Toksik İlişki", None, "Gösteri", {"Gösteri"}),
        ("Ankara Kültüründe Seymenlik", None, "Panel", {"Panel"}),
        (
            "Ankara Yapay Zeka ve Yazılım Konferansı",
            None,
            "Konser",
            {"Eğitim"},
        ),
        ("Bilinmeyen Etkinlik", None, "Diğer", set()),
        ("Bilinmeyen Etkinlik", None, "Di?er", set()),
        ("Bilinmeyen Etkinlik", None, "Etkinlik", set()),
        ("Bilinmeyen Etkinlik", None, "Opera ve Bale", set()),
        (
            "Bilinmeyen Etkinlik",
            None,
            "Film Gösterimi/Belgesel",
            set(),
        ),
        (
            "Parfüm Atölyesi",
            None,
            "Atölye",
            {"Parfüm", "Atölye"},
        ),
        (None, None, None, set()),
    ],
)
def test_category_supported_tags(
    title, description, category, expected
):
    actual = extract_category_supported_tags(
        title, description, category
    )

    assert set(actual) == expected
    assert len(actual) == len(set(actual))
