/*
 * Yüklenme animasyonu: Atakule, Anıtkabir, Kocatepe Camii ve Ankara Kalesi döngüde.
 * Stil: js/ankara-loader.css.
 *
 *   kutu.appendChild(AnkaraLoader.create("Etkinlikler yükleniyor…"));
 *   kutu.appendChild(AnkaraLoader.create("Mekânlar yükleniyor…", { small: true }));
 *
 * Veri gelince kutunun içi zaten temizlendiği için ayrıca durdurmak gerekmez.
 */
(function () {
  // İçteki <svg>, zemin çizgisinin (y=100) altında kalan kısmı kırpar: yapılar yerden çıkıyormuş gibi görünür.
  const SCENE = `
<svg class="al-scene" viewBox="0 0 120 106" aria-hidden="true" focusable="false">
  <circle class="al-dot al-dot--orange" cx="16" cy="34" r="7"/>
  <circle class="al-dot al-dot--mint" cx="105" cy="26" r="8"/>
  <circle class="al-dot al-dot--mint" cx="26" cy="56" r="4"/>
  <circle class="al-dot al-dot--orange" cx="96" cy="50" r="4"/>
  <svg x="0" y="0" width="120" height="100" viewBox="0 0 120 100" overflow="hidden">
    <g class="al-building"><!-- Atakule -->
      <rect x="59" y="4" width="2" height="11" rx="1"/>
      <circle cx="60" cy="17" r="3"/>
      <ellipse cx="60" cy="25" rx="13" ry="5.5"/>
      <rect x="57" y="28" width="6" height="8"/>
      <ellipse cx="60" cy="37" rx="10" ry="4" fill="none" stroke="currentColor" stroke-width="1.8"/>
      <rect x="58" y="34" width="4" height="56"/>
      <polygon points="49,88 71,88 66,100 54,100"/>
    </g>
    <g class="al-building"><!-- Anıtkabir -->
      <g transform="translate(9 59.2) scale(.6)">
        <rect x="0" y="58" width="170" height="10"/>
        <rect x="10" y="50" width="150" height="9"/>
        <rect x="14" y="16" width="142" height="17"/>
        <path d="M21 32h8v20h-8zM41 32h8v20h-8zM61 32h8v20h-8zM81 32h8v20h-8zM101 32h8v20h-8zM121 32h8v20h-8zM141 32h8v20h-8z"/>
      </g>
    </g>
    <g class="al-building"><!-- Kocatepe Camii -->
      <g transform="translate(23.1 5.7) scale(.41)">
        <path d="M6 60h8v152H6zM2 60h16L10 30zM166 60h8v152h-8zM162 60h16l-8-30z"/>
        <rect x="0" y="210" width="180" height="20"/>
        <path d="M50 211V150Q50 95 90 95Q130 95 130 150V211Z"/>
        <circle cx="90" cy="88" r="7"/>
      </g>
    </g>
    <g class="al-building"><!-- Ankara Kalesi -->
      <path d="M16 100V52h5v5h4v-5h5v5h4v-5h5v48z"/>
      <path d="M81 100V44h5v5h4v-5h5v5h4v-5h5v56z"/>
      <path fill-rule="evenodd" d="M38 100V68h5v5h5v-5h5v5h5v-5h4v5h5v-5h5v5h5v-5h5v32zM52 100h16V91a8 8 0 0 0-16 0z"/>
      <rect x="91.7" y="24" width="1.6" height="21"/>
      <path d="M93 24l12 4-12 4z"/>
    </g>
  </svg>
  <rect x="4" y="100" width="112" height="3" rx="1.5"/>
</svg>`;

  function create(text, opts) {
    const box = document.createElement("div");
    box.className = "ankara-loader" + (opts && opts.small ? " is-small" : "");
    box.setAttribute("role", "status");
    box.innerHTML = SCENE; // sabit çizim, dış veri değil
    const p = document.createElement("p");
    p.textContent = text || "Yükleniyor…";
    box.appendChild(p);
    return box;
  }

  window.AnkaraLoader = { create };
})();
