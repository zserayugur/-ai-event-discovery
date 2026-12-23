// Takvim gün/saat hesaplarının testleri. Ek paket gerekmez (Node 18+):
//   node --test frontend/tests/calendar-days.test.js
const test = require("node:test");
const assert = require("node:assert/strict");
const D = require("../js/calendar-days.js");

test("aynı gün içindeki aralık tek parça", () => {
    assert.deepEqual(D.splitByDay("2026-12-25T18:00:00+03:00", "2026-12-25T22:30:00+03:00"), [
        { key: "2026-12-25", from: 1080, to: 1350 },
    ]);
});

test("gece yarısını geçen aralık iki güne bölünür", () => {
    assert.deepEqual(D.splitByDay("2026-12-31T22:00:00+03:00", "2027-01-01T02:00:00+03:00"), [
        { key: "2026-12-31", from: 1320, to: 1440 },
        { key: "2027-01-01", from: 0, to: 120 },
    ]);
});

test("tam gece yarısında biten aralık ertesi güne taşmaz", () => {
    assert.deepEqual(D.splitByDay("2026-12-25T20:00:00+03:00", "2026-12-26T00:00:00+03:00"), [
        { key: "2026-12-25", from: 1200, to: 1440 },
    ]);
});

test("UTC ve saat dilimsiz tarihler Ankara gününe düşer", () => {
    assert.equal(D.dayKey("2026-12-25T21:30:00Z"), "2026-12-26");
    assert.equal(D.dayKey("2026-12-25T23:30:00"), "2026-12-25");
    assert.equal(D.minuteOfDay("2026-12-25T20:15:00"), 1215);
    assert.equal(D.clock(1215), "20:15");
    assert.equal(D.clock(1440), "24:00");
});
