/*
 * Ortak üst menü (Seray): bütün sayfaların en üstüne aynı menüyü ekler.
 *
 * Kullanım (frontend/events/, frontend/user/ veya frontend/search/ içindeki bir sayfada):
 *   <link rel="stylesheet" href="../js/site-nav.css">
 *   <script src="../js/api.js"></script>
 *   <script src="../js/site-nav.js"></script>
 *
 * Bütün sayfalar frontend/ altında tek seviye klasörde olduğu için
 * bağlantılar ../events/... ve ../user/... şeklinde her yerden çalışır.
 */
(function () {
    const user = window.Api ? Api.currentUser() : null;

    // Harita sayfasındaki üst bar ile aynı sıra ve adlar
    const links = [
        ["../search/map.html", "Harita"],
        ["../events/index.html", "Liste"],
        ["../search/calendar.html", "Takvim"],
    ];
    if (user) {
        links.push(["../user/for-you.html", "Senin için"]);
        links.push(["../user/interests.html", "İlgi alanlarım"]);
    } else {
        links.push(["../user/for-you.html", "Popüler"]);
    }

    const nav = document.createElement("nav");
    nav.className = "site-nav";
    nav.setAttribute("aria-label", "Ana menü");

    const inner = document.createElement("div");
    inner.className = "site-nav-inner";

    const brand = document.createElement("a");
    brand.className = "site-nav-brand";
    brand.href = "../index.html";
    const dot = document.createElement("span");
    dot.className = "site-nav-dot";
    const brandName = document.createElement("span");
    brandName.textContent = "Rota Ankara";
    brand.append(dot, brandName);

    const list = document.createElement("div");
    list.className = "site-nav-links";

    const here = window.location.pathname;
    function addLink(href, text, extraClass) {
        const a = document.createElement("a");
        a.href = href;
        a.textContent = text;
        if (extraClass) {
            a.className = extraClass;
        }
        // "../user/login.html" -> "/user/login.html" ile biten sayfa şu anki sayfa
        if (here.endsWith(href.replace("..", ""))) {
            a.setAttribute("aria-current", "page");
        }
        list.appendChild(a);
    }

    links.forEach(([href, text]) => addLink(href, text));

    if (user) {
        const name = document.createElement("span");
        name.className = "site-nav-user";
        name.textContent = user.name;
        list.appendChild(name);

        const logout = document.createElement("button");
        logout.type = "button";
        logout.textContent = "Çıkış";
        logout.addEventListener("click", async () => {
            await Api.logout();
            window.location.href = "../user/login.html";
        });
        list.appendChild(logout);
    } else {
        addLink("../user/login.html", "Giriş Yap");
        addLink("../user/register.html", "Kayıt Ol", "site-nav-cta");
    }

    inner.append(brand, list);
    nav.appendChild(inner);
    document.body.prepend(nav);
})();
