/*
 * Ortak üst menü (Seray): bütün sayfaların en üstüne aynı menüyü ekler.
 * Sitede başka üst menü yok; marka, bağlantılar ve giriş/çıkış alanı yalnızca buradan gelir.
 *
 * Kullanım (yollar sayfanın klasörüne göre yazılır):
 *   frontend/index.html          -> js/site-nav.css, js/api.js, js/site-nav.js
 *   frontend/events|user|search/ -> ../js/site-nav.css, ../js/api.js, ../js/site-nav.js
 *
 * Bağlantılar script'in kendi adresinden (document.currentScript) hesaplanır:
 * .../frontend/js/site-nav.js -> kök .../frontend/. Böylece sayfa hangi derinlikte olursa olsun çalışır.
 *
 * Menünün yüksekliği <html> üzerinde --site-nav-h değişkenine yazılır
 * (harita gibi tam ekran sayfalar kendi alanlarını bunun altına yerleştirir).
 */
(function () {
    const script = document.currentScript;
    const root = new URL("../", script ? script.src : window.location.href);
    const url = (path) => new URL(path, root).href;

    const user = window.Api ? Api.currentUser() : null;

    // Koyu tema: seçim tarayıcıda saklanır. Harita sayfasında da sayfa renkleri değişir, harita aynı kalır.
    const THEME_KEY = "rota-theme";
    const themeAllowed = true;
    function applyTheme(t) {
        if (themeAllowed && t === "dark") document.documentElement.dataset.theme = "dark";
        else delete document.documentElement.dataset.theme;
    }
    let theme = null;
    try { theme = localStorage.getItem(THEME_KEY); } catch (e) { /* gizli sekme */ }
    applyTheme(theme);

    // Liste sayfası menüde yok: ana sayfa aynı işi görüyor, listeye ana sayfadaki "Tümünü gör" ile gidilir.
    const links = [
        ["index.html", "Ana sayfa"],
        ["index.html#eventsSection", "Etkinlikler"],
        ["search/map.html", "Harita"],
        ["search/calendar.html", "Takvim"],
    ];
    // "Senin için" ayrı sayfa değil, ana sayfada "Senin için" seçeneği (index.html?gorunum=senin-icin)
    if (user) {
        links.push(["user/profile.html", "Profilim"]);
    }

    function samePage(path) {
        return new URL(url(path)).pathname === window.location.pathname;
    }

    function makeLink(path, text, extraClass) {
        const a = document.createElement("a");
        a.href = url(path);
        a.textContent = text;
        a.dataset.text = text; // site-nav.css: kalın hâlin genişliği baştan ayrılır
        if (extraClass) {
            a.className = extraClass;
        }
        // "#" içeren bağlantılar bir sayfa değil, o sayfadaki bir bölüm (ör. "Etkinlikler"
        // ana sayfadaki etkinlik bölümüne iner); "Ana sayfa" ile birlikte ikisi birden
        // kalın görünmesin diye bunlar "mevcut sayfa" sayılmaz.
        if (!path.includes("#") && samePage(path)) {
            a.setAttribute("aria-current", "page");
        }
        return a;
    }

    const nav = document.createElement("nav");
    nav.className = "site-nav";
    nav.setAttribute("aria-label", "Ana menü");

    const inner = document.createElement("div");
    inner.className = "site-nav-inner";

    // Marka -> ana sayfa
    const brand = document.createElement("a");
    brand.className = "site-nav-brand";
    brand.href = url("index.html");
    brand.setAttribute("aria-label", "Angora ana sayfa");
    // Angora logosu: açık ve koyu tema için iki sürüm, site-nav.css hangisinin görüneceğini seçer
    [["angora-logo-acik.svg", "site-nav-logo is-light"], ["angora-logo-koyu.svg", "site-nav-logo is-dark"]].forEach(([file, cls]) => {
        const img = document.createElement("img");
        img.src = url("img/logo/" + file);
        img.alt = "";
        img.className = cls;
        brand.appendChild(img);
    });

    // Sekme simgesi (sayfada yoksa eklenir)
    if (!document.querySelector('link[rel="icon"]')) {
        const icon = document.createElement("link");
        icon.rel = "icon";
        icon.type = "image/svg+xml";
        icon.href = url("img/logo/angora-simge.svg");
        document.head.appendChild(icon);
    }

    // Sayfa bağlantıları (mobilde "Menü" butonuyla açılan panel)
    const list = document.createElement("div");
    list.className = "site-nav-links";
    list.id = "siteNavLinks";
    links.forEach(([path, text]) => list.appendChild(makeLink(path, text)));
    if (!user) {
        // Mobilde Kayıt Ol panelde görünür; masaüstünde sağdaki butonda
        list.appendChild(makeLink("user/register.html", "Kayıt Ol", "site-nav-mobile-only"));
    }

    // Giriş / çıkış alanı (her ekran boyutunda görünür)
    const auth = document.createElement("div");
    auth.className = "site-nav-auth";
    if (user) {
        const name = document.createElement("span");
        name.className = "site-nav-user";
        name.textContent = user.name;
        auth.appendChild(name);

        const logout = document.createElement("button");
        logout.type = "button";
        logout.className = "site-nav-logout";
        logout.textContent = "Çıkış";
        logout.addEventListener("click", async () => {
            try {
                await Api.logout();
            } finally {
                window.location.href = url("user/login.html");
            }
        });
        auth.appendChild(logout);
    } else {
        const login = makeLink("user/login.html", "Giriş Yap", "site-nav-login");
        if (!samePage("user/login.html") && !samePage("user/register.html")) {
            login.href += "?next=" + encodeURIComponent(window.location.pathname + window.location.search);
        }
        auth.appendChild(login);
        auth.appendChild(makeLink("user/register.html", "Kayıt Ol", "site-nav-cta site-nav-desktop-only"));
    }

    if (themeAllowed) {
        const themeBtn = document.createElement("button");
        themeBtn.type = "button";
        themeBtn.className = "site-nav-theme";
        const sun = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';
        const moon = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>';
        const syncThemeBtn = () => {
            const dark = document.documentElement.dataset.theme === "dark";
            themeBtn.innerHTML = dark ? sun : moon;
            themeBtn.setAttribute("aria-label", dark ? "Açık temaya geç" : "Koyu temaya geç");
            themeBtn.title = themeBtn.getAttribute("aria-label");
        };
        themeBtn.addEventListener("click", () => {
            theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
            try { localStorage.setItem(THEME_KEY, theme); } catch (e) { /* gizli sekme */ }
            applyTheme(theme);
            syncThemeBtn();
        });
        syncThemeBtn();
        auth.prepend(themeBtn);
    }

    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "site-nav-toggle";
    toggle.setAttribute("aria-controls", list.id);
    toggle.setAttribute("aria-expanded", "false");
    toggle.innerHTML = '<span class="site-nav-burger" aria-hidden="true"></span><span>Menü</span>';
    auth.appendChild(toggle);

    function setOpen(open) {
        nav.classList.toggle("is-open", open);
        toggle.setAttribute("aria-expanded", String(open));
    }
    toggle.addEventListener("click", (e) => {
        e.stopPropagation();
        setOpen(!nav.classList.contains("is-open"));
    });
    document.addEventListener("click", (e) => {
        if (!nav.contains(e.target)) setOpen(false);
    });
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") setOpen(false);
    });

    inner.append(brand, list, auth);
    nav.appendChild(inner);
    document.body.prepend(nav);

    // Menü yüksekliğini CSS'e ver (harita sayfası bunu kullanır)
    function syncHeight() {
        document.documentElement.style.setProperty("--site-nav-h", nav.offsetHeight + "px");
    }
    syncHeight();
    if (window.ResizeObserver) {
        new ResizeObserver(syncHeight).observe(nav);
    } else {
        window.addEventListener("resize", syncHeight);
    }
})();
