"""Ankara mahalle sınırlarını bir kez indirip yerel GeoJSON dosyalarına yazar (Seray).

Harita sayfası (frontend/search/map.js) mahalle sınırlarını önce bu dosyalardan okur:
    frontend/data/mahalleler/<ilce-id>.json   (ör. cankaya.json)
    frontend/data/mahalleler/index.json       (dosyası olan ilçelerin listesi)
Dosya yoksa o ilçe için OpenStreetMap Overpass API'ye tarayıcıdan bir kez istek atar.
Bu betik çalıştırılıp çıkan dosyalar commit'lenince harita Overpass'a hiç bağlanmaz.

Çalıştırma (repo kökünden veya backend/ içinden, internet gerekir, birkaç dakika sürer):
    python -m scripts.build_neighborhoods            # 25 ilçenin hepsi
    python -m scripts.build_neighborhoods cankaya    # sadece verilen ilçeler

Ek paket gerekmez (yalnızca Python standart kütüphanesi).
Veri: © OpenStreetMap katkıcıları, ODbL lisansı.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DISTRICTS_JS = ROOT / "frontend" / "js" / "ankara-districts.js"
OUT_DIR = ROOT / "frontend" / "data" / "mahalleler"

OVERPASS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
SIMPLIFY_DEG = 0.00008  # ~8 m; çizgi görünümü bozulmadan dosya boyutu küçülür


# ---------- geometri (frontend/search/map-geo.js ile aynı mantık) ----------
def in_ring(x: float, y: float, ring: list) -> bool:
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def in_geometry(x: float, y: float, geom: dict) -> bool:
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    return any(p and in_ring(x, y, p[0]) and not any(in_ring(x, y, h) for h in p[1:]) for p in polys)


def bbox_of(geom: dict) -> tuple[float, float, float, float]:
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    xs = [pt[0] for p in polys for r in p for pt in r]
    ys = [pt[1] for p in polys for r in p for pt in r]
    return min(xs), min(ys), max(xs), max(ys)


def ring_area(ring: list) -> float:
    a = 0.0
    j = len(ring) - 1
    for i in range(len(ring)):
        a += ring[j][0] * ring[i][1] - ring[i][0] * ring[j][1]
        j = i
    return a / 2


def interior_point(rings: list) -> list:
    best = max(rings, key=lambda r: abs(ring_area(r)))
    cx = cy = a6 = 0.0
    j = len(best) - 1
    for i in range(len(best)):
        f = best[j][0] * best[i][1] - best[i][0] * best[j][1]
        cx += (best[j][0] + best[i][0]) * f
        cy += (best[j][1] + best[i][1]) * f
        a6 += f * 3
        j = i
    if a6:
        c = [cx / a6, cy / a6]
        if in_ring(c[0], c[1], best):
            return c
    return best[0]


def _same(a, b) -> bool:
    return abs(a[0] - b[0]) < 1e-9 and abs(a[1] - b[1]) < 1e-9


def assemble_rings(ways: list[list]) -> list[list]:
    pool = [list(w) for w in ways if len(w) > 1]
    rings = []
    while pool:
        cur = pool.pop(0)
        reversed_once = False
        while True:
            if len(cur) >= 4 and _same(cur[0], cur[-1]):
                rings.append(cur)
                break
            end = cur[-1]
            idx = next((k for k, w in enumerate(pool) if _same(w[0], end) or _same(w[-1], end)), None)
            if idx is not None:
                nxt = pool.pop(idx)
                if not _same(nxt[0], end):
                    nxt = nxt[::-1]
                cur = cur + nxt[1:]
                continue
            if not reversed_once:
                cur = cur[::-1]
                reversed_once = True
                continue
            if len(cur) >= 3:
                rings.append(cur + [cur[0]])
            break
    return rings


def simplify(points: list, tol: float) -> list:
    """Douglas-Peucker (yinelemeli). İlk ve son nokta korunur."""
    if len(points) < 5:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        s, e = stack.pop()
        (x1, y1), (x2, y2) = points[s], points[e]
        dx, dy = x2 - x1, y2 - y1
        norm = (dx * dx + dy * dy) ** 0.5
        best_d, best_i = 0.0, -1
        for i in range(s + 1, e):
            px, py = points[i]
            d = abs(dy * px - dx * py + x2 * y1 - y2 * x1) / norm if norm else ((px - x1) ** 2 + (py - y1) ** 2) ** 0.5
            if d > best_d:
                best_d, best_i = d, i
        if best_d > tol and best_i > 0:
            keep[best_i] = True
            stack.append((s, best_i))
            stack.append((best_i, e))
    out = [p for p, k in zip(points, keep) if k]
    return out if len(out) >= 4 else points


# ---------- veri ----------
def load_districts() -> list[dict]:
    text = DISTRICTS_JS.read_text(encoding="utf-8")
    start = text.index("{")
    end = text.rindex("}") + 1
    return json.loads(text[start:end])["features"]


def overpass(query: str) -> dict:
    body = urllib.parse.urlencode({"data": query}).encode()
    last_err: Exception | None = None
    for url in OVERPASS:
        try:
            req = urllib.request.Request(url, data=body, headers={"User-Agent": "rota-ankara-student-project/1.0"})
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as err:
            last_err = err
            print(f"  {url} olmadı ({err}), sıradakini deniyorum…")
            time.sleep(3)
    raise RuntimeError(f"Overpass'a ulaşılamadı: {last_err}")


def build_district(feature: dict) -> dict:
    geom = feature["geometry"]
    w, s, e, n = bbox_of(geom)
    q = (
        "[out:json][timeout:170];"
        f'rel["boundary"="administrative"]["admin_level"="8"]["name"]({s},{w},{n},{e});'
        "out geom;"
    )
    data = overpass(q)
    features = []
    for rel in data.get("elements", []):
        ways = [
            [[round(p["lon"], 6), round(p["lat"], 6)] for p in m["geometry"]]
            for m in rel.get("members", [])
            if m.get("type") == "way" and m.get("geometry") and m.get("role") != "inner"
        ]
        rings = assemble_rings(ways)
        if not rings:
            continue
        # komşu ilçenin mahallesi bbox'a girmiş olabilir: iç noktası bu ilçede olanlar kalır
        px, py = interior_point(rings)
        if not in_geometry(px, py, geom):
            continue
        rings = [[[round(x, 5), round(y, 5)] for x, y in simplify(r, SIMPLIFY_DEG)] for r in rings]
        features.append(
            {
                "type": "Feature",
                "properties": {"osm_id": rel["id"], "name": rel.get("tags", {}).get("name", "")},
                "geometry": {"type": "MultiPolygon", "coordinates": [[r] for r in rings]},
            }
        )
    features.sort(key=lambda f: f["properties"]["name"])
    return {
        "type": "FeatureCollection",
        "district": feature["properties"]["id"],
        "attribution": "© OpenStreetMap katkıcıları (ODbL)",
        "features": features,
    }


def main(argv: list[str]) -> int:
    districts = load_districts()
    wanted = set(argv)
    unknown = wanted - {d["properties"]["id"] for d in districts}
    if unknown:
        print("Bilinmeyen ilçe kimliği:", ", ".join(sorted(unknown)))
        print("Geçerli kimlikler:", ", ".join(d["properties"]["id"] for d in districts))
        return 1
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for d in districts:
        did = d["properties"]["id"]
        if wanted and did not in wanted:
            continue
        print(f"{d['properties']['name']} indiriliyor…")
        fc = build_district(d)
        path = OUT_DIR / f"{did}.json"
        path.write_text(json.dumps(fc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"  {len(fc['features'])} mahalle, {path.stat().st_size // 1024} KB -> {path.relative_to(ROOT)}")
        time.sleep(2)  # Overpass sunucularını yormamak için
    write_index()
    return 0


def write_index() -> None:
    """Harita hangi ilçelerin yerel dosyası olduğunu index.json'dan okur."""
    ids = sorted(p.stem for p in OUT_DIR.glob("*.json") if p.stem != "index")
    (OUT_DIR / "index.json").write_text(
        json.dumps({"districts": ids}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(f"index.json: {len(ids)} ilçe")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
