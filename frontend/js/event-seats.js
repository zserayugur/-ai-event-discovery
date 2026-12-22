/* Shared event seat availability component (Elifnaz). */
(function () {
    "use strict";

    function validCount(value) {
        return Number.isSafeInteger(value) && value >= 0;
    }

    function seatInfo(event) {
        const e = event || {};

        const total =
            validCount(e.total_seats) && e.total_seats > 0
                ? e.total_seats
                : null;

        let available = validCount(e.available_seats)
            ? e.available_seats
            : null;

        if (
            total !== null &&
            available !== null &&
            available > total
        ) {
            available = null;
        }

        const soldOut =
            e.sold_out === true || available === 0;

        return {
            total,
            available: soldOut ? 0 : available,
            soldOut
        };
    }

    function node(tag, cls, text) {
        const element = document.createElement(tag);

        if (cls) element.className = cls;
        if (text !== undefined) element.textContent = text;

        return element;
    }

    function create(event) {
        const info = seatInfo(event);
        const panel = node("section", "event-seats");

        panel.setAttribute("aria-label", "Koltuk durumu");

        panel.appendChild(
            node("h4", "event-seats-title", "Koltuk durumu")
        );

        let status;

        if (info.soldOut) {
            status = node(
                "p",
                "event-seats-status is-sold-out",
                "Biletler tükendi"
            );
        } else if (info.available !== null) {
            status = node(
                "p",
                "event-seats-status",
                info.available.toLocaleString("tr-TR") +
                    " koltuk kaldı"
            );
        } else {
            status = node(
                "p",
                "event-seats-status is-unknown",
                "Kalan koltuk bilgisi mevcut değil"
            );
        }

        panel.appendChild(status);

        if (info.total !== null) {
            panel.appendChild(
                node(
                    "p",
                    "event-seats-capacity",
                    "Toplam kapasite: " +
                        info.total.toLocaleString("tr-TR")
                )
            );
        }

        if (
            info.total !== null &&
            info.available !== null
        ) {
            const meter = node("progress", "event-seats-meter");

            meter.max = info.total;
            meter.value = info.available;

            meter.setAttribute(
                "aria-label",
                "Kalan koltuk oranı"
            );

            panel.appendChild(meter);
        }

        const known =
            info.soldOut ||
            info.total !== null ||
            info.available !== null;

        panel.appendChild(
            node(
                "p",
                "event-seats-note",
                known
                    ? "Son veri çekimindeki durumdur. Güncel bilgi için kaynak sayfasını kontrol edin."
                    : "Güncel bilgi için kaynak sayfasını kontrol edin."
            )
        );

        return panel;
    }

    window.EventSeats = Object.freeze({
        seatInfo,
        create
    });
})();
