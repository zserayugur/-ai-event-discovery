// Profil sayfası (Seray)
// GET/PUT /api/users/me, GET /api/users/me/interests,
// GET /api/users/me/favorites, DELETE /api/users/me/favorites/{id},
// GET /api/users/me/ratings, POST /api/events/{id}/rating
// Favoriden çıkarmak ve puan vermek öneri motorunun sinyallerini doğrudan değiştirir.

const ANKARA_DISTRICTS = [
    "Akyurt", "Altındağ", "Ayaş", "Bala", "Beypazarı", "Çamlıdere", "Çankaya", "Çubuk", "Elmadağ",
    "Etimesgut", "Evren", "Gölbaşı", "Güdül", "Haymana", "Kahramankazan", "Kalecik", "Keçiören",
    "Kızılcahamam", "Mamak", "Nallıhan", "Polatlı", "Pursaklar", "Sincan", "Şereflikoçhisar", "Yenimahalle",
];

const profileForm = document.getElementById("profile-form");
const nameInput = document.getElementById("name");
const emailInput = document.getElementById("email");
const districtSelect = document.getElementById("district");
const saveButton = document.getElementById("save-button");
const profileMessage = document.getElementById("profile-message");
const pageMessage = document.getElementById("page-message");
const interestList = document.getElementById("interest-list");
const favoritesContainer = document.getElementById("favorites-container");
const ratingsContainer = document.getElementById("ratings-container");

// event id -> verilen puan (favori kartlarında da gösterilir)
const ratings = new Map();

function showProfileMessage(text, kind) {
    profileMessage.textContent = text;
    profileMessage.className = "message " + kind;
}

function setCount(id, value) {
    document.getElementById(id).textContent = value;
}

// --- Bilgilerim ---

function fillDistricts(current) {
    ANKARA_DISTRICTS.forEach((name) => {
        const option = document.createElement("option");
        option.value = name;
        option.textContent = name;
        districtSelect.appendChild(option);
    });
    // Listede olmayan eski bir değer varsa kaybolmasın
    if (current && !ANKARA_DISTRICTS.includes(current)) {
        const option = document.createElement("option");
        option.value = current;
        option.textContent = current;
        districtSelect.appendChild(option);
    }
    districtSelect.value = current || "";
}

function fillProfile(user) {
    document.getElementById("page-title").textContent = "Merhaba, " + user.name;
    nameInput.value = user.name;
    emailInput.value = user.email;
}

profileForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const name = nameInput.value.trim();
    if (!name) {
        showProfileMessage("Ad boş olamaz.", "error");
        return;
    }

    saveButton.disabled = true;
    saveButton.textContent = "Kaydediliyor...";
    try {
        const result = await Api.put("/users/me", { name: name, district: districtSelect.value || null });
        Api.updateUser(result.data);
        fillProfile(result.data);
        // Üst menüdeki ad da güncellensin
        const navName = document.querySelector(".site-nav-user");
        if (navName) {
            navName.textContent = result.data.name;
        }
        showProfileMessage("Bilgilerin kaydedildi.", "success");
    } catch (error) {
        showProfileMessage(error.message, "error");
    } finally {
        saveButton.disabled = false;
        saveButton.textContent = "Kaydet";
    }
});

// --- İlgi alanları ---

function renderInterests(interests) {
    interestList.innerHTML = "";
    if (interests.length === 0) {
        const link = document.createElement("a");
        link.href = "interests.html";
        link.className = "btn secondary";
        link.textContent = "İlgi alanlarını seç";
        interestList.appendChild(link);
        return;
    }
    interests.forEach((interest) => {
        const pill = document.createElement("span");
        pill.className = "r-chip";
        const dot = document.createElement("span");
        dot.className = "r-dot";
        dot.style.background = UserCards.categoryColor(interest.name);
        pill.append(dot, UserCards.capitalize(interest.name));
        interestList.appendChild(pill);
    });
}

// --- Yıldızla puanlama ---

