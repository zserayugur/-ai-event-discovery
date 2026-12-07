/* Harita ikonları (Seray).
 * Ana sayfa (index.html) ve harita sayfası ortak kullanır.
 * Taslakta unpkg'den "lucide@latest" yükleniyordu; sürüm sabit olmadığı için
 * kullanılan birkaç ikon burada düz SVG olarak tutuluyor (dış bağımlılık yok).
 * Kullanım: <span class="ic" data-icon="search"></span>  ->  RotaIcons.render(root)
 */
(function () {
  const PATHS = {
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    x: '<path d="M18 6 6 18M6 6l12 12"/>',
    calendar: '<rect x="3" y="4.5" width="18" height="17" rx="2"/><path d="M16 2.5v4M8 2.5v4M3 10h18"/>',
    "chevron-down": '<path d="m6 9 6 6 6-6"/>',
    "chevron-up": '<path d="m18 15-6-6-6 6"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    minus: '<path d="M5 12h14"/>',
    compass: '<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',
    "map-pin": '<path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    sparkles: '<path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
    "arrow-up-right": '<path d="M7 17 17 7M8 7h9v9"/>',
    "arrow-right": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    navigation: '<path d="M3 11 21 3l-8 18-2-8z"/>',
    heart: '<path d="M12 20s-7-4.4-9.2-9A5 5 0 0 1 12 6a5 5 0 0 1 9.2 5C19 15.6 12 20 12 20z"/>',
    map: '<path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/>',
  };

  function svg(name) {
    const body = PATHS[name];
    if (!body) return "";
    return (
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + body + "</svg>"
    );
  }

  function render(root) {
    (root || document).querySelectorAll("[data-icon]").forEach((el) => {
      // ikon adları sabit listeden geliyor; kullanıcı verisi buraya girmez
      el.innerHTML = svg(el.dataset.icon);
    });
  }

  window.RotaIcons = { svg: svg, render: render };
})();
