
// Kartlar harita sayfasındaki etkinlik kartlarıyla aynı bilgileri gösterir (events/event-ui.js):
// görsel ya da kategori renginde kapak, kategori + ücret + puan, "Bugün • 20:00", mekân · ilçe.
const U = window.EventUI;

const PAGE_SIZE = 12;
const pagination = { page: 1, totalPages: 1, searchText: "", category: "" };

function buildEventCard(event) {
    const card = U.el("a", "event-card");
    card.href = `detail.html?id=${encodeURIComponent(event.id)}`;

    const thumb = U.thumb(event, "event-thumb");
    const date = new Date(event.start_date);

    if (event.start_date && !isNaN(date.getTime())) {
        const badge = U.el("span", "date-badge");

        badge.append(
            U.el("b", null, String(date.getDate())),
            U.el("span", null, date.toLocaleDateString("tr-TR", {
                month: "short"
            }))
        );

        thumb.appendChild(badge);
    }
    const body = U.el("div", "event-body");
    const top = U.el("div", "ev-top");
    const tag = U.el("span", "event-tag");
    const dot = U.el("span", "r-dot");
    dot.style.background = U.catColor(U.catName(event));
    tag.append(dot, U.el("span", null, U.titleCase(U.catName(event))));
    const price = U.priceInfo(event.price, event.sold_out);
    top.append(tag, U.el("span", "pill " + price.cls, price.text));
    if (event.rating != null) {
        const rating = U.el("span", "pill rating");
        rating.append(U.icon("sparkles", "small"), U.el("span", null, `${event.rating.toFixed(1)}${event.rating_count ? ` (${event.rating_count})` : ""}`));
        top.appendChild(rating);
    }
    if (U.isDemo(event)) top.appendChild(U.el("span", "pill demo", "Demo"));

    const title = U.el("h3", null, event.title);

    const when = U.el("p", "ev-meta");

    const startDate = new Date(event.start_date);
    const endDate = event.end_date ? new Date(event.end_date) : null;

    const hasStart = !!event.start_date && !isNaN(startDate.getTime());
    const hasEnd = hasStart && endDate &&
        !isNaN(endDate.getTime()) && endDate > startDate;

    let dateText = "Tarih belirtilmemiş";

    if (hasStart) {
        dateText = U.dateLabel(event.start_date);

        if (hasEnd) {
            const sameDay =
                startDate.toDateString() === endDate.toDateString();

            if (sameDay) {
                dateText += ` – ${U.timeOf(endDate)}`;
            } else {
                dateText += ` – ${U.dateLabel(event.end_date)}`;
            }
        }
    }

    when.append(
        U.icon("clock"),
        U.el("span", null, dateText)
    );
    const where = U.el("p", "ev-meta");
    const place = [event.venue ? event.venue.name : "Mekân belirtilmemiş", U.districtName(event.venue)].filter(Boolean).join(" · ");
    where.append(U.icon("map-pin"), U.el("span", null, place));

    body.append(top, title, when, where);
    window.EventTags.append(body, event.tags);

    if (event.description) {
        body.appendChild(U.el("p", "event-desc", U.oneSentence(event.description)));
    }

    const more = U.el("span", "detail-link");
    more.append(U.el("span", null, "Detayları gör"), U.icon("arrow-right", "small"));
    body.appendChild(more);

    card.append(thumb, body);
    return card;
}

function emptyBox(titleText, text) {
    const box = U.el("div", "empty");
    box.append(U.el("h3", null, titleText), U.el("p", null, text));
    return box;
}

async function loadEvents(searchText = "", category = "", { append = false } = {}) {
    const container = document.getElementById("events-container");
    const loadMoreButton = document.getElementById("load-more-button");

    if (append) {
        pagination.page += 1;
    } else {
        pagination.page = 1;
        pagination.searchText = searchText;
        pagination.category = category;
        container.textContent = "";
        container.appendChild(AnkaraLoader.create("Etkinlikler yükleniyor…"));
        loadMoreButton.hidden = true;
    }

    try {
        const params = new URLSearchParams({
            city: "Ankara",
            page: String(pagination.page),
            limit: String(PAGE_SIZE)
        });

        if (pagination.searchText.trim()) {
            params.set("search", pagination.searchText.trim());
        }

        if (pagination.category) {
            params.set("category", pagination.category);
        }

        const response = await fetch(
            `http://127.0.0.1:8000/api/events?${params.toString()}`
        );

        if (!response.ok) {
            throw new Error("API isteği başarısız: " + response.status);
        }

        const result = await response.json();
        const events = result.data;
        pagination.totalPages = result.pagination?.total_pages || 1;
        const total = result.pagination?.total;
        document.getElementById("events-count").textContent = total != null ? `${total.toLocaleString("tr-TR")} etkinlik` : "";

        if (!append) {
            container.innerHTML = "";
        }

        if (!append && events.length === 0) {
            container.appendChild(emptyBox("Etkinlik bulunamadı", "Aramayı ya da kategoriyi değiştirip tekrar dene."));
            loadMoreButton.hidden = true;
            return;
        }

        events.forEach(event => container.appendChild(buildEventCard(event)));

        loadMoreButton.hidden = pagination.page >= pagination.totalPages;

    } catch (error) {
        console.error("Etkinlikler alınamadı:", error);

        if (append) {
            pagination.page = Math.max(1, pagination.page - 1);
            loadMoreButton.hidden = false;

            alert("Daha fazla etkinlik yüklenemedi. Lütfen tekrar deneyin.");
        } else {
            loadMoreButton.hidden = true;
            container.textContent = "";

            container.appendChild(
                emptyBox(
                    "Etkinlikler yüklenemedi",
                    "Sunucuya ulaşılamadı, biraz sonra tekrar dene."
                )
            );
        }
    }
}

async function loadCategories() {
    const select = document.getElementById("category-filter");
    try {
        const response = await fetch("http://127.0.0.1:8000/api/categories");
        if (!response.ok) throw new Error("API isteği başarısız: " + response.status);
        const result = await response.json();
        const categories = [...result.data].sort((a, b) => a.name.localeCompare(b.name, "tr"));

        categories.forEach(cat => {
            const option = document.createElement("option");
            option.value = cat.name;
            option.textContent = cat.name;
            select.appendChild(option);
        });
    } catch (error) {
        console.error("Kategoriler alınamadı:", error);
    }
}

const searchInput = document.getElementById("search-input");
const searchButton = document.getElementById("search-button");
const categoryFilter = document.getElementById("category-filter");
const loadMoreButton = document.getElementById("load-more-button");

searchButton.addEventListener("click", () => {
    loadEvents(searchInput.value, categoryFilter.value);
});

searchInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
        loadEvents(searchInput.value, categoryFilter.value);
    }
});

categoryFilter.addEventListener("change", () => {
    loadEvents(searchInput.value, categoryFilter.value);
});

loadMoreButton.addEventListener("click", () => {
    loadEvents(pagination.searchText, pagination.category, { append: true });
});

loadCategories();
loadEvents();
