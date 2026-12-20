// Giriş sayfası (Seray): POST /api/auth/login

const loginForm = document.getElementById("login-form");
const loginMessage = document.getElementById("form-message");
const loginButton = document.getElementById("submit-button");

function showMessage(text) {
    loginMessage.textContent = text;
    loginMessage.classList.remove("hidden");
}

// Girişten sonra nereye gidilecek: ?next=... varsa oraya,
// ilgi alanı seçilmemişse ilgi alanı ekranına, yoksa "Senin için" sayfasına.
function nextPage(user) {
    const next = new URLSearchParams(window.location.search).get("next");
    if (next && next.startsWith("/") && !next.startsWith("//")) {
        return next;
    }
    return user.onboarding_done ? "../index.html?gorunum=senin-icin#eventsSection" : "interests.html";
}

if (Api.isLoggedIn()) {
    window.location.href = nextPage(Api.currentUser());
}

loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    loginMessage.classList.add("hidden");

    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;

    if (!email || !password) {
        showMessage("E-posta ve şifre alanlarını doldur.");
        return;
    }

    loginButton.disabled = true;
    loginButton.textContent = "Giriş yapılıyor...";

    try {
        const result = await Api.post("/auth/login", { email: email, password: password });
        Api.setSession(result.data);
        window.location.href = nextPage(result.data.user);
    } catch (error) {
        showMessage(error.message);
        loginButton.disabled = false;
        loginButton.textContent = "Giriş Yap";
    }
});
