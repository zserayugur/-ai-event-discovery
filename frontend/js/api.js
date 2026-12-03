/*
 * Ortak API istemcisi (Seray).
 *
 * Bütün sayfalar FastAPI'ye bu dosya üzerinden istek atabilir:
 *
 *   <script src="../js/api.js"></script>
 *   const events = await Api.get("/recommendations");
 *
 * - Giriş yapılmışsa Authorization: Bearer <token> başlığını kendisi ekler.
 * - Access token'ın süresi dolarsa refresh token ile bir kez yeniler ve isteği tekrarlar.
 * - Hata yanıtlarını { error: { code, message } } formatından okuyup ApiError fırlatır.
 */
(function () {
    const API_BASE = "http://127.0.0.1:8000/api";
    const STORAGE_KEY = "ankara-etkinlik-oturum";

    class ApiError extends Error {
        constructor(status, code, message) {
            super(message);
            this.status = status;
            this.code = code;
        }
    }

    // --- Oturum (localStorage) ---

    function readSession() {
        try {
            return JSON.parse(localStorage.getItem(STORAGE_KEY)) || null;
        } catch (e) {
            return null;
        }
    }

    function saveSession(session) {
        try {
            localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
        } catch (e) {
            console.warn("Oturum kaydedilemedi:", e);
        }
    }

    function setSession(authData) {
        // authData: /auth/login veya /auth/register yanıtındaki data alanı
        saveSession({
            user: authData.user,
            accessToken: authData.access_token,
            refreshToken: authData.refresh_token,
        });
    }

    function updateUser(user) {
        const session = readSession();
        if (session) {
            session.user = user;
            saveSession(session);
        }
    }

    function clearSession() {
        try {
            localStorage.removeItem(STORAGE_KEY);
        } catch (e) {
            /* yoksay */
        }
    }

    function currentUser() {
        const session = readSession();
        return session ? session.user : null;
    }

    function isLoggedIn() {
        return readSession() !== null;
    }

    // --- İstek ---

    async function parseError(response) {
        try {
            const body = await response.json();
            if (body.error) {
                return new ApiError(response.status, body.error.code, body.error.message);
            }
            if (body.detail) {
                return new ApiError(response.status, "ERROR", String(body.detail));
            }
        } catch (e) {
            /* gövde JSON değil */
        }
        return new ApiError(response.status, "ERROR", "Sunucu hatası (" + response.status + ")");
    }

    async function refreshAccessToken() {
        const session = readSession();
        if (!session || !session.refreshToken) {
            return false;
        }
        const response = await fetch(API_BASE + "/auth/refresh", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ refresh_token: session.refreshToken }),
        });
        if (!response.ok) {
            clearSession();
            return false;
        }
        const result = await response.json();
        session.accessToken = result.data.access_token;
        saveSession(session);
        return true;
    }

    async function request(method, path, body, retried) {
        const headers = {};
        const session = readSession();
        if (session && session.accessToken) {
            headers["Authorization"] = "Bearer " + session.accessToken;
        }
        if (body !== undefined) {
            headers["Content-Type"] = "application/json";
        }

        let response;
        try {
            response = await fetch(API_BASE + path, {
                method: method,
                headers: headers,
                body: body !== undefined ? JSON.stringify(body) : undefined,
            });
        } catch (e) {
            throw new ApiError(0, "NETWORK_ERROR", "Sunucuya ulaşılamadı. Backend çalışıyor mu?");
        }

        if (response.status === 401 && session && !retried) {
            if (await refreshAccessToken()) {
                return request(method, path, body, true);
            }
        }

        if (!response.ok) {
            throw await parseError(response);
        }
        if (response.status === 204 || response.status === 202) {
            return null;
        }
        const text = await response.text();
        return text ? JSON.parse(text) : null;
    }

    // --- Sayfa yardımcıları ---

    // Giriş gerektiren sayfaların başında çağrılır; giriş yoksa login sayfasına yollar.
    function requireLogin(loginPage) {
        if (!isLoggedIn()) {
            const next = encodeURIComponent(window.location.pathname + window.location.search);
            window.location.href = (loginPage || "login.html") + "?next=" + next;
            return false;
        }
        return true;
    }

    async function logout() {
        try {
            await request("POST", "/auth/logout");
        } catch (e) {
            /* çıkışta sunucu hatası önemli değil */
        }
        clearSession();
    }

    window.Api = {
        BASE: API_BASE,
        ApiError: ApiError,
        get: (path) => request("GET", path),
        post: (path, body) => request("POST", path, body),
        put: (path, body) => request("PUT", path, body),
        del: (path) => request("DELETE", path),
        setSession: setSession,
        updateUser: updateUser,
        clearSession: clearSession,
        currentUser: currentUser,
        isLoggedIn: isLoggedIn,
        requireLogin: requireLogin,
        logout: logout,
    };
})();
