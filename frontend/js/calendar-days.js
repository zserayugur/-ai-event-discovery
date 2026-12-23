/* Takvimlerde ortak gün/saat hesapları (Seray). Grup takvimi (events/group-calendar.js) ve
 * "Benim takvimim" (search/calendar.js) kullanır. Tarayıcının saat diliminden bağımsız olarak
 * Ankara saatiyle çalışır; Türkiye yıl boyunca UTC+3.
 */
(function (root, factory) {
    if (typeof module === "object" && module.exports) module.exports = factory();
    else root.CalendarDays = factory();
})(typeof self !== "undefined" ? self : this, function () {
    "use strict";

    const OFFSET_MS = 3 * 60 * 60 * 1000;
    const DAY_MS = 24 * 60 * 60 * 1000;

    // Saat dilimi yazmayan tarihler (etkinlikler) veritabanında Ankara saatidir.
    function toMs(value) {
        const hasZone = /(Z|[+-]\d{2}:?\d{2})$/.test(value);
        return Date.parse(hasZone ? value : value + "+03:00");
    }

    function dayKey(value) {
        const ms = typeof value === "number" ? value : toMs(value);
        return new Date(ms + OFFSET_MS).toISOString().slice(0, 10);
    }

    function minuteOfDay(value) {
        return Math.floor(((toMs(value) + OFFSET_MS) % DAY_MS) / 60000);
    }

    // 1110 -> "18:30"; gün sonu "24:00" olarak yazılır
    function clock(minutes) {
        return String(Math.floor(minutes / 60)).padStart(2, "0") + ":" + String(minutes % 60).padStart(2, "0");
    }

    // Gece yarısını geçen aralığı günlere böler: [{ key, from, to }], from/to gün içi dakika
    function splitByDay(start, end) {
        const parts = [];
        const last = toMs(end) + OFFSET_MS;
        let cursor = toMs(start) + OFFSET_MS;

        while (cursor < last) {
            const midnight = Math.floor(cursor / DAY_MS) * DAY_MS;
            const stop = Math.min(last, midnight + DAY_MS);
            parts.push({
                key: new Date(midnight).toISOString().slice(0, 10),
                from: Math.floor((cursor - midnight) / 60000),
                to: Math.floor((stop - midnight) / 60000),
            });
            cursor = stop;
        }
        return parts;
    }

    return { dayKey, minuteOfDay, clock, splitByDay };
});
