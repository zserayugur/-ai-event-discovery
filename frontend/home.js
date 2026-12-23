/* Ana sayfa (Seray): "Rota Ankara" tasarımı, gerçek veriyle.
 *
 * Taslaktaki elle yazılmış 10 etkinlik, semtler ve kampanyalar kaldırıldı. Kaynaklar:
 *   GET  /api/categories                    kategori çubuğu
 *   GET  /api/search                        yaklaşan etkinlikler + doğal dil araması (İrem)
 *   GET  /api/recommendations               "Neden öneriyoruz?" gerekçesi + "Önerilen" sırası (Seray)
 *   GET  /api/events/{id}                   detay penceresinde açıklama, adres, bilet linki (Elifnaz)
 *   GET/POST/DELETE /api/users/me/favorites "Kaydedilenler" (giriş gerekir)
 *   POST /api/interactions                  giriş varsa tıklama sinyali (öneri motoru)
 * İlçe: mekân koordinatından js/ankara-districts.js poligonlarıyla bulunur.
 * Fırsatlar: backend'de indirim verisi olmadığı için fiyat ve tarihten hesaplanır.
 *
 * Güvenlik: dış kaynaktan gelen metinler DOM'a textContent ile, Leaflet ikonlarına esc() ile girer.
 */
(function () {
  "use strict";

  // ---------- sabitler ----------
  const CATEGORY_COLOR_VARS = { konser: "--c-konser", tiyatro: "--c-tiyatro", sinema: "--c-sinema", bale: "--c-bale", sergi: "--c-sergi" };
  const DATE_PRESETS = [
    { id: "all", name: "Tüm tarihler" },
    { id: "today", name: "Bugün" },
    { id: "tomorrow", name: "Yarın" },
    { id: "weekend", name: "Bu hafta sonu" },
    { id: "week", name: "Bu hafta" },
    { id: "month", name: "Bu ay" },
  ];
  const CHEAP_LIMIT = 150; // "Bütçe dostu" fırsatının üst fiyatı (₺)
  const EVENTS_PAGE_SIZE = 12; // ızgarada ilk açılışta ve her "Daha fazla göster"de eklenen kart sayısı
  const DEALS = [
    {
      id: "free", theme: "t-sage", tag: "Ücretsiz", title: "Masrafsız Ankara",
      text: "Bilet ücreti olmayan sergi, gösterim ve konserler.",
      test: (e) => !e.sold_out && e.price !== null && e.price !== undefined && Number(e.price) === 0,
    },
    {
      id: "cheap", theme: "t-terracotta", tag: `${CHEAP_LIMIT} ₺ ve altı`, title: "Bütçe dostu sahne",
      text: `Bileti ${CHEAP_LIMIT} ₺'yi geçmeyen konser, tiyatro ve bale seçkisi.`,
      test: (e) => e.price != null && Number(e.price) > 0 && Number(e.price) <= CHEAP_LIMIT,
    },
    {
      id: "weekend", theme: "t-ochre", tag: "Bu hafta sonu", title: "Hafta sonu rotası",
      text: "Cumartesi ve pazar günü Ankara'da olan bütün etkinlikler.",
      test: (e) => inRange(e, rangeFor("weekend")),
    },
  ];
  const MONTHS = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
  const DAYS = ["Paz", "Pzt", "Sal", "Çar", "Per", "Cum", "Cmt"];

  // ---------- yardımcılar ----------
  const $ = (id) => document.getElementById(id);
  const cssVar = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const colorFor = (n) => cssVar(CATEGORY_COLOR_VARS[n] || "--c-default");
  const titleCase = (s) => (s ? s.charAt(0).toLocaleUpperCase("tr-TR") + s.slice(1) : "");
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  }
  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function icon(name, extra) {
    const s = el("span", "ic" + (extra ? " " + extra : ""));
    s.innerHTML = RotaIcons.svg(name); // ikon adları sabit listeden
    return s;
  }
  function formatPrice(p, soldOut) {
    if (soldOut) return "Tükendi";
    if (p === null || p === undefined) return "Fiyat yok";
    return Number(p) === 0 ? "Ücretsiz" : `₺${Math.round(Number(p))}`;
  }
  const startOfDay = (d) => { const x = new Date(d); x.setHours(0, 0, 0, 0); return x; };
  const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
  const timeOf = (d) => d.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
  function dateLabel(iso) {
    const d = new Date(iso);
    const diff = Math.round((startOfDay(d) - startOfDay(new Date())) / 86400000);
    const day = diff === 0 ? "Bugün" : diff === 1 ? "Yarın" : `${DAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]}`;
    return `${day} • ${timeOf(d)}`;
  }
  function rangeFor(id) {
    const today = startOfDay(new Date());
    if (id === "today") return [today, addDays(today, 1)];
    if (id === "tomorrow") return [addDays(today, 1), addDays(today, 2)];
    if (id === "weekend") {
      const dow = today.getDay();
      const sat = dow === 0 ? addDays(today, -1) : addDays(today, 6 - dow);
      return [dow === 0 ? today : sat, addDays(sat, 2)];
    }
    if (id === "week") { const dow = today.getDay(); return [today, addDays(today, dow === 0 ? 1 : 8 - dow)]; }
    if (id === "month") return [today, new Date(today.getFullYear(), today.getMonth() + 1, 1)];
    return null;
  }
  function inRange(e, r) {
    if (!r) return true;
    const d = new Date(e.start_date);
    return d >= r[0] && d < r[1];
  }

  // ilçe bulma
  function inRing(x, y, ring) {
    let inside = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const xi = ring[i][0], yi = ring[i][1], xj = ring[j][0], yj = ring[j][1];
      if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
    }
    return inside;
  }
  const DISTRICTS = (window.ANKARA_DISTRICTS && window.ANKARA_DISTRICTS.features) || [];
  const districtName = {};
  DISTRICTS.forEach((f) => (districtName[f.properties.id] = f.properties.name));
  function districtOf(v) {
    if (!v || v.latitude == null || v.longitude == null) return null;
    const f = DISTRICTS.find((x) => {
      const polys = x.geometry.type === "Polygon" ? [x.geometry.coordinates] : x.geometry.coordinates;
      return polys.some((p) => inRing(v.longitude, v.latitude, p[0]));
    });
    return f ? f.properties.id : null;
  }

  // ---------- durum ----------
  const user = Api.currentUser();
  const state = {
    categories: [],
    events: [],
    recs: {},
    recOrder: [],
    searchIds: null,
    parsed: null,
    categoryId: null,
    district: "",
    dateId: "all",
    deal: null,
    sort: "recommended",
    forYou: false, // "Senin için" görünümü: yalnız öneri motorunun seçtikleri, öneri sırasıyla
    eventsPage: 0,
    savedIds: new Set(),
    mapVenueId: null,
    detailCache: {},
  };

  function filtered(except) {
    const r = except === "date" ? null : rangeFor(state.dateId);
    const deal = except === "deal" ? null : DEALS.find((d) => d.id === state.deal);
    return state.events.filter((e) => {
      if (state.forYou && !state.recs[e.id]) return false;
      if (state.searchIds && !state.searchIds.has(e.id)) return false;
      if (except !== "category" && state.categoryId !== null && e.category.id !== state.categoryId) return false;
      if (except !== "district" && state.district && e._district !== state.district) return false;
      if (r && !inRange(e, r)) return false;
      if (deal && !deal.test(e)) return false;
      return true;
    });
  }

  const shuffleKeys = new Map();
  function shuffleKey(id) {
    if (!shuffleKeys.has(id)) shuffleKeys.set(id, Math.random());
    return shuffleKeys.get(id);
  }

  function sorted(list) {
    const byDate = (a, b) => new Date(a.start_date) - new Date(b.start_date);
    const copy = list.slice();
    if (state.sort === "date" && !state.forYou) return copy.sort(byDate);
    if (state.sort === "price" && !state.forYou) return copy.sort((a, b) => (a.price ?? Infinity) - (b.price ?? Infinity) || byDate(a, b));
    if (!state.forYou && state.searchIds !== null) {
      const searchRank = new Map(
        Array.from(state.searchIds, (id, index) => [id, index])
      );
      return copy.sort((a, b) =>
        (searchRank.get(a.id) ?? Infinity) -
        (searchRank.get(b.id) ?? Infinity)
      );
    }
    if (!state.forYou) {
      // "Tüm etkinlikler": tercihe göre değil karışık sırada, "Senin için"den ayrışsın.
      // Sıra sayfa açılışında bir kez belirlenir, filtre değiştirince kartlar yer değiştirmez.
      return copy.sort((a, b) => shuffleKey(a.id) - shuffleKey(b.id));
    }
    const rank = (e) => (state.recs[e.id] ? state.recOrder.indexOf(e.id) : 10000);
    return copy.sort((a, b) => rank(a) - rank(b) || byDate(a, b));
  }

  // ---------- toast ----------
  let toastTimer;
  function toast(msg, isError) {
    const t = $("toast");
    t.textContent = msg;
    t.classList.toggle("error", !!isError);
    t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove("show"), 2600);
  }

  // ---------- açılış animasyonu ----------
  // Ankara'yı simgeleyen tek parça bir sahne (Anıtkabir, Atakule, Kocatepe
  // Camii, bir çeşme/köşk + turuncu/yeşil sıçrama lekeleri) kayarak ortaya
  // çıkıyor, sonra tüm katman yavaşça bulanıklaşıp şeffaflaşarak ana sayfayı
  // açığa çıkarıyor. Oturum başına bir kez (index.html'deki senkron script
  // zaten tekrar oynamasını engelliyor); "prefers-reduced-motion" açıksa veya
  // kullanıcı herhangi bir yere tıklarsa/tuşa basarsa hemen biter.
  function initIntro() {
    const overlay = $("introOverlay");
    if (!overlay || overlay.hidden) return;

    const finish = () => {
      try { sessionStorage.setItem("introShown", "1"); } catch (err) { /* gizli mod vb. */ }
      overlay.classList.add("intro-overlay--done");
      setTimeout(() => { overlay.hidden = true; }, 1300);
    };

    const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduceMotion) {
      finish();
      return;
    }

    overlay.classList.add("intro-overlay--play");
    let done = false;
    const trigger = () => { if (!done) { done = true; finish(); } };
    $("introSkipBtn").addEventListener("click", trigger);
    overlay.addEventListener("click", trigger);
    window.addEventListener("keydown", trigger, { once: true });
    setTimeout(trigger, 4700);
  }

  // ---------- hero arama ----------
  function fillSelects() {
    const ds = $("dateSelect");
    ds.textContent = "";
    DATE_PRESETS.forEach((p) => {
      const o = el("option", null, p.name);
      o.value = p.id;
      ds.appendChild(o);
    });
    ds.value = state.dateId;

    // sadece etkinliği olan ilçeler, çoktan aza
    const counts = {};
    state.events.forEach((e) => e._district && (counts[e._district] = (counts[e._district] || 0) + 1));
    const sel = $("districtSelect");
    sel.textContent = "";
    const all = el("option", null, "Tüm ilçeler");
    all.value = "";
    sel.appendChild(all);
    Object.keys(counts)
      .sort((a, b) => counts[b] - counts[a])
      .forEach((id) => {
        const o = el("option", null, `${districtName[id]} (${counts[id]})`);
        o.value = id;
        sel.appendChild(o);
      });
    sel.value = state.district;
  }

  $("heroSearchForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    state.district = $("districtSelect").value;
    state.dateId = $("dateSelect").value;
    await runSearch($("keywordInput").value.trim());
    renderAll();
    $("eventsSection").scrollIntoView({ behavior: "smooth" });
  });
  $("districtSelect").addEventListener("change", (e) => { state.district = e.target.value; renderAll(); });
  $("dateSelect").addEventListener("change", (e) => { state.dateId = e.target.value; renderAll(); });


  let searchRequestId = 0;

  async function runSearch(q) {
    const requestId = ++searchRequestId;

    if (!q) {
      state.searchIds = null;
      state.parsed = null;
      renderParsed();
      return;
    }

    try {
      const limit = 100;
      const ids = new Set();

      const fetchPage = (page) => Api.get(
        "/search?" + new URLSearchParams({
          q: q,
          active_only: "true",
          limit: String(limit),
          page: String(page)
        })
      );

      const first = await fetchPage(1);

      if (requestId !== searchRequestId) return;

      first.data.forEach((e) => ids.add(e.id));

      const totalPages = Math.ceil(first.meta.total / limit);

      for (let page = 2; page <= totalPages; page++) {
        const res = await fetchPage(page);

        if (requestId !== searchRequestId) return;

        res.data.forEach((e) => ids.add(e.id));
      }

      state.searchIds = ids;
      state.parsed = first.meta.parsed_filters;

    } catch (err) {
      if (requestId !== searchRequestId) return;

      state.searchIds = null;
      state.parsed = null;

      toast(err.message || "Arama yapılamadı", true);
    }

    renderParsed();
  }


  function renderParsed() {
    const box = $("parsedHint");
    box.textContent = "";
    const p = state.parsed;
    if (!p || !state.searchIds) { box.hidden = true; return; }
    const parts = [];
    if (p.category_id != null) {
      const c = state.categories.find((x) => x.id === p.category_id);
      if (c) parts.push(titleCase(c.name));
    }
    if (p.date_from || p.date_to) {
      const fmt = (d) => `${d.getDate()} ${MONTHS[d.getMonth()]}`;
      const f = p.date_from ? new Date(p.date_from) : null;
      const t = p.date_to ? new Date(p.date_to) : null;
      parts.push(f && t ? (fmt(f) === fmt(t) ? fmt(f) : `${fmt(f)}–${fmt(t)}`) : f ? `${fmt(f)} sonrası` : `${fmt(t)} öncesi`);
    }
    if (p.price_max != null) parts.push(Number(p.price_max) === 0 ? "ücretsiz" : `en çok ₺${Math.round(p.price_max)}`);
    if (p.district) parts.push(p.district);
    if (p.weekdays_only) parts.push("hafta içi");
    if (p.time_of_day) parts.push(p.time_of_day);
    if (p.keywords) parts.push(`"${p.keywords}"`);
    box.append("Aramandan anlaşılan: ", el("b", null, parts.length ? parts.join(" · ") : "serbest metin"), ` → ${state.searchIds.size} sonuç `);
    const clear = el("button", "chip", "Aramayı temizle");
    clear.type = "button";
    clear.onclick = () => { $("keywordInput").value = ""; runSearch("").then(renderAll); };
    box.appendChild(clear);
    box.hidden = false;
  }

  // ---------- fırsatlar ----------
  function renderDeals() {
    const grid = $("dealsGrid");
    grid.textContent = "";
    const base = filtered("deal");
    DEALS.forEach((d) => {
      const n = base.filter(d.test).length;
      const b = el("button", "deal " + d.theme);
      b.type = "button";
      b.setAttribute("aria-pressed", state.deal === d.id);
      const top = el("div");
      const row = el("div", "deal-top");
      const arrow = el("span", "deal-arrow");
      arrow.appendChild(icon("arrow-up-right"));
      row.append(el("span", "deal-tag", d.tag), arrow);
      top.append(row, el("h3", null, d.title), el("p", null, d.text));
      const foot = el("div", "deal-foot");
      foot.append(el("span", null, state.deal === d.id ? "Filtre açık" : "Seçkiyi göster"), el("span", "n", `${n} etkinlik`));
      b.append(top, foot);
      b.onclick = () => {
        state.deal = state.deal === d.id ? null : d.id;
        renderAll();
        if (state.deal) $("eventsSection").scrollIntoView({ behavior: "smooth" });
      };
      grid.appendChild(b);
    });
    grid.appendChild(placesCard());
    $("clearDealBtn").hidden = !state.deal;
  }

  // Tarihi olmayan, sürekli gezilebilen yerler: filtre değil, haritadaki "Gezilecek yerler" katmanına bağlantı
  function placesCard() {
    const a = el("a", "deal t-gold");
    a.href = "search/map.html?katman=yerler";
    const top = el("div");
    const row = el("div", "deal-top");
    const mark = el("span", "deal-arrow");
    mark.appendChild(icon("landmark"));
    row.append(el("span", "deal-tag", "Sürekli"), mark);
    top.append(row, el("h3", null, "Ankara klasikleri"), el("p", null, "Anıtkabir, Ankara Kalesi, Hamamönü ve şehrin tarihe bağlı olmayan diğer durakları."));
    const foot = el("div", "deal-foot");
    foot.append(el("span", null, "Haritada gör"), el("span", "n", `${window.AnkaraPlaces.length} yer`));
    a.append(top, foot);
    return a;
  }
  $("clearDealBtn").onclick = () => { state.deal = null; renderAll(); };

  // ---------- kategori çubuğu ----------
  function renderCategoryBar() {
    const bar = $("categoryBar");
    bar.textContent = "";
    const base = filtered("category");
    const mk = (label, id, color) => {
      const b = el("button", "chip");
      b.type = "button";
      b.setAttribute("aria-pressed", state.categoryId === id);
      if (color) { const d = el("span", "dot"); d.style.background = color; b.appendChild(d); }
      const n = id === null ? base.length : base.filter((e) => e.category.id === id).length;
      b.append(el("span", null, label), el("span", "n", String(n)));
      b.onclick = () => { state.categoryId = id; renderAll(); };
      return b;
    };
    bar.appendChild(mk("Tümü", null));
    state.categories.forEach((c) => bar.appendChild(mk(titleCase(c.name), c.id, colorFor(c.name))));
  }

  // ---------- kartlar ----------
  function media(e, cls) {
    const box = el("div", cls);
    const ph = () => {
      // Görsel yoksa baş harf yerine Angora simgesi (etkinlik detay sayfasıyla aynı)
      const d = el("div", "media-ph");
      const c = colorFor(e.category.name);
      d.style.background = `linear-gradient(135deg, ${c}, ${c}cc 60%, #18181b)`;
      const mark = el("img", "media-ph-mark");
      mark.src = "img/logo/angora-simge.svg";
      mark.alt = "";
      d.appendChild(mark);
      return d;
    };
    const img = window.EventImages.create(e.image_url, {
      onError: (failedImage) => {
        failedImage.replaceWith(ph());
      }
    });

    box.appendChild(img || ph());
    return box;
  }

  function heartButton(e, cls) {
    const b = el("button", cls);
    b.type = "button";
    b.setAttribute("aria-label", "Kaydet");
    b.setAttribute("aria-pressed", state.savedIds.has(e.id));
    b.appendChild(icon("heart"));
    b.onclick = (ev) => { ev.stopPropagation(); toggleSaved(e); };
    return b;
  }

  function isDealPrice(e) {
    return DEALS.slice(0, 2).some((d) => d.test(e));
  }

  function renderEvents() {
    const grid = $("eventsGrid");
    const moreBtn = $("eventsMoreBtn");
    const pageInfo = $("eventsPageInfo");
    grid.textContent = "";
    const list = sorted(filtered());
    $("eventsCounter").textContent = `${list.length} etkinlik`;
    $("eventsTitle").textContent = state.forYou ? "Senin için önerilenler" : "Tüm etkinlikler";
    $("eventsSubtitle").textContent = state.forYou
      ? "Öneri motoru ilgi alanlarına, beğenilerine ve tıkladıklarına göre seçti. Her kartta nedenini görebilirsin."
      : state.searchIds !== null
        ? "Aramana uygun etkinlikler listeleniyor."
        : user
        ? "Ankara'daki yaklaşan etkinlikler karışık sırada. Sana özel olanlar için Senin için'e geç."
        : "Ankara'daki yaklaşan etkinlikler karışık sırada. Giriş yaparsan sana özel öneriler de görürsün.";
    $("modeAll").setAttribute("aria-pressed", String(!state.forYou));
    $("modeForYou").setAttribute("aria-pressed", String(state.forYou));
    $("editInterests").hidden = !(user && state.forYou);
    $("sortSelect").disabled = state.forYou; // öneriler kendi sırasıyla gelir
    $("sortSelect").options[0].textContent = state.forYou ? "Önerilen" : state.searchIds !== null ? "Alaka düzeyi" : "Karışık";
    if (state.forYou) $("sortSelect").value = "recommended";

    if (!list.length) {
      moreBtn.hidden = true;
      pageInfo.hidden = true;
      const empty = el("div", "empty");
      empty.append(
        el("h3", null, state.forYou && !Object.keys(state.recs).length ? "Henüz sana özel öneri yok" : state.events.length ? "Aramana uygun etkinlik bulunamadı" : "Henüz yaklaşan etkinlik yok"),
        el("p", null, state.events.length ? "Filtreleri gevşetmeyi ya da başka bir arama yapmayı dene." : "Backend açık mı? Demo veri için: python -m scripts.seed_demo")
      );
      if (state.events.length) {
        const b = el("button", "chip dark", "Bütün filtreleri sıfırla");
        b.type = "button";
        b.onclick = resetAll;
        empty.appendChild(b);
      }
      grid.appendChild(empty);
      return;
    }

    // Izgara: önce EVENTS_PAGE_SIZE kart, "Daha fazla göster" her basışta bir o kadar daha ekler.
    // state.eventsPage kaç kez "daha fazla"ya basıldığını tutar (filtre/sıralama değişince 0'a döner).
    const shown = Math.min(list.length, (state.eventsPage + 1) * EVENTS_PAGE_SIZE);
    const page = list.slice(0, shown);
    const left = list.length - shown;
    moreBtn.hidden = left <= 0;
    moreBtn.textContent = `Daha fazla göster (${left} etkinlik daha)`;
    pageInfo.hidden = list.length <= EVENTS_PAGE_SIZE;
    pageInfo.textContent = `${list.length} etkinliğin ${shown} tanesi gösteriliyor`;

    page.forEach((e) => {
      const card = el("article", "card");
      const m = media(e, "card-media");
      const cat = el("span", "media-cat");
      const dot = el("span", "dot");
      dot.style.background = colorFor(e.category.name);
      cat.append(dot, el("span", null, titleCase(e.category.name)));
      m.append(cat, heartButton(e, "heart-btn"), el("span", "media-price" + (isDealPrice(e) ? " deal-price" : ""), formatPrice(e.price, e.sold_out)));

      const body = el("div", "card-body");
      const top = el("div");
      const meta = el("div", "card-meta");
      meta.appendChild(el("span", "when", dateLabel(e.start_date)));
      if (e._district) meta.appendChild(el("span", "where", districtName[e._district]));
      const title = el("button", "card-title", e.title);
      title.type = "button";
      title.onclick = () => openModal(e);
      const venue = el("p", "card-venue");
      venue.append(icon("map-pin", "small muted"), el("span", null, e.venue ? e.venue.name : "Mekân belirtilmemiş"));
      const h3 = el("h3");
      h3.appendChild(title);
      top.append(meta, h3, venue);
      window.EventTags.append(top, e.tags);
      const rec = state.recs[e.id];
      if (rec) {
        const why = el("div", "why");
        why.append(el("span", "why-label", user ? "Neden öneriyoruz?" : "Neden öne çıkıyor?"), el("p", null, rec.reason));
        top.appendChild(why);
      }
      const actions = el("div", "card-actions");
      const detail = el("button", "btn btn-dark grow", "Detayları gör");
      detail.type = "button";
      detail.onclick = () => openModal(e);
      actions.appendChild(detail);
      if (e.venue && e.venue.latitude != null) {
        const onMap = el("button", "btn btn-light");
        onMap.type = "button";
        onMap.append(icon("map-pin", "small"), el("span", null, "Haritada gör"));
        onMap.onclick = () => focusOnMap(e);
        actions.appendChild(onMap);
      }
      body.append(top, actions);
      card.append(m, body);
      grid.appendChild(card);
    });
  }

  $("sortSelect").onchange = (e) => { state.sort = e.target.value; state.eventsPage = 0; renderEvents(); };
  function setForYou(on) {
    if (on && !user) {
      // giriş sonrası bu görünüme geri dön
      location.href = "user/login.html?next=" + encodeURIComponent(location.pathname + "?gorunum=senin-icin#eventsSection");
      return;
    }
    state.forYou = on;
    state.eventsPage = 0;
    const url = new URL(location.href);
    if (on) url.searchParams.set("gorunum", "senin-icin");
    else url.searchParams.delete("gorunum");
    history.replaceState(null, "", url);
    renderEvents();
  }
  $("modeAll").onclick = () => setForYou(false);
  $("modeForYou").onclick = () => setForYou(true);
  state.forYou = !!user && new URLSearchParams(location.search).get("gorunum") === "senin-icin";
  $("eventsMoreBtn").onclick = () => {
    const y = scrollY;
    state.eventsPage += 1;
    renderEvents();
    scrollTo(0, y); // yeni kartlar altta eklenir, sayfa yerinde kalır
  };

  function resetAll() {
    state.categoryId = null;
    state.district = "";
    state.dateId = "all";
    state.deal = null;
    state.searchIds = null;
    state.parsed = null;
    $("keywordInput").value = "";
    renderParsed();
    renderAll();
  }

  // ---------- harita ----------
  // Harita sayfasıyla (search/map.html) aynı görünüm: ortak altlık, ilçe yoğunluk renkleri,
  // mekân işaretleri ve kümeler search/map-shared.js (RotaMapKit) + map-shared.css'ten gelir.
  const Kit = window.RotaMapKit;
  const G = window.MapGeo;
  let map = null;
  let districtLayer = null;
  let hoverDistrict = null;
  const markerLayer = Kit.clusterGroup();
  const ANKARA_BOUNDS = L.geoJSON(window.ANKARA_DISTRICTS).getBounds();
  const showAnkara = (animate) =>
    animate ? map.flyToBounds(ANKARA_BOUNDS, { padding: [16, 16], duration: 0.8 }) : map.fitBounds(ANKARA_BOUNDS, { padding: [16, 16] });

  function districtCounts() {
    const counts = {};
    filtered("district").forEach((e) => e._district && (counts[e._district] = (counts[e._district] || 0) + 1));
    return counts;
  }

  function styleDistricts() {
    if (!districtLayer) return;
    const counts = districtCounts();
    const max = Object.values(counts).reduce((m, v) => Math.max(m, v), 0);
    districtLayer.eachLayer((layer) => {
      const id = layer.feature.properties.id;
      const sel = state.district === id;
      layer.setStyle(
        Kit.districtStyle(G.densityClass(counts[id] || 0, max), {
          fade: Kit.zoomFade(map), // harita sayfasındaki gibi yakınlaştıkça soluklaşsın
          selected: sel,
          dim: !!state.district && !sel,
          hover: hoverDistrict === id,
        })
      );
      if (sel) layer.bringToFront();
    });
  }

  function selectDistrict(id) {
    userMoved = true;
    state.district = id;
    $("districtSelect").value = id;
    renderAll();
    if (!map) return;
    const f = DISTRICTS.find((x) => x.properties.id === id);
    if (f) map.flyToBounds(L.geoJSON(f).getBounds(), { padding: [30, 30], maxZoom: 14, duration: 0.8 });
    else showAnkara(true);
  }

  let userMoved = false;

  function initMap() {
    map = L.map("homeMap", { zoomControl: false, scrollWheelZoom: false, minZoom: 7, maxZoom: 19, zoomSnap: 0 });
    Kit.smoothWheelZoom(map); // harita sayfasıyla aynı akıcı tekerlek/trackpad zoom'u (map-shared.js)
    map.createPane("districtPane").style.zIndex = 405;
    showAnkara(false);
    Kit.addBasemap(map);

    districtLayer = L.geoJSON(window.ANKARA_DISTRICTS, {
      pane: "districtPane",
      className: "area",
      style: () => ({}),
      onEachFeature: (f, layer) => {
        layer.bindTooltip(
          () => {
            const n = districtCounts()[f.properties.id] || 0;
            const box = el("div");
            box.append(el("b", null, f.properties.name), el("span", null, ` · ${n ? n + " etkinlik" : "etkinlik yok"}`));
            return box;
          },
          { sticky: true, direction: "top", className: "area-tip", offset: [0, -6] }
        );
        layer.on("click", (ev) => {
          L.DomEvent.stopPropagation(ev);
          selectDistrict(state.district === f.properties.id ? "" : f.properties.id);
        });
        layer.on("mouseover", () => {
          hoverDistrict = f.properties.id;
          styleDistricts();
        });
        layer.on("mouseout", () => {
          hoverDistrict = null;
          styleDistricts();
        });
      },
    }).addTo(map);
    // harita sayfasındaki gibi: il geneli görünümde yalnızca yoğunluk renkleri, yakınlaşınca mekânlar
    const syncMarkers = () => {
      const show = map.getZoom() >= Kit.MARKER_ZOOM;
      if (show && !map.hasLayer(markerLayer)) markerLayer.addTo(map);
      if (!show && map.hasLayer(markerLayer)) map.removeLayer(markerLayer);
    };
    map.on("zoomend", syncMarkers);
    let zoomStyleTimer;
    map.on("zoomend", () => {
      clearTimeout(zoomStyleTimer); // akıcı zoom'da her karede değil, durunca bir kez
      zoomStyleTimer = setTimeout(styleDistricts, 120); // renk yoğunluğu zoom'a bağlı
    });
    syncMarkers();

    // düzen oturunca (liste dolunca, pencere değişince) boyutu yeniden ölç; kullanıcı haritayı
    // henüz oynatmadıysa tüm Ankara'yı yeniden sığdır
    map.on("dragstart", () => (userMoved = true));
    if (window.ResizeObserver) {
      new ResizeObserver(() => {
        map.invalidateSize();
        if (!userMoved && !state.district && !state.mapVenueId) showAnkara(false);
      }).observe(map.getContainer());
    }

    // sayfa kaydırırken harita yakınlaşmasın; haritaya tıklayınca tekerlek açılır
    map.on("focus click", () => map.scrollWheelZoom.enable());
    map.getContainer().addEventListener("mouseleave", () => map.scrollWheelZoom.disable());
    map.on("zoomend", () => Kit.syncZoomClass(map));
    Kit.syncZoomClass(map);
    map.on("click", () => closePinCard());
    $("mapZoomIn").onclick = () => { userMoved = true; map.zoomIn(); };
    $("mapZoomOut").onclick = () => { userMoved = true; map.zoomOut(); };
    $("mapRecenter").onclick = () => { closePinCard(); showAnkara(true); };
  }

  function venuesOf(list) {
    const byVenue = {};
    list.forEach((e) => {
      if (e.venue && e.venue.latitude != null && e.venue.longitude != null) {
        (byVenue[e.venue.id] = byVenue[e.venue.id] || { venue: e.venue, district: e._district, events: [] }).events.push(e);
      }
    });
    return Object.values(byVenue).map((v) => {
      v.events.sort((a, b) => new Date(a.start_date) - new Date(b.start_date));
      return v;
    });
  }

  function renderMap() {
    if (!map) return;
    const venues = venuesOf(filtered());
    $("mapCountBadge").textContent = `${venues.length} mekân gösteriliyor`;
    styleDistricts();
    markerLayer.clearLayers();
    const markers = venues.map((v) => {
      const main = v.events[0];
      const n = v.events.length;
      const m = Kit.venueMarker(v.venue, {
        color: colorFor(main.category.name),
        count: n,
        active: v.venue.id === state.mapVenueId,
        title: `${v.venue.name} · ${n} etkinlik`,
      });
      m.on("click", (ev) => {
        L.DomEvent.stopPropagation(ev);
        selectVenue(v, false);
      });
      return m;
    });
    if (markerLayer.addLayers) markerLayer.addLayers(markers);
    else markers.forEach((m) => markerLayer.addLayer(m));

    // sol liste
    const list = $("mapSidebarList");
    list.textContent = "";
    if (!venues.length) {
      list.appendChild(el("p", "modal-empty", "Bu filtrelerde haritada gösterilecek mekân yok."));
    }
    venues.forEach((v) => {
      const row = el("button", "venue-row" + (v.venue.id === state.mapVenueId ? " is-active" : ""));
      row.type = "button";
      const d = el("span", "dot");
      d.style.background = colorFor(v.events[0].category.name);
      const t = el("div", "venue-row-text");
      const sub = [v.district ? districtName[v.district] : null, `${v.events.length} etkinlik`, dateLabel(v.events[0].start_date)].filter(Boolean).join(" · ");
      t.append(el("p", "venue-row-title", v.venue.name), el("p", "venue-row-sub", sub));
      row.append(d, t);
      row.onclick = () => selectVenue(v, true);
      list.appendChild(row);
    });

    // seçili mekân filtre dışına çıktıysa kartı kapat
    if (state.mapVenueId && !venues.some((v) => v.venue.id === state.mapVenueId)) closePinCard(true);
  }

  function renderZones() {
    const row = $("zoneRow");
    row.textContent = "";
    const counts = {};
    filtered("district").forEach((e) => e._district && (counts[e._district] = (counts[e._district] || 0) + 1));
    const mk = (label, id) => {
      const b = el("button", "chip");
      b.type = "button";
      b.setAttribute("aria-pressed", state.district === id);
      b.textContent = label;
      b.onclick = () => selectDistrict(id);
      return b;
    };
    row.appendChild(mk("Tüm Ankara", ""));
    Object.keys(counts).sort((a, b) => counts[b] - counts[a]).slice(0, 6).forEach((id) => row.appendChild(mk(districtName[id], id)));
  }

  function selectVenue(v, fly) {
    userMoved = true;
    state.mapVenueId = v.venue.id;
    renderMap();
    if (fly) map.flyTo([v.venue.latitude, v.venue.longitude], Math.max(map.getZoom(), 15), { duration: 0.75 });
    // Mekân kartı: işaretteki sayı kadar etkinliğin hepsi aynı şekilde listelenir (rozetle aynı kaynak: v.events)
    const card = $("pinCard");
    card.textContent = "";
    const n = v.events.length;
    const head = el("div", "pin-card-head");
    const text = el("div");
    text.append(
      el("span", "meta", n > 1 ? `Bu mekânda ${n} etkinlik` : `${dateLabel(v.events[0].start_date)} · ${formatPrice(v.events[0].price, v.events[0].sold_out)}`),
      el("h4", null, v.venue.name),
      el("p", "sub", v.district ? districtName[v.district] : "")
    );
    const close = el("button", "round-btn");
    close.type = "button";
    close.setAttribute("aria-label", "Kapat");
    close.appendChild(icon("x"));
    close.onclick = () => closePinCard();
    head.append(text, close);

    const list = el("div", "pin-events");
    v.events.forEach((e) => {
      const row = el("button", "pin-event");
      row.type = "button";
      const dot = el("span", "dot");
      dot.style.background = colorFor(e.category.name);
      const t = el("span", "pin-event-text");
      t.append(el("span", "pin-event-title", e.title), el("span", "pin-event-sub", `${dateLabel(e.start_date)} · ${formatPrice(e.price, e.sold_out)}`));
      row.append(dot, t, icon("arrow-right", "small"));
      row.title = "Detayları gör";
      row.onclick = () => openModal(e);
      list.appendChild(row);
    });

    const btns = el("div", "btn-row");
    const dir = el("a", "btn btn-light grow");
    dir.href = `https://www.google.com/maps/dir/?api=1&destination=${v.venue.latitude},${v.venue.longitude}`;
    dir.target = "_blank";
    dir.rel = "noopener noreferrer";
    dir.append(icon("navigation", "small"), el("span", null, "Yol tarifi"));
    btns.append(dir);
    card.append(head, list, btns);
    card.hidden = false;
  }

  function closePinCard(silent) {
    state.mapVenueId = null;
    $("pinCard").hidden = true;
    if (!silent) renderMap();
  }

  function focusOnMap(e) {
    $("mapSection").scrollIntoView({ behavior: "smooth" });
    const v = venuesOf(filtered()).find((x) => x.venue.id === e.venue.id) || venuesOf([e])[0];
    if (v) setTimeout(() => selectVenue(v, true), 400);
  }

  // ---------- detay penceresi ----------
  const modal = $("eventModal");
  function openModal(e) {
    const box = $("eventModalBox");
    box.textContent = "";
    const hero = media(e, "m-hero");
    const close = el("button", "round-btn");
    close.type = "button";
    close.setAttribute("aria-label", "Kapat");
    close.appendChild(icon("x"));
    close.onclick = closeModal;
    const badges = el("div", "m-badges");
    badges.append(el("span", "l", titleCase(e.category.name)), el("span", "r", formatPrice(e.price, e.sold_out)));
    hero.append(close, badges);

    const body = el("div", "m-body");
    const head = el("div");
    head.append(
      el("p", "m-meta", [dateLabel(e.start_date), e._district ? districtName[e._district] : null].filter(Boolean).join(" • ")),
      el("h3", "m-title", e.title),
      el("p", "m-venue", e.venue ? e.venue.name : "Mekân belirtilmemiş")
    );
    body.appendChild(head);
    window.EventTags.append(head, e.tags);

    const seatPanel = window.EventSeats.create(e);
    body.appendChild(seatPanel);

    const rec = state.recs[e.id];
    if (rec) {
      const why = el("div", "m-why");
      why.append(el("span", "why-label", user ? "Neden öneriyoruz?" : "Neden öne çıkıyor?"), el("p", null, `“${rec.reason}”`));
      if (!user) {
        const note = el("p", "note");
        const a = el("a", null, "Giriş yap");
        a.href = "user/login.html?next=" + encodeURIComponent(location.pathname);
        note.append(a, ", ilgi alanlarına göre kişisel öneri al.");
        why.appendChild(note);
      }
      body.appendChild(why);
    }
    const desc = el("p", "m-desc loading", "Açıklama yükleniyor…");
    body.appendChild(desc);
    const addr = el("div", "m-addr");
    addr.append(icon("map-pin", "small"), el("span", null, (e.venue && (e.venue.address || e.venue.name)) || "Adres bilgisi yok"));
    body.appendChild(addr);

    const actions = el("div", "m-actions");
    const primary = el("a", "btn btn-dark tall grow");
    primary.href = "events/detail.html?id=" + encodeURIComponent(e.id);
    primary.append(el("span", null, "Etkinlik sayfası"), icon("arrow-up-right"));
    actions.appendChild(primary);
    if (e.venue && e.venue.latitude != null) {
      const onMap = el("button", "btn btn-soft tall");
      onMap.type = "button";
      onMap.append(icon("map", "small"), el("span", null, "Haritada gör"));
      onMap.onclick = () => { closeModal(); focusOnMap(e); };
      actions.appendChild(onMap);
    }
    actions.appendChild(heartButton(e, "btn tall square"));
    body.appendChild(actions);

    box.append(hero, body);
    modal.hidden = false;
    document.body.style.overflow = "hidden";
    track(e.id, "click");

    loadDetail(e).then((d) => {
      if (modal.hidden || !box.contains(head)) return;

      if (d) {
        const updatedSeats = window.EventSeats.create(d);
        const previousSeats = body.querySelector(".event-seats");

        if (previousSeats) {
          previousSeats.replaceWith(updatedSeats);
        }
      }
      if (d && Array.isArray(d.tags)) {
        const previousTags = head.querySelector(".event-tags");
        if (previousTags) previousTags.remove();
        window.EventTags.append(head, d.tags);
      }
      desc.classList.remove("loading");
      desc.textContent = d && d.description ? d.description : "Bu etkinlik için açıklama yok.";
      if (d && d.venue && d.venue.address) addr.lastChild.textContent = d.venue.address;
      if (d && d.source_url && /^https?:\/\//i.test(d.source_url)) {
        primary.href = d.source_url;
        primary.target = "_blank";
        primary.rel = "noopener noreferrer";
        primary.firstChild.textContent = "Bilet ve etkinlik sayfası";
        primary.onclick = () => track(e.id, "ticket_click");
      }
    });
  }
  async function loadDetail(e) {
    if (state.detailCache[e.id]) return state.detailCache[e.id];
    try {
      const d = (await Api.get(`/events/${e.id}`)).data;
      state.detailCache[e.id] = d;
      return d;
    } catch (err) {
      return null;
    }
  }
  function closeModal() {
    modal.hidden = true;
    document.body.style.overflow = "";
  }
  modal.addEventListener("click", (e) => { if (e.target === modal) closeModal(); });

  // ---------- kaydedilenler (favoriler) ----------
  async function loadSaved() {
    if (!user) return;
    try {
      const res = await Api.get("/users/me/favorites?limit=100");
      state.savedIds = new Set(res.data.map((e) => e.id));
      state.savedEvents = res.data;
    } catch (err) {
      state.savedIds = new Set();
    }
  }

  async function toggleSaved(e) {
    if (!user) {
      toast("Kaydetmek için giriş yapman gerekiyor");
      setTimeout(() => (location.href = "user/login.html?next=" + encodeURIComponent(location.pathname)), 1200);
      return;
    }
    const was = state.savedIds.has(e.id);
    try {
      if (was) await Api.del(`/users/me/favorites/${e.id}`);
      else await Api.post(`/users/me/favorites/${e.id}`);
    } catch (err) {
      toast(err.message || "Kaydedilemedi", true);
      return;
    }
    if (was) state.savedIds.delete(e.id);
    else state.savedIds.add(e.id);
    toast(was ? "Kaydedilenlerden çıkarıldı" : "Kaydedilenlere eklendi");
    // açık olan bütün kalp düğmelerini güncelle
    document.querySelectorAll(".heart-btn, .square").forEach((b) => b.setAttribute("aria-pressed", "false"));
    updateSavedBadge();
    renderEvents();
    const sq = document.querySelector("#eventModalBox .square");
    if (sq) sq.setAttribute("aria-pressed", state.savedIds.has(e.id));
    if (!$("savedModal").hidden) renderSavedList();
  }

  function updateSavedBadge() {
    const b = $("savedCountBadge");
    b.textContent = String(state.savedIds.size);
    b.hidden = !user || !state.savedIds.size;
  }

  async function renderSavedList() {
    const list = $("savedList");
    list.textContent = "";
    if (!user) {
      const p = el("p", "modal-empty");
      const a = el("a", null, "Giriş yap");
      a.href = "user/login.html?next=" + encodeURIComponent(location.pathname);
      p.append(a, ", beğendiğin etkinlikleri kaydet ve burada gör.");
      list.appendChild(p);
      return;
    }
    await loadSaved();
    updateSavedBadge();
    const evs = state.savedEvents || [];
    if (!evs.length) {
      list.appendChild(el("p", "modal-empty", "Henüz kaydettiğin etkinlik yok. Kartlardaki kalbe dokunarak ekleyebilirsin."));
      return;
    }
    evs.forEach((e) => {
      e._district = e._district || districtOf(e.venue);
      const row = el("div", "saved-row");
      const th = media(e, "thumb");
      const text = el("button", "text");
      text.type = "button";
      text.append(el("p", "t", e.title), el("p", "s", `${dateLabel(e.start_date)} · ${e.venue ? e.venue.name : ""}`));
      text.onclick = () => { $("savedModal").hidden = true; openModal(e); };
      row.append(th, text, heartButton(e, "round-btn heart-btn"));
      row.lastChild.style.position = "static";
      list.appendChild(row);
    });
  }

  $("openSavedBtn").onclick = () => { $("savedModal").hidden = false; renderSavedList(); };
  $("closeSavedBtn").onclick = () => ($("savedModal").hidden = true);
  $("savedModal").addEventListener("click", (e) => { if (e.target === $("savedModal")) $("savedModal").hidden = true; });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (!modal.hidden) closeModal();
    else if (!$("savedModal").hidden) $("savedModal").hidden = true;
  });

  function track(eventId, type) {
    if (!user) return;
    Api.post("/interactions", { event_id: eventId, type: type }).catch(() => {});
  }

  // ---------- genel ----------
  function renderAll() {
    state.eventsPage = 0;
    $("dateSelect").value = state.dateId;
    $("districtSelect").value = state.district;
    renderDeals();
    renderCategoryBar();
    renderEvents();
    renderZones();
    renderMap();
  }

  async function loadAllEvents() {
    const all = [];

    for (let page = 1; page <= 20; page++) {
      const res = await Api.get("/search?" + new URLSearchParams({
        active_only: "true",
        limit: "100",
        page: String(page)
      }));

      all.push(...res.data);

      if (all.length >= res.meta.total || !res.data.length) break;
    }

    all.forEach((e) => (e._district = districtOf(e.venue)));

    return all;
  }

  async function loadRecommendations() {
    try {
      const res = await Api.get("/recommendations?limit=50");
      res.data.forEach((r) => {
        state.recs[r.event.id] = { reason: r.reason, score: r.score };
        state.recOrder.push(r.event.id);
      });
    } catch (err) {
      /* öneri yoksa kartlar gerekçesiz görünür */
    }
  }

  (async function init() {
    initIntro();
    RotaIcons.render();
    const now = new Date();
    $("heroEyebrow").textContent = `Başkent kültür ve sahne seçkisi • ${now.toLocaleDateString("tr-TR", { month: "long", year: "numeric" })}`;
    fillSelects();
    try {
      initMap();
    } catch (err) {
      console.warn("Harita açılamadı:", err);
    }
    if (location.protocol === "file:") {
      toast("Sayfayı http://localhost üzerinden aç; file:// ile backend'e bağlanılamaz.", true);
    }
    $("eventsGrid").appendChild(AnkaraLoader.create("Etkinlikler yükleniyor…")); // renderAll temizler
    $("mapSidebarList").appendChild(AnkaraLoader.create("Mekânlar yükleniyor…", { small: true }));
    try {
      const [cats, events] = await Promise.all([Api.get("/categories"), loadAllEvents(), loadRecommendations(), loadSaved()]);
      state.categories = cats.data;
      state.events = events;
    } catch (err) {
      toast(err.message || "Etkinlikler yüklenemedi", true);
    }
    fillSelects();
    updateSavedBadge();
    renderAll();
    // "Senin için" bağlantılarıyla gelince (…#eventsSection) veri yüklendikten sonra bölüme in
    if (location.hash === "#eventsSection") $("eventsSection").scrollIntoView({ block: "start" });
  })();
})();
