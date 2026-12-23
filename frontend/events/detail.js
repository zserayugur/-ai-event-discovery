/* Etkinlik detay sayfası (Elifnaz).
 * Harita sayfasında bir etkinliğe tıklanınca açılan hızlı bakış paneliyle aynı içerik:
 * kapak görseli + kategori/ücret rozetleri, mekân, başlık, Tarih/Saat/Bölge/Ücret kutuları,
 * "Neden öneriyoruz?", açıklama, Bilet ve Yol tarifi düğmeleri, benzer etkinlikler.
 * Veri: GET /api/events/{id}, GET /api/events/{id}/similar, GET /api/recommendations
 */
(function () {
    "use strict";

    const U = window.EventUI;
    const { el, icon } = U;
    const user = Api.currentUser();
    const container = document.getElementById("event-detail");

    const back = document.getElementById("back-link");
    back.append(icon("chevron-left", "small"), el("span", null, "Ana sayfaya dön"));
    const mapLink = document.getElementById("map-link");
    mapLink.append(icon("map", "small"), el("span", null, "Haritada keşfet"));

    function message(text) {
        container.textContent = "";
        const box = el("div", "empty");
        box.append(el("h3", null, "Etkinlik bulunamadı"), el("p", null, text));
        const a = el("a", "btn btn-dark", "Ana sayfaya dön");
        a.href = "../index.html";
        box.appendChild(a);
        container.appendChild(box);
    }

    function fact(k, v) {
        const f = el("div", "fact");
        f.append(el("span", null, k), el("b", null, v));
        return f;
    }

    function render(e) {
        document.title = `${e.title} | Angora`;
        container.textContent = "";
        const category = U.catName(e);
        const price = U.priceInfo(e.price, e.sold_out);

        const hero = U.thumb(e, "hero", true);
        const badges = el("div", "hero-badges");
        badges.append(el("span", "badge", U.titleCase(category)), el("span", "badge", price.text));
        if (U.isDemo(e)) badges.appendChild(el("span", "badge", "Demo verisi"));
        hero.appendChild(badges);

        // Geniş ekranda solda metin, sağda bilgi kutuları ve düğmeler; dar ekranda tek sütun
        const body = el("div", "pv-body");
        const main = el("div", "pv-main");
        const side = el("div", "pv-side");
        body.append(main, side);
        const head = el("div");
        const vl = el("div", "venue-line");
        vl.append(icon("map-pin", "small"), el("span", null, e.venue ? e.venue.name : "Mekân belirtilmemiş"));
        head.append(vl, el("h1", "pv-title", e.title));
        main.appendChild(head);
        window.EventTags.append(head, e.tags);

        const start = new Date(e.start_date);
        const end = e.end_date ? new Date(e.end_date) : null;

        const hasStart = !!e.start_date && !isNaN(start.getTime());
        const hasEnd = hasStart && end && !isNaN(end.getTime()) && end > start;
        const sameDay = hasEnd && end.toDateString() === start.toDateString();

        const dateOptions = {
            day: "numeric",
            month: "long",
            year: "numeric"
        };

        const formatDate = (date) =>
            date.toLocaleDateString("tr-TR", dateOptions);

        const facts = el("div", "facts");

        facts.append(
            fact(
                "Tarih",
                hasStart
                    ? formatDate(start) +
                      (hasEnd && !sameDay ? ` – ${formatDate(end)}` : "")
                    : "Belirtilmemiş"
            ),
            fact(
                "Saat",
                hasStart
                    ? U.timeOf(start) +
                      (hasEnd ? ` – ${U.timeOf(end)}` : "")
                    : "Belirtilmemiş"
            ),
            fact("Bölge", U.districtName(e.venue) || "Bilinmiyor"),
            fact("Ücret", price.text)
        );

        if (e.venue) {
            if (e.venue.city) {
                facts.appendChild(fact("Şehir", e.venue.city));
            }

            if (e.venue.address) {
                facts.appendChild(fact("Adres", e.venue.address));
            }
        }

        if (e.source) {
            facts.appendChild(fact("Kaynak", e.source));
        }
        if (e.rating != null) {
            facts.appendChild(fact("Puan", `${e.rating.toFixed(1)}${e.rating_count ? ` (${e.rating_count} oy)` : ""}`));
        }
        side.appendChild(facts);
        side.appendChild(window.EventSeats.create(e));

        const why = el("div", "why");
        why.hidden = true;
        main.appendChild(why);

        main.appendChild(el("p", "desc", e.description || "Bu etkinlik için açıklama yok."));

        const actions = el("div", "actions");
        const ticket = el("a", "btn btn-dark");
        ticket.append(
            icon("ticket", "small"),
            el("span", null, e.source
                ? `Bilet / Etkinlik bilgisi (${e.source})`
                : "Etkinliğin kaynak sayfasına git")
        );
        if (e.source_url && /^https?:\/\//i.test(e.source_url)) {
            ticket.href = e.source_url;
            ticket.target = "_blank";
            ticket.rel = "noopener noreferrer";
            ticket.onclick = () => track(e.id, "ticket_click");
        } else ticket.setAttribute("aria-disabled", "true");
        const dir = el("a", "btn btn-light");
        dir.append(icon("navigation", "small"), el("span", null, "Yol tarifi"));
        if (U.hasCoords(e.venue)) {
            dir.href = `https://www.google.com/maps/dir/?api=1&destination=${e.venue.latitude},${e.venue.longitude}`;
            dir.target = "_blank";
            dir.rel = "noopener noreferrer";
        } else dir.setAttribute("aria-disabled", "true");
        const onMap = el("a", "btn btn-light");
        onMap.href = "../search/map.html";
        onMap.append(icon("map", "small"), el("span", null, "Haritada keşfet"));
        actions.append(ticket, dir, onMap);
        side.appendChild(actions);

        const rel = el("div", "related");
        rel.appendChild(el("h4", null, "Benzer etkinlikler"));
        const rl = el("div", "related-list");
        rl.appendChild(el("p", "muted-small", "Yükleniyor…"));
        rel.appendChild(rl);
        body.appendChild(rel);

        container.append(hero, body);

        loadWhy(e, why);
        loadSimilar(e, rl);
        track(e.id, "view");
    }

    async function loadWhy(e, box) {
        try {
            const res = await Api.get("/recommendations?limit=50");
            const rec = (res.data || []).find((r) => r.event && r.event.id === e.id);
            if (!rec) return;
            const h = el("div", "why-head");
            h.append(icon("sparkles", "small"), el("span", null, user ? "Neden öneriyoruz?" : "Neden öne çıkıyor?"));
            box.append(h, el("p", null, rec.reason));
            if (!user) {
                const note = el("p", "why-note");
                const a = el("a", null, "Giriş yap");
                a.href = "../user/login.html?next=" + encodeURIComponent(location.pathname + location.search);
                note.append(a, " ilgi alanlarına göre kişisel öneri al.");
                box.appendChild(note);
            }
            box.hidden = false;
        } catch (err) {
            /* öneri yoksa kutu gizli kalır */
        }
    }

    async function loadSimilar(e, box) {
        let items = null;
        try {
            items = (await Api.get(`/events/${e.id}/similar?limit=4`)).data;
        } catch (err) {
            items = null;
        }
        box.textContent = "";
        if (!items || !items.length) {
            box.appendChild(el("p", "muted-small", items ? "Benzer etkinlik bulunamadı." : "Benzer etkinlikler alınamadı."));
            return;
        }
        items.forEach((it) => {
            const s = it.event;
            const a = el("a", "rel-item");
            a.href = "detail.html?id=" + encodeURIComponent(s.id);
            const th = U.thumb(s, "rel-thumb");
            const t = el("div", "rel-text");
            t.append(
                el("p", "rel-title", s.title),
                el("p", "rel-sub", `${U.dayLabel(s.start_date)}${s.venue ? " · " + s.venue.name : ""} · ${it.reason}`)
            );
            a.append(th, t, icon("arrow-right"));
            box.appendChild(a);
        });
    }

    function track(eventId, type) {
        if (!user) return;
        Api.post("/interactions", { event_id: eventId, type: type }).catch(() => {});
    }

    async function load() {
        const id = new URLSearchParams(location.search).get("id");
        if (!id || !/^[1-9]\d*$/.test(id)) {
            message("Geçerli bir etkinlik seçilmedi.");
            return;
        }
        try {
            const res = await Api.get(`/events/${id}`);
            render(res.data);
        } catch (err) {
            console.error("Etkinlik detayı alınamadı:", err);
            message(err && err.status === 404 ? "Bu etkinlik kaldırılmış olabilir." : "Etkinlik bilgileri yüklenirken hata oluştu.");
        }
    }

    load();
})();
