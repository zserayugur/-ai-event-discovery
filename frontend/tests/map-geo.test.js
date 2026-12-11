// Harita yardımcılarının testleri. Ek paket gerekmez (Node 18+):
//   node --test frontend/tests/map-geo.test.js
const test = require("node:test");
const assert = require("node:assert/strict");
const G = require("../search/map-geo.js");

const square = {
  type: "Polygon",
  coordinates: [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]], [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]],
};

test("nokta poligon içinde / delikte / dışında", () => {
  assert.equal(G.inGeometry(1, 1, square), true);
  assert.equal(G.inGeometry(5, 5, square), false, "delik içindeki nokta sayılmaz");
  assert.equal(G.inGeometry(11, 1, square), false);
  const multi = { type: "MultiPolygon", coordinates: [square.coordinates, [[[20, 20], [21, 20], [21, 21], [20, 20]]]] };
  assert.equal(G.inGeometry(20.8, 20.2, multi), true);
});

test("bbox ve iç nokta", () => {
  assert.deepEqual(G.bboxOf(square), [0, 0, 10, 10]);
  // U şeklinde poligon: ağırlık merkezi boşlukta kalır, iç nokta yine poligonun içinde olmalı
  const u = { type: "Polygon", coordinates: [[[0, 0], [10, 0], [10, 10], [8, 10], [8, 2], [2, 2], [2, 10], [0, 10], [0, 0]]] };
  const p = G.interiorPoint(u);
  assert.equal(G.inGeometry(p[0], p[1], u), true);
});

test("karışık sıralı yol parçalarından kapalı halka kurulur", () => {
  const ways = [
    [[0, 0], [5, 0]],
    [[5, 5], [0, 5], [0, 0]],
    [[10, 5], [5, 5]], // ters yönde
    [[5, 0], [10, 0], [10, 5]],
  ];
  const rings = G.assembleRings(ways);
  assert.equal(rings.length, 1);
  const r = rings[0];
  assert.deepEqual(r[0], r[r.length - 1]);
  assert.equal(r.length, 7);
  assert.equal(G.inGeometry(2, 2, { type: "Polygon", coordinates: [r] }), true);
});

test("baştan da uzayan ve eksik kapanan parçalar", () => {
  const rings = G.assembleRings([
    [[5, 0], [5, 5]],
    [[0, 0], [5, 0]], // cur'un başına bağlanır
    [[5, 5], [0, 5]],
  ]);
  assert.equal(rings.length, 1);
  assert.deepEqual(rings[0][0], rings[0][rings[0].length - 1], "zorla kapatılır");
});

test("yoğunluk sınıfları: az etkinlikte sayı = sınıf, çokta oransal", () => {
  assert.equal(G.densityClass(0, 7), 0);
  assert.equal(G.densityClass(1, 2), 1);
  assert.equal(G.densityClass(2, 2), 2);
  assert.equal(G.densityClass(1, 40), 1);
  assert.equal(G.densityClass(40, 40), 5);
  assert.equal(G.densityClass(20, 40), 3);
  assert.deepEqual(G.densityRanges(3), [
    { cls: 1, min: 1, max: 1 },
    { cls: 2, min: 2, max: 2 },
    { cls: 3, min: 3, max: 3 },
  ]);
  const r = G.densityRanges(12);
  assert.equal(r.length, 5);
  assert.equal(r[0].min, 1);
  assert.equal(r[4].max, 12);
});

test("tarih aralıkları", () => {
  const wed = new Date(2026, 11, 9, 15, 0); // 9 Ara 2026 çarşamba
  const [a, b] = G.dateRange("weekend", wed);
  assert.equal(a.getDate(), 12);
  assert.equal(b.getDate(), 14);
  const sun = new Date(2026, 11, 13, 10, 0);
  const [c, d] = G.dateRange("weekend", sun);
  assert.equal(c.getDate(), 13);
  assert.equal(d.getDate(), 14);
  assert.equal(G.dateRange("all", wed), null);
  const [e, f] = G.dateRange("custom", wed, { from: "2026-12-20", to: "2026-12-21" });
  assert.equal(e.getDate(), 20);
  assert.equal(f.getDate(), 22, "bitiş günü dahil");
  assert.equal(G.dateRange("custom", wed, { from: "", to: "" }), null);
});

test("adresten ilçe bulma", () => {
  const ds = [
    { id: "cankaya", name: "Çankaya" },
    { id: "yenimahalle", name: "Yenimahalle" },
    { id: "altindag", name: "Altındağ" },
  ];
  assert.equal(G.districtFromText("Kızılay Mah. Atatürk Blv. No:1 ÇANKAYA/ANKARA", ds), "cankaya");
  assert.equal(G.districtFromText("Ulus, Altindag, Ankara", ds), "altindag");
  assert.equal(G.districtFromText("Demetevler Yenimahalle", ds), "yenimahalle");
  assert.equal(G.districtFromText("Bir mahalle adı", ds), null);
  assert.equal(G.districtFromText(null, ds), null);
});
