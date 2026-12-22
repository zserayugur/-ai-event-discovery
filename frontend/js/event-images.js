/* Shared event image validation, loading and bounded retry. */
(function () {
    "use strict";

    const BLOCKED_HOSTS = new Set([
        "bilet.cankaya.bel.tr"
    ]);

    function resolveUrl(value) {
        if (typeof value !== "string" || !value.trim()) {
            return null;
        }

        try {
            const url = new URL(value.trim());

            if (!["http:", "https:"].includes(url.protocol)) {
                return null;
            }

            if (url.username || url.password) {
                return null;
            }

            const hostname = url.hostname
                .toLowerCase()
                .replace(/\.$/, "");

            if (BLOCKED_HOSTS.has(hostname)) {
                return null;
            }

            if (
                ["biletix.com", "www.biletix.com"].includes(hostname) &&
                /\/noimage\.gif$/i.test(url.pathname)
            ) {
                return null;
            }

            return url.href;
        } catch (_) {
            return null;
        }
    }

    function create(value, options = {}) {
        const url = resolveUrl(value);

        if (!url) {
            return null;
        }

        const image = document.createElement("img");

        image.alt = options.alt || "";
        image.loading = "lazy";
        image.decoding = "async";
        image.referrerPolicy = "no-referrer";

        let retried = false;
        let retryTimer = null;

        image.onload = () => {
            clearTimeout(retryTimer);
            image.onload = null;
            image.onerror = null;
        };

        image.onerror = () => {
            if (!retried) {
                retried = true;

                retryTimer = setTimeout(() => {
                    if (image.isConnected) {
                        image.removeAttribute("src");
                        image.src = url;
                    }
                }, 1200);

                return;
            }

            clearTimeout(retryTimer);
            image.onerror = null;
            image.onload = null;

            if (typeof options.onError === "function") {
                options.onError(image);
            } else {
                image.remove();
            }
        };

        if (
            Number.isInteger(options.width) &&
            options.width > 0 &&
            Number.isInteger(options.height) &&
            options.height > 0
        ) {
            image.width = options.width;
            image.height = options.height;
        }

        image.src = url;

        return image;
    }

    window.EventImages = Object.freeze({
        resolveUrl,
        create
    });
})();
