// Giriş yapılmış sayfalardaki üst menü (Seray): kullanıcı adı ve çıkış butonu.
// Kullanım: <div id="user-nav"></div> ve api.js'ten sonra <script src="nav.js"></script>

(function () {
    const slot = document.getElementById("user-nav");
    if (!slot) {
        return;
    }

    const user = Api.currentUser();
    if (!user) {
        const login = document.createElement("a");
        login.href = "login.html";
        login.textContent = "Giriş Yap";
        const register = document.createElement("a");
        register.href = "register.html";
        register.textContent = "Kayıt Ol";
        slot.append(login, register);
        return;
    }

    const links = [
        ["for-you.html", "Senin için"],
        ["interests.html", "İlgi alanlarım"],
    ];
    links.forEach(([href, text]) => {
        const a = document.createElement("a");
        a.href = href;
        a.textContent = text;
        if (window.location.pathname.endsWith("/" + href)) {
            a.setAttribute("aria-current", "page");
        }
        slot.appendChild(a);
    });

    const logout = document.createElement("button");
    logout.type = "button";
    logout.textContent = "Çıkış (" + user.name + ")";
    logout.addEventListener("click", async () => {
        await Api.logout();
        window.location.href = "login.html";
    });
    slot.appendChild(logout);
})();
