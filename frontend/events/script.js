
// Kategori renkleri harita sayfasıyla aynı (css/rota-theme.css)
function categoryColor(name) {
    const key = String(name || "").toLocaleLowerCase("tr-TR");
    const value = getComputedStyle(document.documentElement).getPropertyValue("--c-" + key).trim();
    return value || getComputedStyle(document.documentElement).getPropertyValue("--c-default").trim() || "#64616E";
}

async function loadEvents(searchText = "", category = "") {


    const container = document.getElementById("events-container");

    container.innerHTML = "<p>Etkinlikler yükleniyor...</p>";

    try {
        
const params = new URLSearchParams({
    city: "Ankara",
    page: "1",
    limit: "10"
});

if (searchText.trim()) {
    params.set("search", searchText.trim());
}

if (category) {
    params.set("category", category);
}


const response = await fetch(
    `http://127.0.0.1:8000/api/events?${params.toString()}`
);


        if (!response.ok) {
            throw new Error("API isteği başarısız: " + response.status);
        }

        const result = await response.json();
        const events = result.data;

        container.innerHTML = "";

        if (events.length === 0) {
            container.textContent = "Ankara'da etkinlik bulunamadı.";
            return;
        }

        events.forEach(event => {
            const card = document.createElement("div");
            card.className = "event-card";

            // Görselsiz kart üst kısmı: kategori renginde, baş harfli (harita sayfasıyla aynı)
            const color = categoryColor(event.category);
            const thumb = document.createElement("div");
            thumb.className = "event-thumb";
            thumb.style.background = `linear-gradient(140deg, ${color}, ${color}b3)`;
            thumb.textContent = (event.category || "?").charAt(0).toLocaleUpperCase("tr-TR");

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
            date.textContent = new Date(event.start_date).toLocaleString("tr-TR", {
                weekday: "short", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit"
            });

            body.append(category, title, date);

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

            container.appendChild(card);

        });

    } catch (error) {
        console.error("Etkinlikler alınamadı:", error);
        container.textContent = "Etkinlikler yüklenirken hata oluştu.";
    }
}

const searchInput = document.getElementById("search-input");
const searchButton = document.getElementById("search-button");
const categoryFilter = document.getElementById("category-filter");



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

loadEvents();