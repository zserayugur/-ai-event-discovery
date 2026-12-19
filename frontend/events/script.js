
// Kategori renkleri harita sayfasıyla aynı (css/rota-theme.css)
function categoryColor(name) {
    const key = String(name || "").toLocaleLowerCase("tr-TR");
    const value = getComputedStyle(document.documentElement).getPropertyValue("--c-" + key).trim();
    return value || getComputedStyle(document.documentElement).getPropertyValue("--c-default").trim() || "#64616E";
}

const PAGE_SIZE = 10;
const pagination = { page: 1, totalPages: 1, searchText: "", category: "" };

function buildEventCard(event) {
    const card = document.createElement("div");
    card.className = "event-card";

    // Görselsiz kart üst kısmı: kategori renginde, baş harfli (harita sayfasıyla aynı)

    const color = categoryColor(event.category);
    const thumb = document.createElement("div");
    thumb.className = "event-thumb";
    thumb.style.background = `linear-gradient(140deg, ${color}, ${color}b3)`;

    const showFallback = () => {
        thumb.replaceChildren();
        thumb.textContent = (event.category || "?")
            .charAt(0)
            .toLocaleUpperCase("tr-TR");
    };

    if (event.image_url) {
        const img = document.createElement("img");
        img.src = event.image_url;
        img.alt = event.title || "Etkinlik afisi";
        img.loading = "lazy";
        img.style.width = "100%";
        img.style.height = "100%";
        img.style.objectFit = "cover";

        img.onerror = showFallback;
        thumb.appendChild(img);
    } else {
        showFallback();
    }


    const body = document.createElement("div");
    body.className = "event-body";

    const category = document.createElement("span");
    category.className = "event-tag";
    const dot = document.createElement("span");
    dot.className = "r-dot";
    dot.style.background = color;
    const categoryName = document.createElement("span");
    categoryName.textContent = event.category
        ? event.category.charAt(0).toLocaleUpperCase("tr-TR") + event.category.slice(1)
        : "";
    category.append(dot, categoryName);


    const title = document.createElement("h3");
    title.textContent = event.title;

    const date = document.createElement("p");

    const startDate = new Date(event.start_date);

    const endDate = event.end_date ? new Date(event.end_date) : null;

    const dateOptions = {
        day: "numeric",
        month: "long",
        year: "numeric"
    };

    if (endDate && endDate > startDate) {
        date.textContent =
            startDate.toLocaleDateString("tr-TR", dateOptions) +
            " – " +
            endDate.toLocaleDateString("tr-TR", dateOptions);
    } else {
        date.textContent = startDate.toLocaleString("tr-TR", {
            weekday: "short",
            day: "numeric",
            month: "long",
            hour: "2-digit",
            minute: "2-digit"
        });
    }


    body.append(category, title, date);

    if (event.sold_out) {
        const price = document.createElement("p");
        price.className = "event-price event-price--soldout";
        price.textContent = "Tükendi";
        body.appendChild(price);
    } else if (event.price !== null && event.price !== undefined) {
        const price = document.createElement("p");
        price.className = "event-price";
        price.textContent = event.price > 0
            ? `${event.price.toLocaleString("tr-TR")} ₺`
            : "Ücretsiz";
        body.appendChild(price);
    }

    if (event.description) {
        const desc = document.createElement("p");
        desc.className = "event-desc";
        desc.textContent = event.description;
        body.appendChild(desc);
    }

    const detailLink = document.createElement("a");
    detailLink.href = `detail.html?id=${event.id}`;
    detailLink.textContent = "Detayları Gör →";
    detailLink.className = "detail-link";
    body.appendChild(detailLink);

    card.append(thumb, body);
    return card;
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
        container.innerHTML = "<p>Etkinlikler yükleniyor...</p>";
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

        if (!append) {
            container.innerHTML = "";
        }

        if (!append && events.length === 0) {
            container.textContent = "Ankara'da etkinlik bulunamadı.";
            loadMoreButton.hidden = true;
            return;
        }

        events.forEach(event => container.appendChild(buildEventCard(event)));

        loadMoreButton.hidden = pagination.page >= pagination.totalPages;



    } catch (error) {
        console.error("Etkinlikler alınamadı:", error);

        if (append) {
            pagination.page -= 1;
            loadMoreButton.hidden = false;

            alert("Daha fazla etkinlik yüklenemedi. Lütfen tekrar deneyin.");
        } else {
            loadMoreButton.hidden = true;
            container.textContent = "Etkinlikler yüklenirken hata oluştu.";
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
