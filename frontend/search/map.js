/* Harita görünümü (İrem + Seray).
 * İrem'in ilk harita sayfası (gerçek /api/search verisi, doğal dil arama, tarih filtreleri,
 * koyu altlık) ile Seray'ın "Rota Ankara" tasarımı birleştirildi; tek harita sayfası budur.
 *
 * Her şey backend'den gelir:
 *   GET /api/categories                kategori çubuğu
 *   GET /api/search                    etkinlikler (doğal dil araması dahil, İrem)
 *   GET /api/recommendations           "Neden öneriyoruz?" gerekçesi + alt şerit (Seray)
 *   GET /api/events/{id}               açıklama ve bilet bağlantısı (Elifnaz)
 *   GET /api/events/{id}/similar       benzer etkinlikler (İrem)
 *   POST /api/interactions             giriş yapılmışsa tıklama sinyali (öneri motoru için)
 *
 * Güvenlik: dış kaynaktan gelen metinler (başlık, mekân, açıklama...) hiçbir zaman
 * innerHTML ile basılmaz; DOM'a textContent ile, Leaflet ikonlarına esc() ile girer.
 */
(function () {
  "use strict";

  // ---------- sabitler ----------
  const CATEGORY_COLOR_VARS = {
    konser: "--c-konser",
    tiyatro: "--c-tiyatro",
    sinema: "--c-sinema",
    bale: "--c-bale",
    sergi: "--c-sergi",
  };
  const DATE_PRESETS = [
    { id: "all", name: "Tüm günler" },
    { id: "today", name: "Bugün" },
    { id: "tomorrow", name: "Yarın" },
    { id: "weekend", name: "Bu hafta sonu" },
    { id: "week", name: "Bu hafta" },
    { id: "month", name: "Bu ay" },
  ];
  const ANKARA_VIEW = { center: [39.925, 32.845], zoom: 12 };
  const LABEL_ZOOM = 13; // bunun altında pinler sadece nokta
  const MAH_ZOOM = 14; // bunun üstünde ilçe yerine mahalle sınırları
  const MONTHS = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
  const DAYS = ["Paz", "Pzt", "Sal", "Çar", "Per", "Cum", "Cmt"];

  // ---------- yardımcılar ----------
  const $ = (id) => document.getElementById(id);
  const cssVar = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const colorFor = (catName) => cssVar(CATEGORY_COLOR_VARS[catName] || "--c-default");
  const titleCase = (s) => (s ? s.charAt(0).toLocaleUpperCase("tr-TR") + s.slice(1) : "");

  // innerHTML'e girecek her dış metin buradan geçer
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    })[c]);
  }

  // Küçük DOM kurucu: el("p", "sinif", "metin") -> metin her zaman textContent
  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function icon(name, extra) {
    const s = el("span", "ic" + (extra ? " " + extra : ""));
    s.dataset.icon = name;
    s.innerHTML = RotaIcons.svg(name);
    return s;
  }

  function formatPrice(p) {
    if (p === null || p === undefined) return "Fiyat yok";
    return Number(p) === 0 ? "Ücretsiz" : `₺${Math.round(Number(p))}`;
  }
  function startOfDay(d) {
    const x = new Date(d);
    x.setHours(0, 0, 0, 0);
    return x;
  }
  function addDays(d, n) {
    const x = new Date(d);
    x.setDate(x.getDate() + n);
    return x;
  }
  function timeOf(d) {
    return d.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
  }
  // "Bugün • 20:00", "Yarın • 19:30", "Cmt 12 Ara • 20:00"
  function dateLabel(iso) {
    const d = new Date(iso);
    const diff = Math.round((startOfDay(d) - startOfDay(new Date())) / 86400000);
    const day = diff === 0 ? "Bugün" : diff === 1 ? "Yarın" : `${DAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]}`;
    return `${day} • ${timeOf(d)}`;
  }
  function relativeDay(iso) {
    const diff = Math.round((startOfDay(new Date(iso)) - startOfDay(new Date())) / 86400000);
    if (diff < 0) return "Geçti";
    if (diff === 0) return "Bugün";
    if (diff === 1) return "Yarın";
    return `${diff} gün sonra`;
  }

  // Tarih aralıkları etkinliğin kendi tarihinden hesaplanır (taslaktaki elle yazılmış "Bugün" etiketleri yerine)
  function rangeFor(id) {
    const now = new Date();
    const today = startOfDay(now);
    if (id === "today") return [today, addDays(today, 1)];
    if (id === "tomorrow") return [addDays(today, 1), addDays(today, 2)];
    if (id === "weekend") {
      const dow = today.getDay(); // 0 pazar, 6 cumartesi
      const sat = dow === 0 ? addDays(today, -1) : addDays(today, 6 - dow);
      return [dow === 0 ? today : sat, addDays(sat, 2)];
    }
    if (id === "week") {
      const dow = today.getDay();
      return [today, addDays(today, dow === 0 ? 1 : 8 - dow)]; // pazar gecesine kadar
    }
    if (id === "month") return [today, new Date(today.getFullYear(), today.getMonth() + 1, 1)];
    return null;
  }

  // ---------- ilçe bulma (mekân koordinatı -> ilçe poligonu) ----------
  function inRing(x, y, ring) {
    let inside = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const xi = ring[i][0], yi = ring[i][1], xj = ring[j][0], yj = ring[j][1];
      if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
    }
    return inside;
  }
  function inFeature(lng, lat, f) {
    const g = f.geometry;
    const polys = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
    return polys.some((p) => inRing(lng, lat, p[0]) && !p.slice(1).some((hole) => inRing(lng, lat, hole)));
  }
  const DISTRICTS = (window.ANKARA_DISTRICTS && window.ANKARA_DISTRICTS.features) || [];
  const districtById = {};
  DISTRICTS.forEach((f) => (districtById[f.properties.id] = f));
  function districtOf(venue) {
    if (!venue || venue.latitude == null || venue.longitude == null) return null;
    const f = DISTRICTS.find((x) => inFeature(venue.longitude, venue.latitude, x));
    return f ? f.properties.id : null;
  }

  // ---------- durum ----------
  const state = {
    categories: [],
    events: [], // yaklaşan bütün etkinlikler
    searchIds: null, // arama yapılmışsa eşleşen id'ler (Set)
    parsed: null,
    categoryId: null,
    dateId: "all",
    districtId: null,
    activeId: null,
    activeVenueId: null,
    relatedIds: new Set(),
    recs: {}, // eventId -> { reason, score }
    recOrder: [],
    detailCache: {},
    collapsed: false,
  };
  const user = Api.currentUser();

  // ---------- harita ----------
  const map = L.map("map", { zoomControl: false, minZoom: 8, maxZoom: 19 }).setView(ANKARA_VIEW.center, ANKARA_VIEW.zoom);
  const esri = (svc, opts) =>
    L.tileLayer(`https://server.arcgisonline.com/ArcGIS/rest/services/${svc}/MapServer/tile/{z}/{y}/{x}`, Object.assign({ maxZoom: 19 }, opts));
  const esriAttr = "Esri, HERE, Garmin, © OpenStreetMap katkıcıları";
  const bases = {
    // İrem'in koyu görünümü: Esri sokak haritasının renkleri ters çevrilir
    dark: esri("World_Street_Map", { className: "dark-tiles", attribution: esriAttr }),
    // Varsayılan görünüm: OpenFreeMap "liberty" vektör stili (Apple Haritalar'a yakın sade görünüm,
    // anahtar gerekmez). MapLibre yüklenemezse Esri sokak haritasına düşer.
    light: L.maplibreGL
      ? L.maplibreGL({
          style: "https://tiles.openfreemap.org/styles/liberty",
          attribution: '<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a> © OpenStreetMap katkıcıları',
        })
      : esri("World_Street_Map", { attribution: esriAttr }),
    sat: L.layerGroup([
      esri("World_Imagery", { attribution: "Uydu: Esri, Maxar, Earthstar Geographics" }),
      esri("Reference/World_Boundaries_and_Places", { pane: "overlayPane" }),
    ]),
  };
  let currentBase = "light";
  bases.light.addTo(map);
  softenRoads(bases.light);

  // Liberty stilinde yollar sarı/turuncu ve çok belirgin. Apple Haritalar'daki gibi yolları beyaz,
  // kenar çizgilerini soluk gri yapar ve yol numarası tabelalarını (D140, O-20...) gizler.
  function softenRoads(layer) {
    if (!layer.getMaplibreMap) return; // Esri yedeğine düşüldüyse yapılacak bir şey yok
    const gl = layer.getMaplibreMap();
    const apply = () => {
      (gl.getStyle().layers || []).forEach((ly) => {
        const id = ly.id;
        if (ly.type === "line" && /road|highway|bridge|tunnel/.test(id) && !/rail|path|track|ferry/.test(id)) {
          gl.setPaintProperty(id, "line-color", /casing/.test(id) ? "#DEDBD5" : "#FFFFFF");
        } else if (ly.type === "symbol" && /shield/.test(id)) {
          gl.setLayoutProperty(id, "visibility", "none");
        }
      });
    };
    if (gl.isStyleLoaded()) apply();
    else gl.once("load", apply);
  }
  map.getContainer().classList.add("base-light");

  function setBase(name) {
    if (name === currentBase) return;
    map.removeLayer(bases[currentBase]);
    bases[name].addTo(map);
    map.getContainer().classList.remove("base-" + currentBase);
    map.getContainer().classList.add("base-" + name);
    currentBase = name;
    document.querySelectorAll(".base-toggle button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.base === name));
    styleDistricts();
  }
  document.querySelectorAll(".base-toggle button").forEach((b) => (b.onclick = () => setBase(b.dataset.base)));

  // İlçe sınırları (gerçek sınırlar, js/ankara-districts.js)
  const districtLayer = L.geoJSON(window.ANKARA_DISTRICTS, {
    style: () => ({}),
    onEachFeature: (f, layer) => {
      layer.bindTooltip(f.properties.name, { sticky: true, direction: "top", className: "ev-tip" });
      layer.on("click", () => selectDistrict(f.properties.id));
      layer.on("mouseover", () => {
        if (map.getZoom() < MAH_ZOOM && state.districtId !== f.properties.id) layer.setStyle({ fillOpacity: 0.06 });
      });
      layer.on("mouseout", () => styleDistricts());
    },
  }).addTo(map);

  function styleDistricts() {
    const zoomedIn = map.getZoom() >= MAH_ZOOM;
    const line = currentBase === "sat" ? "#FFFFFF" : currentBase === "dark" ? "#F2B8A8" : "#C84B31";
    districtLayer.eachLayer((l) => {
      const sel = l.feature.properties.id === state.districtId;
      l.setStyle({
        color: line,
        weight: sel ? 2.5 : 1,
        opacity: zoomedIn ? 0 : sel ? 0.9 : 0.22,
        dashArray: null,
        fillColor: "#C84B31",
        fillOpacity: sel && !zoomedIn ? 0.05 : 0,
      });
      if (l._path) l._path.style.pointerEvents = zoomedIn ? "none" : "";
    });
  }

  // Mahalle sınırları: zoom 14+ olunca OpenStreetMap'ten (Overpass API) canlı çekilir (prototipten)
  const mahLayer = L.layerGroup();
  const seenRel = new Set();
  const loadedBoxes = [];
  let mahLoading = false;
  const OVERPASS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
  ];
  const shortName = (n) => (n || "").replace(/\s+Mahallesi$/i, " Mh.");
  async function loadMahalleBounds() {
    if (mahLoading || map.getZoom() < MAH_ZOOM) return;
    const view = map.getBounds();
    if (loadedBoxes.some((b) => b.contains(view))) return;
    const box = view.pad(0.3);
    const q = `[out:json][timeout:25];rel["boundary"="administrative"]["admin_level"~"^(8|9|10)$"]["name"](${box.getSouth()},${box.getWest()},${box.getNorth()},${box.getEast()});out geom;`;
    mahLoading = true;
    setStatus("Mahalle sınırları yükleniyor…");
    for (const url of OVERPASS) {
      try {
        const ctrl = new AbortController();
        const timer = setTimeout(() => ctrl.abort(), 20000);
        const r = await fetch(url, {
          method: "POST",
          body: "data=" + encodeURIComponent(q),
          headers: { "Content-Type": "application/x-www-form-urlencoded" },
          signal: ctrl.signal,
        });
        clearTimeout(timer);
        if (!r.ok) throw new Error(String(r.status));
        const j = await r.json();
        j.elements.forEach((rel) => {
          if (seenRel.has(rel.id) || !rel.members) return;
          seenRel.add(rel.id);
          const lines = rel.members
            .filter((m) => m.type === "way" && m.geometry && m.role !== "inner")
            .map((m) => m.geometry.map((p) => [p.lat, p.lon]));
          if (!lines.length) return;
          const pl = L.polyline(lines, { color: "#B45309", weight: 1.2, opacity: 0.7, interactive: false }).addTo(mahLayer);
          const c = rel.bounds
            ? [(rel.bounds.minlat + rel.bounds.maxlat) / 2, (rel.bounds.minlon + rel.bounds.maxlon) / 2]
            : pl.getBounds().getCenter();
          // setContent'e string yerine element veriyoruz: mahalle adı dış veri
          L.tooltip({ permanent: true, direction: "center", className: "mah-label", interactive: false })
            .setLatLng(c)
            .setContent(el("span", null, shortName(rel.tags && rel.tags.name)))
            .addTo(mahLayer);
        });
        loadedBoxes.push(box);
        setStatus("");
        mahLoading = false;
        return;
      } catch (err) {
        /* sıradaki sunucuyu dene */
      }
    }
    mahLoading = false;
    setStatus("Mahalle sınırları alınamadı, biraz sonra tekrar dene", true, 4000);
  }

  function syncZoom() {
    const z = map.getZoom();
    map.getContainer().classList.toggle("z-low", z < LABEL_ZOOM);
    styleDistricts();
    if (z >= MAH_ZOOM) {
      if (!map.hasLayer(mahLayer)) mahLayer.addTo(map);
      loadMahalleBounds();
    } else {
      map.removeLayer(mahLayer);
    }
  }
  map.on("zoomend", syncZoom);
  map.on("moveend", () => {
    if (map.getZoom() >= MAH_ZOOM) loadMahalleBounds();
  });

  // ---------- durum mesajı ----------
  let statusTimer;
  let loadError = false; // etkinlikler yüklenemediyse bu mesaj ekranda kalır
  function setStatus(text, isError, hideAfter) {
    const s = $("mapStatus");
    if (loadError && !s.hidden && s.classList.contains("error")) return;
    clearTimeout(statusTimer);
    s.textContent = text || "";
    s.hidden = !text;
    s.classList.toggle("error", !!isError);
    if (text && hideAfter) statusTimer = setTimeout(() => (s.hidden = true), hideAfter);
  }

  // ---------- filtreleme ----------
  // except: sayıları hesaplarken o filtreyi yok say (ör. kategori çubuğundaki sayılar)
  function filtered(except) {
    const range = except === "date" ? null : rangeFor(state.dateId);
    return state.events.filter((e) => {
      if (state.searchIds && !state.searchIds.has(e.id)) return false;
      if (except !== "category" && state.categoryId !== null && e.category.id !== state.categoryId) return false;
      if (except !== "district" && state.districtId && e._district !== state.districtId) return false;
      if (range) {
        const d = new Date(e.start_date);
        if (d < range[0] || d >= range[1]) return false;
      }
      return true;
    });
  }

  // ---------- pinler ----------
  const pinLayer = L.layerGroup().addTo(map);
  function renderPins() {
    pinLayer.clearLayers();
    const byVenue = {};
    filtered().forEach((e) => {
      if (e.venue && e.venue.latitude != null && e.venue.longitude != null) {
        (byVenue[e.venue.id] = byVenue[e.venue.id] || []).push(e);
      }
    });
    Object.values(byVenue).forEach((evs) => {
      const main = evs[0];
      const isActive = evs.some((e) => e.id === state.activeId) || main.venue.id === state.activeVenueId;
      const isRelated = !isActive && evs.some((e) => state.relatedIds.has(e.id));
      const label = evs.length === 1 ? `${main.venue.name} • ${timeOf(new Date(main.start_date))}` : main.venue.name;
      const html =
        `<div class="pin-pill${isActive ? " is-active" : ""}${isRelated ? " is-related" : ""}">` +
        `<span class="pin-dot" style="background:${colorFor(main.category.name)}"></span>` +
        `<span class="pin-label">${esc(label)}</span>` +
        (evs.length > 1 ? `<span class="pin-count">${evs.length}</span>` : "") +
        `</div>`;
      const marker = L.marker([main.venue.latitude, main.venue.longitude], {
        icon: L.divIcon({ html, className: "pin-wrap", iconSize: [0, 0], iconAnchor: [0, 0] }),
        zIndexOffset: isActive ? 1000 : isRelated ? 500 : 100,
        keyboard: true,
        title: main.venue.name,
      });
      marker.on("click", (ev) => {
        L.DomEvent.stopPropagation(ev);
        if (evs.length === 1) selectEvent(main.id, true);
        else openVenue(main.venue, evs);
      });
      marker.addTo(pinLayer);
    });
  }

  // ---------- kategori çubuğu ----------
  function renderCategoryBar() {
    const bar = $("categoryBar");
    bar.textContent = "";
    const base = filtered("category");
    const mk = (label, id, color) => {
      const b = el("button", "cat-btn");
      b.setAttribute("aria-pressed", state.categoryId === id);
      if (color) {
        const d = el("span", "dot");
        d.style.background = color;
        b.appendChild(d);
      }
      b.appendChild(el("span", null, label));
      const n = id === null ? base.length : base.filter((e) => e.category.id === id).length;
      b.appendChild(el("span", "count", String(n)));
      b.onclick = () => {
        state.categoryId = id;
        update();
      };
      return b;
    };
    bar.appendChild(mk("Tümü", null));
    state.categories.forEach((c) => bar.appendChild(mk(titleCase(c.name), c.id, colorFor(c.name))));
  }

  // ---------- tarih menüsü ----------
  const dateBtn = $("dateFilterBtn");
  const dateMenu = $("dateMenu");
  function renderDateMenu() {
    const base = filtered("date");
    dateMenu.textContent = "";
    DATE_PRESETS.forEach((p) => {
      const r = rangeFor(p.id);
      const n = r ? base.filter((e) => new Date(e.start_date) >= r[0] && new Date(e.start_date) < r[1]).length : base.length;
      const li = el("li");
      const b = el("button");
      b.setAttribute("role", "option");
      b.setAttribute("aria-selected", state.dateId === p.id);
      b.append(el("span", null, p.name), el("span", "count", String(n)));
      b.onclick = () => {
        state.dateId = p.id;
        closeDateMenu();
        update();
      };
      li.appendChild(b);
      dateMenu.appendChild(li);
    });
    $("dateFilterLabel").textContent = DATE_PRESETS.find((p) => p.id === state.dateId).name;
  }
  function openDateMenu() {
    renderDateMenu();
    const r = dateBtn.getBoundingClientRect();
    dateMenu.style.top = r.bottom + 6 + "px";
    dateMenu.style.left = Math.min(r.left, window.innerWidth - 216) + "px";
    dateMenu.hidden = false;
    dateBtn.setAttribute("aria-expanded", "true");
  }
  function closeDateMenu() {
    dateMenu.hidden = true;
    dateBtn.setAttribute("aria-expanded", "false");
  }
  dateBtn.onclick = (e) => {
    e.stopPropagation();
    dateMenu.hidden ? openDateMenu() : closeDateMenu();
  };
  document.addEventListener("click", (e) => {
    if (!dateMenu.hidden && !dateMenu.contains(e.target)) closeDateMenu();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (!dateMenu.hidden) closeDateMenu();
    else if (state.activeId || state.activeVenueId) closeDrawer();
  });

  // ---------- ilçe paneli ----------
  function renderDistricts() {
    const list = $("districtList");
    list.textContent = "";
    const base = filtered("district");
    const counts = {};
    base.forEach((e) => {
      if (e._district) counts[e._district] = (counts[e._district] || 0) + 1;
    });
    const mk = (label, id, n) => {
      const b = el("button", "district-btn");
      b.setAttribute("aria-pressed", state.districtId === id);
      b.append(el("span", null, label), el("span", "count", String(n)));
      b.onclick = () => selectDistrict(id);
      return b;
    };
    list.appendChild(mk("Tümü", null, base.length));
    const ids = Object.keys(counts).sort((a, b) => counts[b] - counts[a]);
    // seçili ilçe filtre yüzünden 0'a düşse de listede kalsın
    if (state.districtId && !counts[state.districtId]) ids.push(state.districtId);
    ids.forEach((id) => list.appendChild(mk(districtById[id].properties.name, id, counts[id] || 0)));
    if (!ids.length) list.appendChild(el("div", "district-empty", "Bu filtrede etkinlik yok"));
  }

  function selectDistrict(id) {
    state.districtId = state.districtId === id ? null : id;
    closeDrawer(true);
    if (state.districtId) {
      const layer = districtLayer.getLayers().find((l) => l.feature.properties.id === state.districtId);
      if (layer) map.flyToBounds(layer.getBounds(), { padding: [40, 40], maxZoom: 14, duration: 0.8 });
    } else {
      map.flyTo(ANKARA_VIEW.center, ANKARA_VIEW.zoom, { duration: 0.8 });
    }
    update();
  }

  // ---------- alt şerit ----------
  function renderStrip() {
    const strip = $("curatedStripContent");
    const list = filtered();
    $("visibleCountBadge").textContent = `• ${list.length} etkinlik haritada`;
    $("curatedTitle").textContent = user ? "Senin için" : "Öne çıkanlar";
    strip.textContent = "";
    if (!list.length) {
      strip.appendChild(
        el("div", "strip-empty", state.events.length ? "Bu filtrelere uyan etkinlik yok. Filtreleri gevşetmeyi dene." : "Gösterilecek etkinlik yok.")
      );
      return;
    }
    // Önce öneri motorunun sırası, sonra tarihe göre
    const rank = (e) => (state.recs[e.id] ? state.recOrder.indexOf(e.id) : 1000 + new Date(e.start_date).getTime() / 1e12);
    list
      .slice()
      .sort((a, b) => rank(a) - rank(b))
      .slice(0, 8)
      .forEach((e) => {
        const card = el("button", "card" + (e.id === state.activeId ? " is-active" : ""));
        card.appendChild(thumb(e));
        const t = el("div", "card-text");
        const meta = el("div", "card-meta");
        const d = el("span", "dot");
        d.style.background = colorFor(e.category.name);
        meta.append(d, el("span", null, dateLabel(e.start_date)));
        t.append(meta, el("p", "card-title", e.title), el("p", "card-sub", e.venue ? e.venue.name : "Mekân belirtilmemiş"));
        if (state.recs[e.id]) t.appendChild(el("p", "card-reason", state.recs[e.id].reason));
        card.appendChild(t);
        card.onclick = () => selectEvent(e.id, true);
        strip.appendChild(card);
      });
  }

  function thumb(e) {
    const box = el("div", "thumb");
    if (e.image_url) {
      const img = el("img");
      img.src = e.image_url;
      img.alt = "";
      img.onerror = () => img.remove();
      box.appendChild(img);
    } else {
      box.style.background = colorFor(e.category.name);
      box.textContent = titleCase(e.category.name).charAt(0);
    }
    return box;
  }

  $("toggleCuratedBtn").onclick = () => {
    state.collapsed = !state.collapsed;
    $("curatedBar").classList.toggle("collapsed", state.collapsed);
    $("toggleCuratedText").textContent = state.collapsed ? "Göster" : "Gizle";
    $("toggleCuratedBtn").setAttribute("aria-expanded", String(!state.collapsed));
    const ic = $("toggleCuratedIcon");
    ic.dataset.icon = state.collapsed ? "chevron-up" : "chevron-down";
    ic.innerHTML = RotaIcons.svg(ic.dataset.icon);
  };

  // ---------- detay paneli ----------
  const drawer = $("detailDrawer");
  const content = $("drawerContent");

  function closeButton() {
    const b = el("button", "hero-close");
    b.setAttribute("aria-label", "Kapat");
    b.appendChild(icon("x"));
    b.onclick = () => closeDrawer();
    return b;
  }

  function flyToVenue(v) {
    if (!v || v.latitude == null) return;
    const z = Math.max(map.getZoom(), 15);
    if (window.innerWidth >= 768) {
      // panel solda açıldığı için pini görünür alanın ortasına kaydır
      const p = map.project([v.latitude, v.longitude], z);
      p.x -= 190;
      map.flyTo(map.unproject(p, z), z, { duration: 0.75 });
    } else {
      map.flyTo([v.latitude - 0.003, v.longitude], z, { duration: 0.75 });
    }
  }

  function openVenue(venue, evs) {
    state.activeId = null;
    state.activeVenueId = venue.id;
    state.relatedIds = new Set();
    content.textContent = "";
    const head = el("div", "venue-head");
    const hText = el("div");
    const vl = el("div", "venue-line");
    vl.append(icon("map-pin", "small"), el("span", null, `${evs.length} etkinlik`));
    hText.append(vl, el("h2", "drawer-title", venue.name));
    if (venue.address) hText.appendChild(el("p", "muted-small", venue.address));
    head.append(hText, closeButton());
    const body = el("div", "drawer-body");
    evs
      .slice()
      .sort((a, b) => new Date(a.start_date) - new Date(b.start_date))
      .forEach((e) => body.appendChild(relItem(e, `${titleCase(e.category.name)} • ${dateLabel(e.start_date)}`)));
    content.append(head, body);
    drawer.classList.remove("drawer-closed");
    flyToVenue(venue);
    renderPins();
    renderStrip();
  }

  function relItem(e, sub) {
    const b = el("button", "rel-item");
    const t = el("div", "rel-text");
    t.append(el("p", "rel-title", e.title), el("p", "rel-sub", sub));
    b.append(t, icon("arrow-right"));
    b.onclick = () => selectEvent(e.id, true);
    return b;
  }

  async function selectEvent(id, fly) {
    let e = state.events.find((x) => x.id === id);
    if (!e) {
      // benzer etkinlik filtre dışında olabilir: özet bilgisini benzerlik yanıtından aldık
      e = state.extra && state.extra[id];
      if (!e) return;
    }
    state.activeId = id;
    state.activeVenueId = null;
    state.relatedIds = new Set();
    renderDrawer(e);
    drawer.classList.remove("drawer-closed");
    if (fly) flyToVenue(e.venue);
    renderPins();
    renderStrip();
    track(id, "click");

    // açıklama + bilet linki (Elifnaz'ın detay ucu)
    loadDetail(e);
    // benzer etkinlikler (İrem'in benzerlik ucu)
    loadSimilar(e);
  }

  function renderDrawer(e) {
    content.textContent = "";
    const color = colorFor(e.category.name);

    // görsel
    const hero = el("div", "hero");
    if (e.image_url) {
      const img = el("img");
      img.src = e.image_url;
      img.alt = e.title;
      img.onerror = () => {
        img.remove();
        hero.prepend(placeholder());
      };
      hero.appendChild(img);
    } else {
      hero.appendChild(placeholder());
    }
    function placeholder() {
      const ph = el("div", "hero-ph", titleCase(e.category.name).charAt(0));
      ph.style.background = `linear-gradient(135deg, ${color}, ${color}cc 60%, #18181b)`;
      return ph;
    }
    hero.appendChild(closeButton());
    const badges = el("div", "hero-badges");
    badges.append(el("span", "badge light", titleCase(e.category.name)), el("span", "badge dark", formatPrice(e.price)));
    hero.appendChild(badges);

    const body = el("div", "drawer-body");

    // mekân + başlık
    const top = el("div");
    const vl = el("div", "venue-line");
    vl.append(icon("map-pin", "small"), el("span", null, e.venue ? e.venue.name : "Mekân belirtilmemiş"));
    top.append(vl, el("h2", "drawer-title", e.title));

    // tarih
    const when = el("div", "when");
    const wm = el("div", "when-main");
    wm.append(icon("clock"), el("span", null, dateLabel(e.start_date)));
    const districtName = e._district ? districtById[e._district].properties.name : null;
    when.append(wm, el("span", "when-side", [relativeDay(e.start_date), districtName].filter(Boolean).join(" · ")));

    body.append(top, when);

    // Neden öneriyoruz? -> öneri motorunun gerekçesi
    const rec = state.recs[e.id];
    if (rec) {
      const why = el("div", "why");
      const h = el("div", "why-head");
      h.append(icon("sparkles", "small"), el("span", null, user ? "Neden öneriyoruz?" : "Neden öne çıkıyor?"));
      why.append(h, el("p", null, rec.reason));
      if (!user) {
        const note = el("p", "why-note");
        const a = el("a", null, "Giriş yap");
        a.href = "../user/login.html?next=" + encodeURIComponent(location.pathname);
        note.append(a, " ilgi alanlarına göre kişisel öneri al.");
        why.appendChild(note);
      }
      body.appendChild(why);
    }

    const desc = el("p", "desc loading", "Açıklama yükleniyor…");
    desc.id = "drawerDesc";
    body.appendChild(desc);

    // butonlar
    const actions = el("div", "actions");
    const primary = el("a", "btn btn-dark");
    primary.id = "drawerPrimary";
    primary.href = "../events/detail.html?id=" + encodeURIComponent(e.id);
    primary.append(el("span", null, "Detay sayfası"), icon("arrow-up-right"));
    const dir = el("a", "btn btn-light");
    if (e.venue && e.venue.latitude != null) {
      dir.href = `https://www.google.com/maps/dir/?api=1&destination=${e.venue.latitude},${e.venue.longitude}`;
      dir.target = "_blank";
      dir.rel = "noopener noreferrer";
    } else {
      dir.setAttribute("aria-disabled", "true");
      dir.style.opacity = ".5";
    }
    dir.append(icon("navigation", "small"), el("span", null, "Yol tarifi"));
    actions.append(primary, dir);
    body.appendChild(actions);

    // benzer etkinlikler
    const rel = el("div", "related");
    const rh = el("div", "related-head");
    rh.append(el("span", null, "Benzer etkinlikler"), el("span", "accent", "Haritada işaretli"));
    const rl = el("div");
    rl.id = "relatedList";
    rl.appendChild(el("p", "muted-small", "Yükleniyor…"));
    rel.append(rh, rl);
    body.appendChild(rel);

    content.append(hero, body);
  }

  async function loadDetail(e) {
    let d = state.detailCache[e.id];
    if (!d) {
      try {
        d = (await Api.get(`/events/${e.id}`)).data;
        state.detailCache[e.id] = d;
      } catch (err) {
        d = null;
      }
    }
    if (state.activeId !== e.id) return; // kullanıcı bu arada başka etkinliğe geçti
    const desc = $("drawerDesc");
    if (desc) {
      desc.classList.remove("loading");
      desc.textContent = d && d.description ? d.description : "Bu etkinlik için açıklama yok.";
    }
    const primary = $("drawerPrimary");
    if (primary && d && d.source_url && /^https?:\/\//i.test(d.source_url)) {
      primary.href = d.source_url;
      primary.target = "_blank";
      primary.rel = "noopener noreferrer";
      primary.firstChild.textContent = "Detay ve bilet";
      primary.onclick = () => track(e.id, "ticket_click");
    }
  }

  async function loadSimilar(e) {
    let items = [];
    try {
      items = (await Api.get(`/events/${e.id}/similar?limit=4`)).data;
    } catch (err) {
      items = null;
    }
    if (state.activeId !== e.id) return;
    const rl = $("relatedList");
    if (!rl) return;
    rl.textContent = "";
    if (!items || !items.length) {
      rl.appendChild(el("p", "muted-small", items ? "Benzer etkinlik bulunamadı." : "Benzer etkinlikler alınamadı."));
      return;
    }
    state.extra = state.extra || {};
    items.forEach((it) => {
      const s = it.event;
      const known = state.events.find((x) => x.id === s.id);
      if (!known) {
        s._district = districtOf(s.venue);
        state.extra[s.id] = s;
      }
      state.relatedIds.add(s.id);
      rl.appendChild(relItem(s, `${s.venue ? s.venue.name + " • " : ""}${dateLabel(s.start_date)} · ${it.reason}`));
    });
    renderPins();
  }

  function closeDrawer(silent) {
    state.activeId = null;
    state.activeVenueId = null;
    state.relatedIds = new Set();
    drawer.classList.add("drawer-closed");
    if (!silent) {
      renderPins();
      renderStrip();
    }
  }

  map.on("click", () => {
    if (state.activeId || state.activeVenueId) closeDrawer();
  });

  // Öneri motoruna sinyal (sadece giriş yapılmışsa; hata önemli değil)
  function track(eventId, type) {
    if (!user) return;
    Api.post("/interactions", { event_id: eventId, type: type }).catch(() => {});
  }

  // ---------- arama (doğal dil, İrem'in /search ucu) ----------
  const searchInput = $("searchInput");
  const clearBtn = $("clearSearchBtn");
  let searchTimer;
  let searchSeq = 0;
  searchInput.addEventListener("input", () => {
    clearBtn.hidden = !searchInput.value;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(runSearch, 350);
  });
  clearBtn.onclick = () => {
    searchInput.value = "";
    clearBtn.hidden = true;
    runSearch();
    searchInput.focus();
  };

  async function runSearch() {
    const q = searchInput.value.trim();
    const seq = ++searchSeq;
    if (!q) {
      state.searchIds = null;
      state.parsed = null;
      renderParsed();
      update();
      return;
    }
    try {
      const res = await Api.get("/search?" + new URLSearchParams({ q: q, limit: "100" }));
      if (seq !== searchSeq) return; // daha yeni bir arama başladı
      state.searchIds = new Set(res.data.map((e) => e.id));
      // aramada bulunup ana listede olmayanlar (ör. geçmiş tarihli) haritaya eklenmez
      state.parsed = res.meta && res.meta.parsed_filters;
      renderParsed();
      closeDrawer(true);
      update();
    } catch (err) {
      setStatus(err.message || "Arama yapılamadı", true, 4000);
    }
  }

  // Sorgudan ne anlaşıldığını göster: "konser · 13–14 Ara · en çok ₺200"
  function renderParsed() {
    const box = $("parsedHint");
    const p = state.parsed;
    box.textContent = "";
    if (!p) {
      box.hidden = true;
      return;
    }
    const parts = [];
    if (p.category_id != null) {
      const c = state.categories.find((x) => x.id === p.category_id);
      if (c) parts.push(titleCase(c.name));
    }
    if (p.date_from || p.date_to) {
      const f = p.date_from ? new Date(p.date_from) : null;
      const t = p.date_to ? new Date(p.date_to) : null;
      const fmt = (d) => `${d.getDate()} ${MONTHS[d.getMonth()]}`;
      parts.push(f && t ? (fmt(f) === fmt(t) ? fmt(f) : `${fmt(f)}–${fmt(t)}`) : f ? `${fmt(f)} sonrası` : `${fmt(t)} öncesi`);
    }
    if (p.price_max != null) parts.push(Number(p.price_max) === 0 ? "ücretsiz" : `en çok ₺${Math.round(p.price_max)}`);
    if (p.price_min != null) parts.push(`en az ₺${Math.round(p.price_min)}`);
    if (p.keywords) parts.push(`"${p.keywords}"`);
    if (!parts.length) {
      box.hidden = true;
      return;
    }
    box.append("Anlaşılan: ", el("b", null, parts.join(" · ")), ` → ${state.searchIds.size} sonuç`);
    box.hidden = false;
  }

  // ---------- genel ----------
  function update() {
    renderCategoryBar();
    renderDistricts();
    renderPins();
    renderStrip();
    $("dateFilterLabel").textContent = DATE_PRESETS.find((p) => p.id === state.dateId).name;
    if (!dateMenu.hidden) renderDateMenu();
  }

  function resetView() {
    closeDrawer(true);
    state.districtId = null;
    map.flyTo(ANKARA_VIEW.center, ANKARA_VIEW.zoom, { duration: 0.8 });
    update();
  }
  $("resetMapBtn").onclick = resetView;
  $("recenterBtn").onclick = resetView;
  $("zoomInBtn").onclick = () => map.zoomIn();
  $("zoomOutBtn").onclick = () => map.zoomOut();

  // kullanıcı bağlantısı
  const userLink = $("userLink");
  if (user) {
    userLink.textContent = "Senin için";
    userLink.href = "../user/for-you.html";
  } else {
    userLink.href = "../user/login.html?next=" + encodeURIComponent(location.pathname);
  }

  // ---------- veri yükleme ----------
  async function loadAllEvents() {
    // Bugünden sonraki etkinlikler, sayfa sayfa (uç en fazla 100 döndürüyor)
    const from = startOfDay(new Date()).toISOString();
    const all = [];
    for (let page = 1; page <= 20; page++) {
      const res = await Api.get("/search?" + new URLSearchParams({ date_from: from, limit: "100", page: String(page) }));
      all.push(...res.data);
      if (all.length >= res.meta.total || !res.data.length) break;
    }
    all.forEach((e) => (e._district = districtOf(e.venue)));
    return all;
  }

  async function loadRecommendations() {
    try {
      const res = await Api.get("/recommendations?limit=50");
      state.recs = {};
      state.recOrder = [];
      res.data.forEach((r) => {
        state.recs[r.event.id] = { reason: r.reason, score: r.score };
        state.recOrder.push(r.event.id);
      });
    } catch (err) {
      // öneri alınamazsa harita yine çalışır, sadece gerekçe kutusu görünmez
      state.recs = {};
    }
  }

  (async function init() {
    RotaIcons.render();
    if (location.protocol === "file:") {
      // file:// ile açılınca tarayıcı backend isteklerini (CORS) engeller
      setStatus("Sayfayı http://localhost/... adresinden (XAMPP) veya Live Server ile aç; file:// ile backend'e bağlanılamaz.", true);
      loadError = true;
    }
    syncZoom();
    setStatus("Etkinlikler yükleniyor…");
    try {
      const [cats, events] = await Promise.all([Api.get("/categories"), loadAllEvents(), loadRecommendations()]);
      state.categories = cats.data;
      state.events = events;
      const noCoord = events.filter((e) => !e.venue || e.venue.latitude == null).length;
      if (!events.length) setStatus("Henüz yaklaşan etkinlik yok. Demo için: python -m scripts.seed_demo", false, 8000);
      else if (noCoord) setStatus(`${noCoord} etkinliğin mekân konumu olmadığı için haritada gösterilemiyor.`, false, 5000);
      else setStatus("");
    } catch (err) {
      if (!loadError) setStatus(err.message || "Etkinlikler yüklenemedi.", true);
      loadError = true;
    }
    update();
  })();
})();
