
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

            const title = document.createElement("h3");
            title.textContent = event.title;

            const category = document.createElement("p");
            category.textContent = "Kategori: " + event.category;

            const date = document.createElement("p");
            date.textContent = "Tarih: " +
                new Date(event.start_date).toLocaleString("tr-TR");

            
            card.appendChild(title);
            card.appendChild(category);
            card.appendChild(date);

            const detailLink = document.createElement("a");
            detailLink.href = `detail.html?id=${event.id}`;
            detailLink.textContent = "Detayları Gör";
            detailLink.className = "detail-link";

            card.appendChild(detailLink);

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