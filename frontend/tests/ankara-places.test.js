// Gezilecek yerler verisinin kontrolü. Ek paket gerekmez (Node 18+):
//   node --test frontend/tests/ankara-places.test.js
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const G = require("../search/map-geo.js");
const PLACES = require("../js/ankara-places.js");

const ctx = { window: {} };
vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../js/ankara-districts.js"), "utf8"), ctx);
const DISTRICTS = ctx.window.ANKARA_DISTRICTS.features;

// Sınır verisi sadeleştirilmiş: Altındağ-Çankaya sınırına yakın yerler (ör. Etnografya) komşu ilçeye
// düşebiliyor. Bu yüzden tam ilçe eşleşmesi değil, iki merkez ilçeden birinde olması aranır.
test("her yerin koordinatı merkez ilçelerin içinde", () => {
    PLACES.forEach((p) => {
        const f = DISTRICTS.find((d) => G.inGeometry(p.lng, p.lat, d.geometry));
        assert.ok(f && ["Altındağ", "Çankaya"].includes(f.properties.name), p.name);
    });
});

test("kimlikler tekil, metin ve https bağlantısı dolu", () => {
    assert.equal(new Set(PLACES.map((p) => p.id)).size, PLACES.length);
    PLACES.forEach((p) => {
        assert.ok(p.name && p.kind && p.text, p.id);
        assert.match(p.url, /^https:\/\//, p.id);
    });
});
