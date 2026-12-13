// "Senin için" sayfası (Seray)
// GET /api/recommendations → { event, score, reason } listesi
// Kartlardaki butonlar favori, "ilgilenmiyorum" ve tıklama sinyallerini öneri motoruna gönderir.
// Kart görünümü: event-card.js (UserCards)

const eventsContainer = document.getElementById("events-container");
const pageMessage = document.getElementById("page-message");
const editInterestsLink = document.getElementById("edit-interests");

function showInfo(node) {
    pageMessage.innerHTML = "";
    pageMessage.append(node);
    pageMessage.classList.remove("hidden");
}

function infoWithLink(text, linkText, href) {
    const fragment = document.createDocumentFragment();
    fragment.append(text + " ");
    const link = document.createElement("a");
    link.href = href;
    link.textContent = linkText;
    fragment.append(link);
    return fragment;
}

// Örtük geri bildirim: hata olsa bile kullanıcıyı rahatsız etmeyiz.
function sendInteraction(eventId, type) {
    if (!Api.isLoggedIn()) {
        return Promise.resolve();
    }
    return Api.post("/interactions", { event_id: eventId, type: type }).catch((error) => {
        console.warn("Etkileşim kaydedilemedi:", error);
    });
}

function createCard(item) {
    const event = item.event;
    const card = UserCards.create(event, { reason: item.reason });

    const detail = document.createElement("a");
    detail.className = "detail-link";
    detail.href = UserCards.detailUrl(event);
    detail.textContent = "Detayları Gör →";
    detail.addEventListener("click", (e) => {
        // Sinyal gönderilene kadar kısa bir süre bekleyip sayfaya geç
        e.preventDefault();
        Promise.race([
            sendInteraction(event.id, "click"),
            new Promise((resolve) => setTimeout(resolve, 400)),
        ]).then(() => {
            window.location.href = detail.href;
        });
    });
    card.actions.appendChild(detail);

    if (Api.isLoggedIn()) {
        const favorite = document.createElement("button");
        favorite.type = "button";
        favorite.className = "icon-btn";
        favorite.setAttribute("aria-pressed", "false");
        favorite.textContent = "♡ Favori";
        favorite.addEventListener("click", async () => {
            const isFavorite = favorite.getAttribute("aria-pressed") === "true";
            favorite.disabled = true;
            try {
                if (isFavorite) {
                    await Api.del("/users/me/favorites/" + event.id);
                } else {
                    await Api.post("/users/me/favorites/" + event.id);
                }
                favorite.setAttribute("aria-pressed", isFavorite ? "false" : "true");
                favorite.textContent = isFavorite ? "♡ Favori" : "♥ Favoride";
            } catch (error) {
                UserCards.showError(card.element, error.message);
            } finally {
                favorite.disabled = false;
            }
        });

        const dismiss = document.createElement("button");
        dismiss.type = "button";
        dismiss.className = "icon-btn";
        dismiss.textContent = "İlgilenmiyorum";
        dismiss.title = "Bu etkinliği bir daha önerme";
        dismiss.addEventListener("click", async () => {
            dismiss.disabled = true;
            await sendInteraction(event.id, "dismiss");
            UserCards.remove(card.element, eventsContainer, "Şimdilik gösterecek başka öneri kalmadı.");
        });

        card.actions.append(favorite, dismiss);
    }

    return card.element;
}

async function loadRecommendations() {
    const user = Api.currentUser();

    if (!user) {
        document.getElementById("page-title").textContent = "Şu sıralar popüler";
        document.getElementById("page-subtitle").textContent = "Ankara'da yaklaşan ve çok beğenilen etkinlikler.";
        showInfo(infoWithLink("Sana özel öneriler için", "giriş yap", "login.html?next=" +
            encodeURIComponent(window.location.pathname)));
    } else {
        document.getElementById("page-title").textContent = "Senin için, " + user.name;
        editInterestsLink.classList.remove("hidden");
        if (!user.onboarding_done) {
            showInfo(infoWithLink("Önerilerin henüz genel.", "İlgi alanlarını seç", "interests.html"));
        }
    }

    try {
        const result = await Api.get("/recommendations?limit=20");
        eventsContainer.innerHTML = "";

        if (result.data.length === 0) {
            eventsContainer.textContent = "Şu an yaklaşan etkinlik bulunamadı.";
            return;
        }

        result.data.forEach((item) => {
            eventsContainer.appendChild(createCard(item));
        });
    } catch (error) {
        console.error("Öneriler alınamadı:", error);
        if (error.status === 401) {
            Api.clearSession();
            window.location.reload();
            return;
        }
        eventsContainer.textContent = "Öneriler yüklenirken hata oluştu: " + error.message;
    }
}

loadRecommendations();
