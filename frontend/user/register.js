// Kayıt sayfası (Seray): POST /api/auth/register

const registerForm = document.getElementById("register-form");
const registerMessage = document.getElementById("form-message");
const registerButton = document.getElementById("submit-button");

function showMessage(text) {
    registerMessage.textContent = text;
    registerMessage.classList.remove("hidden");
}

function validate(name, email, password, passwordAgain) {
    if (!name || !email || !password) {
        return "Bütün alanları doldur.";
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        return "Geçerli bir e-posta adresi gir.";
    }
    if (password.length < 8) {
        return "Şifre en az 8 karakter olmalı.";
    }
    if (password !== passwordAgain) {
        return "Şifreler birbiriyle aynı değil.";
    }
    return null;
}

if (Api.isLoggedIn()) {
    window.location.href = "../index.html?gorunum=senin-icin#eventsSection";
}

registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    registerMessage.classList.add("hidden");

    const name = document.getElementById("name").value.trim();
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;
    const passwordAgain = document.getElementById("password-again").value;

    const problem = validate(name, email, password, passwordAgain);
    if (problem) {
        showMessage(problem);
        return;
    }

    registerButton.disabled = true;
    registerButton.textContent = "Hesap oluşturuluyor...";

    try {
        const result = await Api.post("/auth/register", { name: name, email: email, password: password });
        Api.setSession(result.data);
        // Yeni kullanıcı: önce ilgi alanlarını seçsin (cold start)
        window.location.href = "interests.html";
    } catch (error) {
        showMessage(error.message);
        registerButton.disabled = false;
        registerButton.textContent = "Kayıt Ol";
    }
});
