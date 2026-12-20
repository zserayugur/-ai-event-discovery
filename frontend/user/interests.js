// İlgi alanı seçimi / cold start ekranı (Seray)
// GET /api/categories, GET /api/users/me/interests, PUT /api/users/me/interests

const categoryList = document.getElementById("category-list");
const saveButton = document.getElementById("save-button");
const selectedCount = document.getElementById("selected-count");
const interestsMessage = document.getElementById("form-message");

const selected = new Set();

function showMessage(text) {
    interestsMessage.textContent = text;
    interestsMessage.classList.remove("hidden");
}

function capitalize(text) {
    return text.charAt(0).toLocaleUpperCase("tr-TR") + text.slice(1);
}

// Kategori rengi harita sayfasıyla aynı (../css/rota-theme.css: --c-konser ...)
function categoryColor(name) {
    const style = getComputedStyle(document.documentElement);
    return style.getPropertyValue("--c-" + name.toLocaleLowerCase("tr-TR")).trim() ||
        style.getPropertyValue("--c-default").trim();
}

function refreshCounter() {
    selectedCount.textContent = selected.size + " tür seçildi";
    saveButton.disabled = selected.size === 0;
}

function renderCategories(categories) {
    categoryList.innerHTML = "";

    if (categories.length === 0) {
        categoryList.textContent = "Henüz kategori yok. Etkinlik verisi yüklendikten sonra tekrar dene.";
        return;
    }

    categories.forEach((category) => {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "chip";
        const dot = document.createElement("span");
        dot.className = "r-dot";
        dot.style.background = categoryColor(category.name);
        chip.append(dot, capitalize(category.name));
        chip.setAttribute("aria-pressed", selected.has(category.id) ? "true" : "false");

        chip.addEventListener("click", () => {
            if (selected.has(category.id)) {
                selected.delete(category.id);
            } else {
                selected.add(category.id);
            }
            chip.setAttribute("aria-pressed", selected.has(category.id) ? "true" : "false");
            refreshCounter();
        });

        categoryList.appendChild(chip);
    });
    refreshCounter();
}

async function loadPage() {
    try {
        const [categories, interests] = await Promise.all([
            Api.get("/categories"),
            Api.get("/users/me/interests"),
        ]);
        interests.data.forEach((interest) => selected.add(interest.id));
        renderCategories(categories.data);
    } catch (error) {
        if (error.status === 401) {
            Api.clearSession();
            Api.requireLogin();
            return;
        }
        categoryList.textContent = "";
        showMessage(error.message);
    }
}

saveButton.addEventListener("click", async () => {
    interestsMessage.classList.add("hidden");
    saveButton.disabled = true;
    saveButton.textContent = "Kaydediliyor...";

    try {
        await Api.put("/users/me/interests", { category_ids: Array.from(selected) });
        const me = await Api.get("/users/me");
        Api.updateUser(me.data);
        window.location.href = "../index.html?gorunum=senin-icin#eventsSection";
    } catch (error) {
        showMessage(error.message);
        saveButton.disabled = false;
        saveButton.textContent = "Kaydet ve önerileri gör";
    }
});

if (Api.requireLogin()) {
    loadPage();
}
