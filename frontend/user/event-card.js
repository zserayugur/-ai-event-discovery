/*
 * Kullanıcı sayfalarındaki etkinlik kartı (Seray): "Senin için" ve "Profilim" aynı kartı kullanır.
 * Görünüm Elifnaz'ın liste kartıyla aynı (../events/style.css: .event-card, .event-thumb, .event-body),
 * kategori renkleri ../css/rota-theme.css'ten.
 *
 *   const card = UserCards.create(event, { reason: "Konser ilgin nedeniyle" });
 *   card.actions.append(butonlar...);   // kartın altındaki buton satırı
 *   container.appendChild(card.element);
 */
(function () {
    const DETAIL_PAGE = "../events/detail.html";

    function capitalize(text) {
        text = String(text || "");
        return text.charAt(0).toLocaleUpperCase("tr-TR") + text.slice(1);
    }

    // Kategori renkleri harita sayfasıyla aynı (--c-konser, --c-tiyatro ...)
    function categoryColor(name) {
        const style = getComputedStyle(document.documentElement);
        const key = String(name || "").toLocaleLowerCase("tr-TR");
        return style.getPropertyValue("--c-" + key).trim() || style.getPropertyValue("--c-default").trim() || "#64616E";
    }

    function formatPrice(price) {
        if (price === null || price === undefined) {
            return "Fiyat bilgisi yok";
        }
        if (Number(price) === 0) {
            return "Ücretsiz";
        }
        return Number(price).toLocaleString("tr-TR") + " ₺";
    }

    function formatDate(value) {
        return new Date(value).toLocaleString("tr-TR", {
            weekday: "short", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit",
        });
    }

    function detailUrl(event) {
        return DETAIL_PAGE + "?id=" + encodeURIComponent(event.id);
    }

    // Kart, etkinlik detay sayfası ve haritadaki kartlarla aynı bilgileri gösterir
    // (../events/event-ui.js): görsel ya da simgeli kapak, tarih rozeti, kategori + ücret,
    // "Bugün • 20:00", mekân · ilçe. event-ui.js yüklenmemişse eski basit görünüme düşer.
    function create(event, options) {
        options = options || {};
        const U = window.EventUI;
        const categoryName = event.category ? (event.category.name || event.category) : "";
        const color = categoryColor(categoryName);

        const card = document.createElement("article");
        card.className = "event-card";

        let thumb;
        if (U) {
            thumb = U.thumb(event, "event-thumb");
            const date = new Date(event.start_date);
            const badge = U.el("span", "date-badge");
            badge.append(U.el("b", null, String(date.getDate())), U.el("span", null, date.toLocaleDateString("tr-TR", { month: "short" })));
            thumb.appendChild(badge);
        } else {
            thumb = document.createElement("div");
            thumb.className = "event-thumb";
            thumb.style.background = "linear-gradient(140deg, " + color + ", " + color + "b3)";
            thumb.textContent = capitalize(categoryName).charAt(0) || "?";
        }

        const body = document.createElement("div");
        body.className = "event-body";

        if (options.reason) {
            const reason = document.createElement("p");
            reason.className = "reason";
            reason.textContent = options.reason;
            body.appendChild(reason);
        }

        const top = document.createElement("div");
        top.className = "ev-top";
        const tag = document.createElement("span");
        tag.className = "event-tag";
        const dot = document.createElement("span");
        dot.className = "r-dot";
        dot.style.background = color;
        const tagName = document.createElement("span");
        tagName.textContent = capitalize(categoryName);
        tag.append(dot, tagName);
        top.appendChild(tag);

        const title = document.createElement("h3");
        title.textContent = event.title;

        const actions = document.createElement("div");
        actions.className = "card-actions";

        if (U) {
            const price = U.priceInfo(event.price, event.sold_out);
            top.appendChild(U.el("span", "pill " + price.cls, price.text));
            const when = U.el("p", "ev-meta");
            when.append(U.icon("clock"), U.el("span", null, U.dateLabel(event.start_date)));
            const where = U.el("p", "ev-meta");
            const place = [event.venue ? event.venue.name : "Mekân belirtilmemiş", U.districtName(event.venue)].filter(Boolean).join(" · ");
            where.append(U.icon("map-pin"), U.el("span", null, place));
            body.append(top, title, when, where, actions);
        } else {
            const meta = document.createElement("p");
            const parts = [formatDate(event.start_date), formatPrice(event.price)];
            if (event.venue && event.venue.name) {
                parts.splice(1, 0, event.venue.name);
            }
            meta.textContent = parts.join(" · ");
            body.append(top, title, meta, actions);
        }
        if (window.EventTags) {
            const tags = window.EventTags.create(event.tags);
            if (tags) body.insertBefore(tags, actions);
        }

        card.append(thumb, body);

        return { element: card, body: body, actions: actions };
    }

    // Kartı yumuşakça kaldırır; liste boşalırsa emptyText yazılır.
    function remove(card, container, emptyText) {
        card.classList.add("removing");
        setTimeout(() => {
            card.remove();
            if (container.children.length === 0) {
                const p = document.createElement("p");
                p.textContent = emptyText;
                container.appendChild(p);
            }
        }, 250);
    }

    // Kartın altında küçük hata yazısı
    function showError(card, text) {
        let note = card.querySelector(".message");
        if (!note) {
            note = document.createElement("p");
            note.className = "message error";
            card.querySelector(".event-body").appendChild(note);
        }
        note.textContent = text;
    }

    window.UserCards = {
        create: create,
        remove: remove,
        showError: showError,
        detailUrl: detailUrl,
        capitalize: capitalize,
        categoryColor: categoryColor,
    };
})();
