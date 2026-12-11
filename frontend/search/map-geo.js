/* Harita için saf yardımcılar (DOM ve Leaflet kullanmaz).
 * Tarayıcıda window.MapGeo olarak, Node testlerinde require() ile kullanılır:
 *   node --test frontend/tests/map-geo.test.js
 *
 *  - Nokta poligon içinde mi (ilçe / mahalle eşleştirme)
 *  - OpenStreetMap ilişkisinin yol parçalarından kapalı halka kurma (mahalle sınırları)
 *  - Yoğunluk sınıfı (1-5) ve lejant aralıkları
 *  - Tarih filtresi aralıkları
 *  - Adres metninden ilçe bulma (koordinatı olmayan mekânlar için)
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.MapGeo = api;
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  // ---------- nokta poligon içinde mi ----------
  function inRing(x, y, ring) {
    let inside = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const xi = ring[i][0], yi = ring[i][1], xj = ring[j][0], yj = ring[j][1];
      if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
    }
    return inside;
  }

  // GeoJSON Polygon / MultiPolygon, koordinatlar [lng, lat]
  function inGeometry(lng, lat, g) {
    if (!g) return false;
    const polys = g.type === "Polygon" ? [g.coordinates] : g.type === "MultiPolygon" ? g.coordinates : [];
    return polys.some((p) => p.length && inRing(lng, lat, p[0]) && !p.slice(1).some((hole) => inRing(lng, lat, hole)));
  }

  // [minLng, minLat, maxLng, maxLat]
  function bboxOf(g) {
    const b = [Infinity, Infinity, -Infinity, -Infinity];
    const polys = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
    polys.forEach((p) =>
      p.forEach((ring) =>
        ring.forEach(([x, y]) => {
          if (x < b[0]) b[0] = x;
          if (y < b[1]) b[1] = y;
          if (x > b[2]) b[2] = x;
          if (y > b[3]) b[3] = y;
        })
      )
    );
    return b;
  }

  function inBbox(lng, lat, b) {
    return lng >= b[0] && lng <= b[2] && lat >= b[1] && lat <= b[3];
  }

  // Poligonun içinde kalan bir nokta: en büyük halkanın alan merkezi, dışarıda kalırsa
  // halkanın ilk noktası (içbükey şekillerde ağırlık merkezi poligon dışına düşebilir).
  function ringArea(ring) {
    let a = 0;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) a += ring[j][0] * ring[i][1] - ring[i][0] * ring[j][1];
    return a / 2;
  }
  function interiorPoint(g) {
    const polys = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
    let best = null;
    let bestArea = -1;
    polys.forEach((p) => {
      const a = Math.abs(ringArea(p[0]));
      if (a > bestArea) {
        bestArea = a;
        best = p[0];
      }
    });
    if (!best || !best.length) return null;
    let cx = 0, cy = 0, a6 = 0;
    for (let i = 0, j = best.length - 1; i < best.length; j = i++) {
      const f = best[j][0] * best[i][1] - best[i][0] * best[j][1];
      cx += (best[j][0] + best[i][0]) * f;
      cy += (best[j][1] + best[i][1]) * f;
      a6 += f * 3;
    }
    if (a6 !== 0) {
      const c = [cx / a6, cy / a6];
      if (inGeometry(c[0], c[1], g)) return c;
    }
    return best[0];
  }

  // ---------- OSM yol parçalarından kapalı halka ----------
  // ways: [[ [lng,lat], ... ], ...]  (ilişkinin "outer" üyeleri, sırası karışık olabilir)
  // Dönüş: kapalı halkalar listesi (ilk nokta = son nokta)
  const same = (a, b) => Math.abs(a[0] - b[0]) < 1e-9 && Math.abs(a[1] - b[1]) < 1e-9;
  function assembleRings(ways) {
    const pool = ways.filter((w) => w && w.length > 1).map((w) => w.slice());
    const rings = [];
    while (pool.length) {
      let cur = pool.shift();
      let reversedOnce = false;
      for (;;) {
        if (same(cur[0], cur[cur.length - 1]) && cur.length >= 4) {
          rings.push(cur);
          break;
        }
        const end = cur[cur.length - 1];
        const idx = pool.findIndex((w) => same(w[0], end) || same(w[w.length - 1], end));
        if (idx >= 0) {
          let next = pool.splice(idx, 1)[0];
          if (!same(next[0], end)) next = next.slice().reverse();
          cur = cur.concat(next.slice(1));
          continue;
        }
        if (!reversedOnce) {
          // baştaki ucu da dene: halkayı ters çevirip sondan devam et
          cur = cur.slice().reverse();
          reversedOnce = true;
          continue;
        }
        // kapanmayan parça (veri eksik): 3+ noktası varsa zorla kapat
        if (cur.length >= 3) rings.push(cur.concat([cur[0]]));
        break;
      }
    }
    return rings;
  }

  // ---------- yoğunluk ----------
  // 0: etkinlik yok, 1..5: çok az .. çok yüksek.
  // En yüksek sayı 5 veya altındaysa sınıf doğrudan sayıdır (1 etkinlik her zaman "çok az").
  function densityClass(n, max) {
    if (!n || n <= 0) return 0;
    if (max <= 5) return Math.min(5, n);
    return Math.min(5, Math.max(1, Math.ceil((5 * n) / max)));
  }

  // Lejant için her sınıfın sayı aralığı: [{cls, min, max}] (boş sınıflar dahil değil)
  function densityRanges(max) {
    const out = [];
    if (!max) return out;
    for (let n = 1; n <= max; n++) {
      const c = densityClass(n, max);
      const last = out[out.length - 1];
      if (last && last.cls === c) last.max = n;
      else out.push({ cls: c, min: n, max: n });
    }
    return out;
  }

  // ---------- tarih aralıkları ----------
  function startOfDay(d) {
    const x = new Date(d);
    x.setHours(0, 0, 0, 0);
    return x;
  }
  function addDays(d, n) {
    const x = new Date(d);
    x.setDate(x.getDate() + n);
    return x;
  }
  // [başlangıç, bitiş) ya da null (filtre yok). custom: {from:"YYYY-MM-DD", to:"YYYY-MM-DD"}
  function dateRange(id, now, custom) {
    const today = startOfDay(now || new Date());
    if (id === "today") return [today, addDays(today, 1)];
    if (id === "tomorrow") return [addDays(today, 1), addDays(today, 2)];
    if (id === "weekend") {
      const dow = today.getDay(); // 0 pazar, 6 cumartesi
      if (dow === 0) return [today, addDays(today, 1)];
      const sat = addDays(today, 6 - dow);
      return [sat, addDays(sat, 2)];
    }
    if (id === "week") {
      const dow = today.getDay();
      return [today, addDays(today, dow === 0 ? 1 : 8 - dow)]; // pazar gecesine kadar
    }
    if (id === "month") return [today, new Date(today.getFullYear(), today.getMonth() + 1, 1)];
    if (id === "custom" && custom) {
      const parse = (s) => {
        const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || "");
        return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null;
      };
      const f = parse(custom.from);
      const t = parse(custom.to);
      if (!f && !t) return null;
      return [f || new Date(0), t ? addDays(t, 1) : new Date(8640000000000000)];
    }
    return null;
  }

  // ---------- adresten ilçe ----------
  function fold(s) {
    return String(s || "")
      .toLocaleLowerCase("tr-TR")
      .replace(/ç/g, "c").replace(/ğ/g, "g").replace(/ı/g, "i").replace(/i̇/g, "i")
      .replace(/ö/g, "o").replace(/ş/g, "s").replace(/ü/g, "u").replace(/â/g, "a").replace(/î/g, "i").replace(/û/g, "u");
  }
  // districts: [{id, name}] -> adres metninde tam kelime olarak geçen ilk ilçe
  function districtFromText(text, districts) {
    const t = " " + fold(text).replace(/[^a-z0-9]+/g, " ") + " ";
    if (t.trim() === "") return null;
    // uzun adlar önce: "yenimahalle" içinde başka ilçe adı aranmasın
    const sorted = districts.slice().sort((a, b) => b.name.length - a.name.length);
    const hit = sorted.find((d) => t.includes(" " + fold(d.name).replace(/[^a-z0-9]+/g, " ") + " "));
    return hit ? hit.id : null;
  }

  return {
    inRing,
    inGeometry,
    bboxOf,
    inBbox,
    interiorPoint,
    assembleRings,
    densityClass,
    densityRanges,
    startOfDay,
    addDays,
    dateRange,
    fold,
    districtFromText,
  };
});
