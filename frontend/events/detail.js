
async function loadEventDetail() {
    const container = document.getElementById("event-detail");

    const params = new URLSearchParams(window.location.search);
    const eventId = params.get("id");

    if (!eventId || !/^[1-9]\d*$/.test(eventId)) {
        container.textContent = "Geçerli bir etkinlik seçilmedi.";
        return;
    }

    try {
        const response = await fetch(
            `http://127.0.0.1:8000/api/events/${eventId}`
        );

        if (!response.ok) {
            throw new Error("Etkinlik alınamadı: " + response.status);
        }

        const result = await response.json();
        const event = result.data;

        container.innerHTML = "";

        const title = document.createElement("h2");
        title.textContent = event.title;

        const description = document.createElement("p");
        description.textContent =
            event.description || "Açıklama bulunmuyor.";

        const category = document.createElement("p");
        category.textContent = "Kategori: " + event.category;

        const date = document.createElement("p");
        date.textContent = "Başlangıç: " +
            new Date(event.start_date).toLocaleString("tr-TR");

        container.appendChild(title);
        container.appendChild(description);
        container.appendChild(category);
        container.appendChild(date);

    } catch (error) {
        console.error("Etkinlik detayı alınamadı:", error);
        container.textContent =
            "Etkinlik bilgileri yüklenirken hata oluştu.";
    }
}

loadEventDetail();
