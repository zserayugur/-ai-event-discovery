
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

        function addInfo(label, value) {
            if (value === null || value === undefined || value === "") {
                return;
            }

            const p = document.createElement("p");
            const strong = document.createElement("strong");

            strong.textContent = label + ": ";
            p.append(strong, document.createTextNode(String(value)));
            container.appendChild(p);
        }

        const title = document.createElement("h2");
        title.textContent = event.title;
        container.appendChild(title);

        const description = document.createElement("p");
        description.textContent =
            event.description || "Açıklama bulunmuyor.";
        container.appendChild(description);

        addInfo("Kategori", event.category);

        if (event.start_date) {
            addInfo(
                "Başlangıç",
                new Date(event.start_date).toLocaleString("tr-TR")
            );
        }

        if (event.end_date) {
            addInfo(
                "Bitiş",
                new Date(event.end_date).toLocaleString("tr-TR")
            );
        }

        if (event.venue) {
            addInfo("Mekân", event.venue.name);
            addInfo("Şehir", event.venue.city);
            addInfo("Adres", event.venue.address);
        }

        addInfo(
            "Fiyat",
            event.price === null || event.price === undefined
                ? null
                : event.price === 0
                    ? "Ücretsiz"
                    : event.price + " TL"
        );

        addInfo("Kaynak", event.source);

        if (event.source_url) {
            const link = document.createElement("a");
            link.href = event.source_url;
            link.textContent = "Etkinliğin kaynak sayfasına git →";
            link.target = "_blank";
            link.rel = "noopener noreferrer";

            container.appendChild(link);
        }

    } catch (error) {
        console.error("Etkinlik detayı alınamadı:", error);
        container.textContent =
            "Etkinlik bilgileri yüklenirken hata oluştu.";
    }
}

loadEventDetail();
