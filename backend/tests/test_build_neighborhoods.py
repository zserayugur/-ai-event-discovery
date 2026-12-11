"""Mahalle sınırı indirme betiğinin geometri yardımcıları (ağ isteği yapılmaz)."""
from scripts.build_neighborhoods import assemble_rings, in_geometry, interior_point, load_districts, simplify


def test_assemble_rings_joins_unordered_and_reversed_ways():
    ways = [
        [[0, 0], [5, 0]],
        [[5, 5], [0, 5], [0, 0]],
        [[10, 5], [5, 5]],
        [[5, 0], [10, 0], [10, 5]],
    ]
    rings = assemble_rings(ways)
    assert len(rings) == 1
    assert rings[0][0] == rings[0][-1]
    assert in_geometry(2, 2, {"type": "Polygon", "coordinates": [rings[0]]})


def test_simplify_keeps_closed_ring_shape():
    ring = [[0, 0], [5, 0.00001], [10, 0], [10, 10], [5, 10.00001], [0, 10], [0, 0]]
    out = simplify(ring, 0.001)
    assert out[0] == out[-1]
    assert len(out) < len(ring)
    assert in_geometry(5, 5, {"type": "Polygon", "coordinates": [out]})


def test_interior_point_is_inside_concave_shape():
    u = [[0, 0], [10, 0], [10, 10], [8, 10], [8, 2], [2, 2], [2, 10], [0, 10], [0, 0]]
    x, y = interior_point([u])
    assert in_geometry(x, y, {"type": "Polygon", "coordinates": [u]})


def test_reads_25_districts_from_frontend_file():
    ids = {f["properties"]["id"] for f in load_districts()}
    assert len(ids) == 25
    assert {"cankaya", "altindag", "yenimahalle"} <= ids
