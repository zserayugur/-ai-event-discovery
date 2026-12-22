(function () {
    "use strict";

    function normalize(tags) {
        if (!Array.isArray(tags)) return [];

        return [...new Set(
            tags
                .filter(tag => typeof tag === "string")
                .map(tag => tag.trim())
                .filter(Boolean)
        )].sort((a, b) => a.localeCompare(b, "tr"));
    }

    function create(tags) {
        const names = normalize(tags);

        if (!names.length) return null;

        const container = document.createElement("div");
        container.className = "event-tags";
        container.setAttribute("role", "list");
        container.setAttribute("aria-label", "Etkinlik etiketleri");

        names.forEach(name => {
            const chip = document.createElement("span");
            chip.className = "event-tag-chip";
            chip.setAttribute("role", "listitem");
            chip.textContent = name;
            container.appendChild(chip);
        });

        return container;
    }

    function append(parent, tags) {
        const element = create(tags);

        if (element) {
            parent.appendChild(element);
        }

        return element;
    }

    window.EventTags = Object.freeze({
        normalize,
        create,
        append
    });
})();