function createStars(eventId, onRated) {
    const wrap = document.createElement("div");
    wrap.className = "stars";
    wrap.setAttribute("role", "group");
    wrap.setAttribute("aria-label", "Puan ver");

    const buttons = [];
    function paint(value) {
        buttons.forEach((b, i) => {
            b.classList.toggle("on", i < value);
            b.setAttribute("aria-pressed", i < value ? "true" : "false");
        });
    }

    for (let value = 1; value <= 5; value++) {
        const star = document.createElement("button");
        star.type = "button";
        star.textContent = "★";
        star.title = value + " yıldız";
        star.setAttribute("aria-label", value + " yıldız");
        star.addEventListener("click", async () => {
            const previous = ratings.get(eventId) || 0;
            paint(value);
            try {
                // Puan vermeden önce "gittim" bildirimi gerekiyor (bkz. backend:
                // EVENT_NOT_ATTENDED); yıldıza tıklamak ikisini birden kapsar.
                await Api.post("/interactions", { event_id: eventId, type: "attended" });
                await Api.post("/events/" + eventId + "/rating", { rating: value });
                const isNew = !ratings.has(eventId);
                ratings.set(eventId, value);
                if (onRated) {
                    onRated(value, isNew);
                }
            } catch (error) {
                paint(previous);
                UserCards.showError(wrap.closest(".event-card"), error.message);
            }
        });
        buttons.push(star);
        wrap.appendChild(star);
    }
    paint(ratings.get(eventId) || 0);
    return wrap;
}

function detailLink(event) {
    const link = document.createElement("a");
    link.className = "detail-link";
    link.href = UserCards.detailUrl(event);
    link.textContent = "Detay →";
    return link;
}

// --- Favoriler ---

function renderFavorites(events) {
    favoritesContainer.innerHTML = "";
    setCount("favorite-count", events.length);

    if (events.length === 0) {
        const p = document.createElement("p");
        p.append("Henüz favorin yok. ");
        const link = document.createElement("a");
        link.href = "../index.html?gorunum=senin-icin#eventsSection";
        link.textContent = "Önerilere göz at";
        p.appendChild(link);
        favoritesContainer.appendChild(p);
        return;
    }

    events.forEach((event) => {
        const card = UserCards.create(event);

        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "icon-btn";
        remove.setAttribute("aria-pressed", "true");
        remove.textContent = "♥ Favoriden çıkar";
        remove.addEventListener("click", async () => {
            remove.disabled = true;
            try {
                await Api.del("/users/me/favorites/" + event.id);
                UserCards.remove(card.element, favoritesContainer, "Favori listen boş.");
                setCount("favorite-count", favoritesContainer.querySelectorAll(".event-card:not(.removing)").length);
            } catch (error) {
                remove.disabled = false;
                UserCards.showError(card.element, error.message);
            }
        });

        // Henüz gerçekleşmemiş bir etkinliğe puan verilemez (backend da reddeder);
        // onun yerine ne zaman puan verilebileceğini hatırlatan bir not gösterilir.
        const isPast = new Date(event.start_date) < new Date();
        const ratingControl = isPast
            ? createStars(event.id, (value, isNew) => {
                if (isNew) {
                    loadRatings();
                }
            })
            : (() => {
                const note = document.createElement("p");
                note.className = "rating-hint";
                note.textContent = "Etkinlikten sonra puan verebilirsin.";
                return note;
            })();

        card.actions.append(ratingControl, remove, detailLink(event));
        favoritesContainer.appendChild(card.element);
    });
}

// --- Puanladıklarım ---

function renderRatings(items) {
    ratingsContainer.innerHTML = "";
    setCount("rating-count", items.length);

    if (items.length === 0) {
        const p = document.createElement("p");
        p.textContent = "Henüz puan vermedin. Favorilerindeki yıldızlarla puan verebilirsin; " +
            "puanların önerileri de etkiler.";
        ratingsContainer.appendChild(p);
        return;
    }

    items.forEach((item) => {
        const card = UserCards.create(item.event);
        card.actions.append(createStars(item.event.id), detailLink(item.event));
        ratingsContainer.appendChild(card.element);
    });
}

async function loadRatings() {
    const result = await Api.get("/users/me/ratings");
    ratings.clear();
    result.data.forEach((item) => ratings.set(item.event.id, item.rating));
    renderRatings(result.data);
}

// --- Sayfa ---

async function loadPage() {
    try {
        const [me, interests, favorites] = await Promise.all([
            Api.get("/users/me"),
            Api.get("/users/me/interests"),
            Api.get("/users/me/favorites?limit=100"),
            loadRatings(),
        ]);
        Api.updateUser(me.data);
        fillProfile(me.data);
        fillDistricts(me.data.district);
        renderInterests(interests.data);
        renderFavorites(favorites.data);
    } catch (error) {
        if (error.status === 401) {
            Api.clearSession();
            Api.requireLogin();
            return;
        }
        pageMessage.textContent = "Profil yüklenemedi: " + error.message;
        pageMessage.classList.remove("hidden");
    }
}

if (Api.requireLogin()) {
    loadPage();
}
