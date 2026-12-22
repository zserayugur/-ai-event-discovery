(function () {
    "use strict";

    if (!Api.requireLogin("../user/login.html")) {
        return;
    }

    const MAX_PARTICIPANTS = 50;
    const MAX_INTERVALS = 30;

    const form = document.getElementById("gp-form");
    const container = document.getElementById("gp-participants");
    const addButton = document.getElementById("gp-add-participant");
    const submitButton = document.getElementById("gp-submit");
    const errorBox = document.getElementById("gp-error");

    let nextParticipantId = 1;
    let nextFieldId = 1;

    function element(tag, className, text) {
        const node = document.createElement(tag);

        if (className) {
            node.className = className;
        }

        if (text !== undefined) {
            node.textContent = text;
        }

        return node;
    }

    function button(text, className, handler) {
        const node = element("button", className, text);
        node.type = "button";
        node.addEventListener("click", handler);
        return node;
    }

    function showError(message) {
        errorBox.textContent = message;
        errorBox.hidden = false;
    }

    function clearError() {
        errorBox.textContent = "";
        errorBox.hidden = true;
    }

    function field(text, type, className, value) {
        const label = element("label", "gp-field");
        const caption = element("span", "", text);
        const input = element("input", className);

        const fieldId = `${className}-${nextFieldId++}`;
        input.id = fieldId;
        input.name = fieldId;
        label.htmlFor = fieldId;

        input.type = type;
        input.value = value || "";
        input.required = true;

        if (type === "text") {
            input.maxLength = 100;
        }

        label.append(caption, input);

        return label;
    }

    function tomorrowInTurkey() {
        const parts = new Intl.DateTimeFormat("en-CA", {
            timeZone: "Europe/Istanbul",
            year: "numeric",
            month: "2-digit",
            day: "2-digit"
        }).formatToParts(new Date());

        const values = Object.fromEntries(
            parts.map(part => [part.type, part.value])
        );

        const date = new Date(Date.UTC(
            Number(values.year),
            Number(values.month) - 1,
            Number(values.day) + 1
        ));

        return date.toISOString().slice(0, 10);
    }

    function updateControls() {
        const participants = container.querySelectorAll(
            ".gp-participant"
        );

        addButton.disabled =
            participants.length >= MAX_PARTICIPANTS;

        submitButton.disabled = participants.length < 2;

        participants.forEach(card => {
            const remove = card.querySelector(
                ".gp-remove-participant"
            );

            if (remove) {
                remove.disabled = participants.length <= 2;
            }

            const intervals = card.querySelectorAll(
                ".gp-interval"
            );

            const addInterval = card.querySelector(
                ".gp-add-interval"
            );

            addInterval.disabled =
                intervals.length >= MAX_INTERVALS;

            intervals.forEach(interval => {
                const removeInterval = interval.querySelector(
                    ".gp-remove-interval"
                );

                removeInterval.disabled =
                    intervals.length <= 1;
            });
        });
    }

    function addInterval(card) {
        const list = card.querySelector(".gp-intervals");

        if (list.children.length >= MAX_INTERVALS) {
            return;
        }

        const interval = element("div", "gp-interval");

        const head = element("div", "gp-interval-head");

        head.append(
            element("strong", "", "M\u00fcsaitlik aral\u0131\u011f\u0131")
        );

        const remove = button(
            "Aral\u0131\u011f\u0131 kald\u0131r",
            "gp-remove gp-remove-interval",
            () => {
                if (list.children.length > 1) {
                    interval.remove();
                    updateControls();
                    clearError();
                }
            }
        );

        head.append(remove);

        const grid = element("div", "gp-time-grid");

        const date = tomorrowInTurkey();

        grid.append(
            field(
                "Ba\u015flang\u0131\u00e7",
                "datetime-local",
                "gp-start",
                date + "T18:00"
            ),
            field(
                "Biti\u015f",
                "datetime-local",
                "gp-end",
                date + "T22:00"
            )
        );

        interval.append(head, grid);
        list.append(interval);

        updateControls();
    }

    function addParticipant(name, isSelf) {
        if (container.children.length >= MAX_PARTICIPANTS) {
            return;
        }

        const id = nextParticipantId++;

        const card = element("section", "gp-participant");
        card.dataset.participantId = String(id);

        const head = element("div", "gp-participant-head");

        head.append(
            element(
                "h3",
                "",
                isSelf ? "Sen" : "Arkada\u015f " + (id - 1)
            )
        );

        if (!isSelf) {
            head.append(
                button(
                    "Kald\u0131r",
                    "gp-remove gp-remove-participant",
                    () => {
                        if (container.children.length > 2) {
                            card.remove();
                            updateControls();
                            clearError();
                        }
                    }
                )
            );
        }

        const nameField = field(
            "Kat\u0131l\u0131mc\u0131 ad\u0131",
            "text",
            "gp-name",
            name
        );

        const intervals = element("div", "gp-intervals");

        const add = button(
            "+ M\u00fcsaitlik aral\u0131\u011f\u0131 ekle",
            "btn secondary gp-add-interval",
            () => {
                addInterval(card);
                clearError();
            }
        );

        card.append(head, nameField, intervals, add);
        container.append(card);

        addInterval(card);
        updateControls();
    }

    function collectPayload() {
        const cards = Array.from(
            container.querySelectorAll(".gp-participant")
        );

        if (
            cards.length < 2 ||
            cards.length > MAX_PARTICIPANTS
        ) {
            throw new Error(
                "Kat\u0131l\u0131mc\u0131 say\u0131s\u0131 2 ile 50 aras\u0131nda olmal\u0131."
            );
        }

        const participants = cards.map((card, index) => {
            const name = card.querySelector(
                ".gp-name"
            ).value.trim();

            if (!name || name.length > 100) {
                throw new Error(
                    (index + 1) + ". kat\u0131l\u0131mc\u0131n\u0131n ad\u0131 ge\u00e7ersiz."
                );
            }

            const rows = Array.from(
                card.querySelectorAll(".gp-interval")
            );

            if (
                rows.length < 1 ||
                rows.length > MAX_INTERVALS
            ) {
                throw new Error(
                    name + ": Ge\u00e7ersiz aral\u0131k say\u0131s\u0131."
                );
            }

            const intervals = rows.map(row => {
                const start = row.querySelector(
                    ".gp-start"
                ).value;

                const end = row.querySelector(
                    ".gp-end"
                ).value;

                const pattern =
                    /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/;

                if (
                    !pattern.test(start) ||
                    !pattern.test(end)
                ) {
                    throw new Error(
                        name + ": Tarih ve saatleri doldur."
                    );
                }

                const startIso = start + ":00+03:00";
                const endIso = end + ":00+03:00";

                const startMs = Date.parse(startIso);
                const endMs = Date.parse(endIso);

                if (
                    !Number.isFinite(startMs) ||
                    !Number.isFinite(endMs) ||
                    endMs <= startMs
                ) {
                    throw new Error(
                        name + ": Biti\u015f ba\u015flang\u0131\u00e7tan sonra olmal\u0131."
                    );
                }

                return {
                    start: startIso,
                    end: endIso
                };
            });

            return { name, intervals };
        });

        return { participants };
    }


    const loading = document.getElementById("gp-loading");
    const placeholder = document.getElementById("gp-placeholder");
    const resultContent = document.getElementById("gp-result-content");
    const summary = document.getElementById("gp-summary");
    const commonList = document.getElementById("gp-common-intervals");
    const eventList = document.getElementById("gp-events");
    const eventCount = document.getElementById("gp-event-count");
    const loadMore = document.getElementById("gp-load-more");
    const knownSeats = document.getElementById("gp-known-seats");

    let requestVersion = 0;
    let currentPayload = null;
    let currentKnownSeats = false;
    let currentPage = 0;
    let totalPages = 0;
    let busy = false;

    const renderedIds = new Set();

    const dateFormatter = new Intl.DateTimeFormat("tr-TR", {
        timeZone: "Europe/Istanbul",
        dateStyle: "medium",
        timeStyle: "short"
    });

    function formatDate(value) {
        if (!value) return "Tarih bilinmiyor";

        let text = String(value);

        if (!/(Z|[+-]\d{2}:\d{2})$/i.test(text)) {
            text += "+03:00";
        }

        const date = new Date(text);

        return Number.isFinite(date.getTime())
            ? dateFormatter.format(date)
            : "Tarih bilinmiyor";
    }

    function formatDuration(minutes) {
        const total = Math.round(Number(minutes) || 0);
        const hours = Math.floor(total / 60);
        const rest = total % 60;

        return [
            hours ? hours + " saat" : "",
            rest || !hours ? rest + " dakika" : ""
        ].filter(Boolean).join(" ");
    }

    // Kaynak siteler çoğu etkinlikte bitiş saati vermiyor: boş ya da başlangıçla aynı
    function hasKnownEnd(event) {
        return Boolean(event.end_date) &&
            Date.parse(event.end_date) > Date.parse(event.start_date);
    }

    function resetResults() {
        requestVersion++;
        currentPayload = null;
        currentPage = 0;
        totalPages = 0;
        busy = false;

        renderedIds.clear();

        summary.replaceChildren();
        commonList.replaceChildren();
        eventList.replaceChildren();

        eventCount.textContent = "";
        resultContent.hidden = true;
        placeholder.hidden = false;
        loading.hidden = true;
        loadMore.hidden = true;
        loadMore.disabled = false;

        clearError();
        updateControls();
    }

    // Liste ve profil sayfalarıyla aynı kart (../user/event-card.js)
    function createEventCard(event) {
        const card = UserCards.create(event);

        card.body.insertBefore(
            element(
                "p",
                "gp-card-note",
                hasKnownEnd(event)
                    ? "Bitiş: " + formatDate(event.end_date)
                    : "Bitiş saati bilinmiyor"
            ),
            card.actions
        );

        const enoughSeats = event.group_seat_status === "sufficient";

        card.body.insertBefore(
            element(
                "p",
                enoughSeats ? "gp-card-note gp-seat-sufficient" : "gp-card-note",
                enoughSeats
                    ? event.required_seats + " kişi için yeterli koltuk var"
                    : "Koltuk bilgisi yok"
            ),
            card.actions
        );

        const link = element("a", "detail-link", "Detay →");
        link.href = UserCards.detailUrl(event);
        card.actions.append(link);

        return card.element;
    }

    function renderSummary(data) {
        summary.replaceChildren();
        commonList.replaceChildren();

        summary.className = "gp-summary";

        summary.append(
            element(
                "strong",
                "",
                data.participant_count + " kat\u0131l\u0131mc\u0131"
            ),
            element(
                "p",
                "",
                "Toplam ortak m\u00fcsaitlik: "
                + formatDuration(data.total_common_minutes)
            )
        );

        if (!data.has_common_availability) {
            commonList.append(
                element(
                    "p",
                    "gp-muted",
                    "T\u00fcm kat\u0131l\u0131mc\u0131lar i\u00e7in ortak m\u00fcsaitlik bulunamad\u0131."
                )
            );

            return;
        }

        data.common_intervals.forEach(interval => {
            const slot = element("div", "gp-common-slot");

            slot.append(
                element(
                    "strong",
                    "",
                    formatDate(interval.start)
                ),
                element(
                    "p",
                    "",
                    "Biti\u015f: " + formatDate(interval.end)
                ),
                element(
                    "span",
                    "gp-muted",
                    formatDuration(interval.duration_minutes)
                )
            );

            commonList.append(slot);
        });
    }

    async function searchEvents(page, append) {
        if (busy || !currentPayload) return;

        const version = ++requestVersion;

        busy = true;
        clearError();

        loading.hidden = false;
        submitButton.disabled = true;
        loadMore.disabled = true;

        if (!append) {
            placeholder.hidden = true;
            resultContent.hidden = true;
        }

        try {
            const params = new URLSearchParams({
                page: String(page),
                limit: "10",
                require_known_seats: String(currentKnownSeats)
            });

            const response = await Api.post(
                "/group-availability/events?" + params.toString(),
                currentPayload
            );

            if (version !== requestVersion) return;

            const data = response.data;
            const pagination = response.pagination;

            if (!append) {
                renderedIds.clear();
                eventList.replaceChildren();
                renderSummary(data);
            }

            data.events.forEach(event => {
                if (!renderedIds.has(event.id)) {
                    eventList.append(createEventCard(event));
                    renderedIds.add(event.id);
                }
            });

            if (!append && data.events.length === 0) {
                eventList.append(
                    element(
                        "p",
                        "empty gp-no-events",
                        data.has_common_availability
                            ? "Ortak saatlerinize uygun etkinlik bulunamad\u0131."
                            : "Etkinlik bulmak i\u00e7in m\u00fcsaitlik saatlerini yeniden d\u00fczenleyin."
                    )
                );
            }

            currentPage = pagination.page;
            totalPages = pagination.total_pages;

            eventCount.textContent =
                renderedIds.size + " / "
                + pagination.total + " etkinlik";

            loadMore.hidden = currentPage >= totalPages;

            resultContent.hidden = false;
            placeholder.hidden = true;

        } catch (error) {
            if (version !== requestVersion) return;

            showError(
                error.message ||
                "Etkinlikler al\u0131namad\u0131. Tekrar deneyin."
            );

            if (!append) {
                placeholder.hidden = false;
            }
        } finally {
            if (version === requestVersion) {
                busy = false;
                loading.hidden = true;
                loadMore.disabled = false;
                updateControls();
            }
        }
    }

    addButton.addEventListener("click", () => {
        addParticipant(
            "Arkada\u015f " + (nextParticipantId - 1),
            false
        );

        resetResults();
    });

    form.addEventListener("input", resetResults);

    container.addEventListener("click", event => {
        if (
            event.target.closest(
                ".gp-remove-participant, "
                + ".gp-add-interval, "
                + ".gp-remove-interval"
            )
        ) {
            resetResults();
        }
    });

    form.addEventListener("submit", event => {
        event.preventDefault();

        if (busy) return;

        resetResults();

        try {
            currentPayload = collectPayload();
            currentKnownSeats = knownSeats.checked;

            searchEvents(1, false);

        } catch (error) {
            showError(error.message);
        }
    });

    loadMore.addEventListener("click", () => {
        if (!busy && currentPage < totalPages) {
            searchEvents(currentPage + 1, true);
        }
    });

    const user = Api.currentUser();

    addParticipant(
        user && user.name ? user.name : "Sen",
        true
    );

    addParticipant("Arkada\u015f 1", false);

    updateControls();
})();
