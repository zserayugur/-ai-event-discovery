/* Grup takvimi (Seray): üyelerin girdiği müsaitlikleri ay görünümünde işaretler; bir gün
 * seçilince kimin hangi saatlerde müsait olduğunu, çakışan saatleri ve grubun seçtiği
 * etkinlikleri gösterir. Veri: GET /api/groups/{id}/calendar (sadece okur).
 *
 *   const calendar = GroupCalendar.create(kutu, { onAddDay: (gun) => ... });
 *   calendar.show(grupId);
 */
window.GroupCalendar = (function () {
    "use strict";

    const Days = window.CalendarDays;
    const WEEKDAYS = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"];
    const MAX_DOTS = 6;
    const COLOR_COUNT = 8; // group-calendar.css'teki .gcal-c0 ... .gcal-c7

    function el(tag, cls, text) {
        const node = document.createElement(tag);
        if (cls) node.className = cls;
        if (text !== undefined && text !== null) node.textContent = text;
        return node;
    }

    function button(text, cls, handler) {
        const node = el("button", cls, text);
        node.type = "button";
        node.addEventListener("click", handler);
        return node;
    }

    const formatKey = (key, options) =>
        new Intl.DateTimeFormat("tr-TR", { timeZone: "UTC", ...options }).format(new Date(key + "T00:00:00Z"));

    const range = (part) => Days.clock(part.from) + "–" + Days.clock(part.to);

    function create(container, { onAddDay }) {
        const state = { groupId: null, data: null, days: {}, month: null, selected: null };
        let version = 0;

        // API yanıtını güne göre gruplar: { "2026-12-25": { members, overlaps, events } }
        function indexByDay(data) {
            const days = {};
            const day = (key) => (days[key] = days[key] || { members: new Map(), overlaps: [], events: [] });

            data.members.forEach((member, index) => {
                member.color = "gcal-c" + (index % COLOR_COUNT);
                member.intervals.forEach((interval) => {
                    Days.splitByDay(interval.start, interval.end).forEach((part) => {
                        const members = day(part.key).members;
                        if (!members.has(member)) members.set(member, []);
                        members.get(member).push(part);
                    });
                });
            });
            data.overlaps.forEach((overlap) => {
                Days.splitByDay(overlap.start, overlap.end).forEach((part) => {
                    day(part.key).overlaps.push({ ...part, overlap });
                });
            });
            data.events.forEach((item) => {
                day(Days.dayKey(item.event.start_date)).events.push(item.event);
            });
            return days;
        }

        // Açılışta boş bir ay yerine sıradaki en anlamlı gün gösterilir
        function firstUsefulDay(today) {
            const upcoming = Object.keys(state.days).filter((key) => key >= today).sort();
            return upcoming.find((key) => state.days[key].overlaps.length) || upcoming[0] || today;
        }

        async function show(groupId) {
            const current = ++version;
            const sameGroup = state.groupId === groupId;
            state.groupId = groupId;
            if (!sameGroup) container.replaceChildren(el("p", "gp-muted", "Takvim yükleniyor..."));

            try {
                const res = await Api.get("/groups/" + groupId + "/calendar");
                if (current !== version) return;
                state.data = res.data;
                state.days = indexByDay(res.data);
                if (!sameGroup || !state.selected) {
                    select(firstUsefulDay(Days.dayKey(Date.now())));
                } else {
                    render();
                }
            } catch (error) {
                if (current !== version) return;
                state.selected = null;
                container.replaceChildren(el("p", "message error", "Grup takvimi yüklenemedi. Sayfayı yenileyip tekrar dene."));
            }
        }

        function select(key) {
            state.selected = key;
            state.month = key.slice(0, 7);
            render();
        }

        function moveMonth(step) {
            const [year, month] = state.month.split("-").map(Number);
            state.month = new Date(Date.UTC(year, month - 1 + step, 1)).toISOString().slice(0, 7);
            render();
        }

        function render() {
            container.replaceChildren(renderHead(), renderLegend(), renderGrid(), renderDay());
        }

        function renderHead() {
            const head = el("div", "gcal-head");
            const previous = button("‹", "gcal-nav", () => moveMonth(-1));
            const next = button("›", "gcal-nav", () => moveMonth(1));
            previous.setAttribute("aria-label", "Önceki ay");
            next.setAttribute("aria-label", "Sonraki ay");
            head.append(previous, el("strong", null, formatKey(state.month + "-01", { month: "long", year: "numeric" })), next);
            return head;
        }

        function renderLegend() {
            const legend = el("div", "gcal-legend");
            state.data.members.forEach((member) => {
                const item = el("span", "gcal-legend-item");
                const note = member.intervals.length ? "" : " (henüz girmedi)";
                item.append(el("span", "gcal-dot " + member.color), (member.is_me ? "Sen" : member.name) + note);
                legend.appendChild(item);
            });
            return legend;
        }

        function renderGrid() {
            const grid = el("div", "gcal-grid");
            WEEKDAYS.forEach((name) => grid.appendChild(el("span", "gcal-weekday", name)));

            const [year, month] = state.month.split("-").map(Number);
            const offset = (new Date(Date.UTC(year, month - 1, 1)).getUTCDay() + 6) % 7; // Pazartesi = 0
            const dayCount = new Date(Date.UTC(year, month, 0)).getUTCDate();
            const today = Days.dayKey(Date.now());

            for (let i = 0; i < offset; i++) grid.appendChild(el("span"));
            for (let d = 1; d <= dayCount; d++) {
                const key = state.month + "-" + String(d).padStart(2, "0");
                grid.appendChild(renderCell(key, d, key === today));
            }
            return grid;
        }

        function renderCell(key, number, isToday) {
            const day = state.days[key];
            const cell = button(null, "gcal-day", () => select(key));
            cell.dataset.day = key;
            cell.setAttribute("aria-pressed", String(key === state.selected));
            cell.appendChild(el("span", "gcal-num" + (isToday ? " is-today" : ""), number));

            const label = [formatKey(key, { day: "numeric", month: "long" })];
            if (day) {
                const dots = el("span", "gcal-dots");
                const members = [...day.members.keys()];
                members.slice(0, MAX_DOTS).forEach((member) => dots.appendChild(el("span", "gcal-dot " + member.color)));
                if (members.length > MAX_DOTS) dots.appendChild(el("span", "gcal-more", "+" + (members.length - MAX_DOTS)));
                cell.appendChild(dots);
                if (members.length) label.push(members.length + " kişi müsait");

                if (day.overlaps.length) {
                    const everyone = day.overlaps.some((part) => part.overlap.is_everyone);
                    cell.classList.add(everyone ? "has-everyone" : "has-overlap");
                    label.push(everyone ? "herkesin ortak saati var" : "ortak saat var");
                }
                if (day.events.length) {
                    cell.appendChild(el("span", "gcal-event-mark", "★"));
                    label.push(day.events.length + " grup etkinliği");
                }
            }
            cell.setAttribute("aria-label", label.join(", "));
            return cell;
        }

        function renderDay() {
            const key = state.selected;
            const day = state.days[key];
            const box = el("div", "gcal-detail");

            const head = el("div", "gcal-detail-head");
            head.append(
                el("strong", null, formatKey(key, { day: "numeric", month: "long", weekday: "long" })),
                button("+ Bu güne müsaitliğimi ekle", "gcal-add", () => onAddDay(key))
            );
            box.appendChild(head);

            if (!day) {
                box.appendChild(el("p", "gp-muted", "Bu gün için kimse müsaitlik girmedi."));
                return box;
            }
            if (day.members.size) box.appendChild(renderTimeline(day));
            if (day.overlaps.length) box.appendChild(renderOverlaps(day.overlaps));
            if (day.events.length) box.appendChild(renderEvents(day.events));
            return box;
        }

        // Kişi başına bir satır; hepsi aynı saat eksenini paylaşır
        function renderTimeline(day) {
            const parts = [...day.members.values()].flat();
            const first = Math.floor(Math.min(...parts.map((part) => part.from)) / 60);
            const last = Math.ceil(Math.max(...parts.map((part) => part.to)) / 60);
            const span = (last - first) * 60;
            const place = (node, part) => {
                node.style.left = ((part.from - first * 60) / span) * 100 + "%";
                node.style.width = ((part.to - part.from) / span) * 100 + "%";
                return node;
            };

            const timeline = el("div", "gcal-timeline");
            const axis = el("div", "gcal-axis");
            axis.append(el("span", null, Days.clock(first * 60)), el("span", null, Days.clock(last * 60)));
            timeline.append(el("span"), axis);

            day.members.forEach((memberParts, member) => {
                const track = el("div", "gcal-track");
                day.overlaps.forEach((part) => track.appendChild(place(el("span", "gcal-band"), part)));
                memberParts.forEach((part) => {
                    const bar = place(el("span", "gcal-bar " + member.color, range(part)), part);
                    bar.title = member.name + ": " + range(part);
                    track.appendChild(bar);
                });
                timeline.append(el("span", "gcal-name", member.is_me ? "Sen" : member.name), track);
            });
            return timeline;
        }

        function renderOverlaps(parts) {
            const names = new Map(state.data.members.map((member) => [member.user_id, member.is_me ? "Sen" : member.name]));
            const list = el("ul", "gcal-list");
            parts.forEach((part) => {
                const { is_everyone: everyone, user_ids: ids } = part.overlap;
                const row = el("li", "gcal-overlap" + (everyone ? " is-everyone" : ""));
                row.append(
                    el("strong", null, range(part)),
                    el("span", null, everyone ? "Herkes müsait" : ids.map((id) => names.get(id)).join(", ") + " müsait")
                );
                list.appendChild(row);
            });
            return list;
        }

        function renderEvents(events) {
            const list = el("ul", "gcal-list");
            events.forEach((event) => {
                const row = el("li", "gcal-event");
                const link = el("a", null, event.title);
                link.href = "detail.html?id=" + encodeURIComponent(event.id);
                row.append(el("strong", null, "★ " + Days.clock(Days.minuteOfDay(event.start_date))), link);
                if (event.venue_name) row.appendChild(el("span", "gp-muted", event.venue_name));
                list.appendChild(row);
            });
            return list;
        }

        function clear() {
            ++version;
            state.groupId = null;
            state.data = null;
            state.days = {};
            state.month = null;
            state.selected = null;
            container.replaceChildren();
        }

        return { show, clear };
    }

    return { create };
})();
