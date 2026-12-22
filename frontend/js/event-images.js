/* Shared event image validation and loading. */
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

        image.onerror = () => {
            image.onerror = null;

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
