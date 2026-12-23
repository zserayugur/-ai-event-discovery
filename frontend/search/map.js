/* Rota Ankara keşif haritası (İrem + Seray).
 *
 * Sol panel: kategori / tarih / ek filtreler. Orta: Ankara'nın 25 ilçesi etkinlik yoğunluğuna göre
 * renkli; ilçe seçilince ya da yakınlaşınca mahalleler de yoğunluğa göre renklenir. Sağ panel: seçili
 * bölgenin (ilçe, mahalle ya da mekân) etkinlikleri. Aynı mekândaki etkinlikler tek işarette toplanır,
 * yakın mekânlar kümelenir (Leaflet.markercluster).
 *
 * Veri (hepsi mevcut uçlar, js/api.js üzerinden):
 *   GET /api/categories               kategori listesi
 *   GET /api/search                   bugünden sonraki etkinlikler (sayfalı) + doğal dil arama (İrem)
 *   GET /api/recommendations          "Önerilen" sıralaması ve "Neden öneriyoruz?" gerekçesi (Seray)
 *   GET /api/events/{id}              açıklama ve bilet bağlantısı (Elifnaz)
 *   GET /api/events/{id}/similar      benzer etkinlikler (İrem)
 *   POST /api/interactions            giriş yapılmışsa tıklama sinyali
 * Etkinlikler bir kez yüklenir; filtreler tarayıcıda uygulanır (her tıklamada istek atılmaz).
 *
 * İlçe: mekân koordinatı ilçe poligonunun içinde mi (js/ankara-districts.js); koordinat yoksa adresteki
 * ilçe adı. Mahalle: data/mahalleler/<ilce>.json (backend/scripts/build_neighborhoods.py üretir);
 * dosya yoksa o ilçe için OpenStreetMap Overpass'a bir kez istek atılır ve sonuç saklanır.
 * Koordinatı olmayan etkinlik haritaya konmaz, listede "Konum yok" diye görünür.
 * Gezilecek yerler (Anıtkabir, Kale...): js/ankara-places.js'ten gelen ayrı katman; etkinlik sayılmaz,
 * filtrelerden etkilenmez. map.html?katman=yerler bu yerlere odaklı açılır (ana sayfadaki kart).
 * Demo verisi (source = "demo") kartlarda ve işaretlerde "Demo" diye ayrılır.
 *
 * Güvenlik: dış kaynaktan gelen metinler (başlık, mekân, mahalle adı...) innerHTML'e girmez;
 * DOM'a textContent ile, Leaflet ikon HTML'ine esc() ile girer.
 */
(function () {
  "use strict";

  const G = window.MapGeo;
  const Kit = window.RotaMapKit; // ortak harita görünümü (map-shared.js)

  // ---------- sabitler ----------
  const CATEGORY_COLOR_VARS = { konser: "--c-konser", tiyatro: "--c-tiyatro", sinema: "--c-sinema", bale: "--c-bale", sergi: "--c-sergi" };
  const DATE_PRESETS = [
    { id: "all", name: "Tümü" },
    { id: "today", name: "Bugün" },
    { id: "tomorrow", name: "Yarın" },
    { id: "weekend", name: "Bu hafta sonu" },
    { id: "week", name: "Bu hafta" },
    { id: "month", name: "Bu ay" },
    { id: "custom", name: "Özel tarih" },
  ];
  const EXTRAS = [
    { id: "free", name: "Ücretsiz", sub: "Fiyatı 0 ₺ olanlar", icon: "gift" },
    { id: "popular", name: "Popüler", sub: "En yüksek izleyici puanlı", icon: "flame" },
    { id: "upcoming", name: "Yaklaşan", sub: "Önümüzdeki 72 saat içinde", icon: "hourglass" },
  ];
  const UPCOMING_MS = 72 * 3600 * 1000;
  const MAH_ZOOM = 13; // bu zoom ve üstünde görünen ilçelerin mahalleleri de çizilir
  const LABEL_ZOOM = 15; // mekân adları bu zoomdan sonra görünür
  const MARKER_ZOOM = 10; // il geneli görünümde sadece yoğunluk renkleri; mekânlar yakınlaşınca çıkar
  const MAH_LABEL_ZOOM = 14; // etkinliği olan mahallelerin adları bu zoomdan sonra yazılır
  const MONTHS = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
  const DAYS = ["Paz", "Pzt", "Sal", "Çar", "Per", "Cum", "Cmt"];
  const OVERPASS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
  ];
  const MAH_CACHE_PREFIX = "rota-mahalle-v1-";
  const MAH_CACHE_DAYS = 30;

  // ---------- yardımcılar ----------
  const $ = (id) => document.getElementById(id);
  const cssVar = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const catColor = (name) => cssVar(CATEGORY_COLOR_VARS[String(name || "").toLocaleLowerCase("tr-TR")] || "--c-default");
  const titleCase = (s) => (s ? s.charAt(0).toLocaleUpperCase("tr-TR") + s.slice(1) : "");
  const shortMah = (n) => (n || "").replace(/\s+Mahallesi$/i, " Mh.");
  const hasCoords = (v) => !!v && v.latitude != null && v.longitude != null && !isNaN(v.latitude) && !isNaN(v.longitude);
  const isDemo = (e) => String(e.source || "").toLowerCase() === "demo";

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
    s.dataset.icon = name;
    s.innerHTML = RotaIcons.svg(name); // sabit ikon listesi, dış veri değil
    return s;
  }
  function priceInfo(p, soldOut) {
    if (soldOut) return { cls: "soldout", text: "Tükendi" };
    if (p === null || p === undefined) return { cls: "unknown", text: "Fiyat yok" };
    return Number(p) === 0 ? { cls: "free", text: "Ücretsiz" } : { cls: "paid", text: `₺${Math.round(Number(p))}` };
  }
  const timeOf = (d) => d.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
  function dayLabel(iso) {
    const d = new Date(iso);
    const diff = Math.round((G.startOfDay(d) - G.startOfDay(new Date())) / 86400000);
    if (diff === 0) return "Bugün";
    if (diff === 1) return "Yarın";
    return `${DAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]}`;
  }
  const dateLabel = (iso) => `${dayLabel(iso)} • ${timeOf(new Date(iso))}`;
  const plural = (n, word) => `${n} ${word}`;

  // ---------- ilçeler ----------
  const DISTRICTS = (window.ANKARA_DISTRICTS && window.ANKARA_DISTRICTS.features) || [];
  const districtById = {};
  DISTRICTS.forEach((f) => {
    f._bbox = G.bboxOf(f.geometry);
    districtById[f.properties.id] = f;
  });
  const districtList = DISTRICTS.map((f) => ({ id: f.properties.id, name: f.properties.name }));
  const dName = (id) => (districtById[id] ? districtById[id].properties.name : "");

  function districtOfEvent(e) {
    const v = e.venue;
    if (hasCoords(v)) {
      const f = DISTRICTS.find((x) => G.inBbox(v.longitude, v.latitude, x._bbox) && G.inGeometry(v.longitude, v.latitude, x.geometry));
      if (f) return f.properties.id;
      return null; // Ankara dışında
    }
    // Koordinat yoksa adresteki ilçe adına bak (yalnızca listede kullanılır, haritaya işaret konmaz)
    return v ? G.districtFromText(v.address, districtList) : null;
  }

  // ---------- durum ----------
  const state = {
    categories: [],
    events: [],
    loaded: false,
    loadFailed: false,
    searchIds: null,
    parsed: null,
    catIds: new Set(),
    dateId: "all",
    custom: { from: "", to: "" },
    extras: new Set(),
    scope: { district: null, mah: null, venue: null },
    sort: "recommended",
    recs: {},
    recRank: {},
    popularIds: new Set(),
    popularKnown: false,
    detailCache: {},
    similarCache: {},
    searchCache: new Map(),
    previewId: null,
    extra: {}, // benzer etkinliklerden gelen, ana listede olmayan özetler
  };
  const user = Api.currentUser();

  // ---------- harita ----------
  // Tekerlek/trackpad zoom'u Leaflet'e bırakılmıyor: Leaflet bir zoom animasyonu sürerken gelen
  // kaydırmaları yok sayıyor, trackpad'de zoom bu yüzden "takılıyor" gibi hissediliyordu.
  const map = L.map("map", { zoomControl: false, minZoom: 7, maxZoom: 19, zoomSnap: 0, zoomDelta: 1, scrollWheelZoom: false });
  Kit.smoothWheelZoom(map); // map-shared.js
  map.createPane("districtPane").style.zIndex = 405;
  map.createPane("mahPane").style.zIndex = 410;
  map.createPane("labelPane").style.zIndex = 590;
  map.getPane("labelPane").style.pointerEvents = "none";

  const esri = (svc, opts) =>
    L.tileLayer(`https://server.arcgisonline.com/ArcGIS/rest/services/${svc}/MapServer/tile/{z}/{y}/{x}`, Object.assign({ maxZoom: 19 }, opts));
  const esriAttr = "Esri, HERE, Garmin, © OpenStreetMap katkıcıları";
  const bases = {
    // Varsayılan: OpenFreeMap "liberty" (ortak: map-shared.js); MapLibre yoksa Esri sokak.
    light: Kit.lightBasemap(),
    sat: L.layerGroup([
      esri("World_Imagery", { attribution: "Uydu: Esri, Maxar, Earthstar Geographics" }),
      esri("Reference/World_Boundaries_and_Places", { pane: "overlayPane" }),
    ]),
    dark: esri("World_Street_Map", { className: "dark-tiles", attribution: esriAttr }), // İrem'in koyu görünümü
  };
  let currentBase = "light";
  // Harita görünümü belli olmadan MapLibre katmanı kurulmaz: önce Ankara'ya odaklan
  const ANKARA_BOUNDS = L.geoJSON(window.ANKARA_DISTRICTS).getBounds();
  map.fitBounds(ANKARA_BOUNDS, { padding: [16, 16] });
  bases.light.addTo(map);
  map.getContainer().classList.add("base-light");

  function setBase(name) {
    if (name === currentBase) return;
    map.removeLayer(bases[currentBase]);
    bases[name].addTo(map);
    map.getContainer().classList.replace("base-" + currentBase, "base-" + name);
    currentBase = name;
    document.querySelectorAll(".base-toggle button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.base === name)));
    restyleAreas();
  }
  document.querySelectorAll(".base-toggle button").forEach((b) => (b.onclick = () => setBase(b.dataset.base)));

  // ---------- yoğunluk renkleri ----------
  let DENSITY = [];
  function densityColors() {
    DENSITY = ["", cssVar("--d1"), cssVar("--d2"), cssVar("--d3"), cssVar("--d4"), cssVar("--d5")];
  }
  densityColors();
  // Yakınlaştıkça renkler soluklaşır, altlıktaki sokak/mahalle adları okunur kalır.
  const zoomFade = () => Kit.zoomFade(map); // map-shared.js
  const fillAlpha = () => Kit.baseAlpha(currentBase) * zoomFade();
  const edgeColor = () => (currentBase === "light" ? "#FFFFFF" : "rgba(255,255,255,.85)");

  // ---------- ilçe katmanı ----------
  let hoverDistrict = null;
  const districtLayer = L.geoJSON(window.ANKARA_DISTRICTS, {
    pane: "districtPane",
    className: "area",
    style: () => ({}),
    onEachFeature: (f, layer) => {
      layer.on("add", () => {
        const p = layer.getElement();
        if (p) {
          p.setAttribute("data-district", f.properties.id);
          p.setAttribute("aria-label", f.properties.name + " ilçesi");
        }
      });
      layer.bindTooltip(() => areaTip(f.properties.name, state.counts ? state.counts.district[f.properties.id] || 0 : 0), {
        sticky: true,
        direction: "top",
        className: "area-tip",
        offset: [0, -6],
      });
      layer.on("click", (ev) => {
        L.DomEvent.stopPropagation(ev);
        selectDistrict(f.properties.id, true);
      });
      layer.on("mouseover", () => {
        hoverDistrict = f.properties.id;
        styleDistrict(layer);
      });
      layer.on("mouseout", () => {
        hoverDistrict = null;
        styleDistrict(layer);
      });
    },
  }).addTo(map);

  function areaTip(name, n) {
    const box = el("div");
    box.append(el("b", null, name), el("span", null, ` · ${n ? plural(n, "etkinlik") : "etkinlik yok"}`));
    return box;
  }

  function styleDistrict(layer) {
    const id = layer.feature.properties.id;
    const c = state.counts || { district: {}, maxDistrict: 0 };
    const n = c.district[id] || 0;
    const cls = G.densityClass(n, c.maxDistrict);
    const sel = state.scope.district === id;
    const mahShown = mahVisible.has(id) && mahData[id] && mahData[id].status === "ready" && mahData[id].features.length;
    // ortak stil (map-shared.js): ana sayfadaki harita da aynısını kullanır
    layer.setStyle(
      Kit.districtStyle(cls, {
        base: currentBase,
        fade: zoomFade(),
        selected: sel,
        dim: !!state.scope.district && !sel,
        hover: hoverDistrict === id,
        hideFill: !!mahShown, // mahalle renkleri görünsün
      })
    );
    if (sel) layer.bringToFront();
  }
  function styleDistricts() {
    districtLayer.eachLayer(styleDistrict);
  }

  // ---------- mahalle katmanları ----------
  const mahData = {}; // ilçe id -> { status: loading|ready|failed, features, layer, source, failedAt }
  const mahVisible = new Set(); // mahallesi şu an çizili ilçeler
  const mahLabels = L.layerGroup().addTo(map);
  let hoverMah = null;
  let overpassBusy = Promise.resolve();

  function readMahCache(id) {
    try {
      const raw = localStorage.getItem(MAH_CACHE_PREFIX + id);
      if (!raw) return null;
      const obj = JSON.parse(raw);
      if (!obj || Date.now() - obj.ts > MAH_CACHE_DAYS * 86400000) return null;
      return obj.fc;
    } catch (err) {
      return null;
    }
  }
  function writeMahCache(id, fc) {
    try {
      localStorage.setItem(MAH_CACHE_PREFIX + id, JSON.stringify({ ts: Date.now(), fc: fc }));
    } catch (err) {
      /* depolama dolu olabilir; sadece bu oturumda bellekte kalır */
    }
  }

  // data/mahalleler/index.json hangi ilçelerin dosyası olduğunu söyler (olmayan dosyaya istek atıp
  // konsolda 404 hatası üretmemek için). Betik çalıştırılmadıysa liste boştur.
  let localIndex = null;
  async function localMahalleIds() {
    if (!localIndex) {
      localIndex = fetch("../data/mahalleler/index.json", { cache: "no-cache" })
        .then((r) => (r.ok ? r.json() : { districts: [] }))
        .then((j) => new Set((j && j.districts) || []))
        .catch(() => new Set());
    }
    return localIndex;
  }

  async function fetchLocalMahalle(id) {
    if (location.protocol === "file:") return null;
    if (!(await localMahalleIds()).has(id)) return null;
    try {
      const r = await fetch(`../data/mahalleler/${encodeURIComponent(id)}.json`, { cache: "force-cache" });
      if (!r.ok) return null;
      const fc = await r.json();
      return fc && Array.isArray(fc.features) ? fc : null;
    } catch (err) {
      return null;
    }
  }

  // Overpass: ilçenin kutusundaki mahalle (admin_level 8) ilişkileri; iç noktası ilçede olanlar kalır.
  async function fetchOverpassMahalle(id) {
    const f = districtById[id];
    const [w, s, e, n] = f._bbox;
    const q = `[out:json][timeout:60];rel["boundary"="administrative"]["admin_level"="8"]["name"](${s},${w},${n},${e});out geom;`;
    let lastErr = null;
    for (const url of OVERPASS) {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 65000);
      try {
        const r = await fetch(url, {
          method: "POST",
          body: "data=" + encodeURIComponent(q),
          headers: { "Content-Type": "application/x-www-form-urlencoded" },
          signal: ctrl.signal,
        });
        if (!r.ok) throw new Error("HTTP " + r.status);
        const j = await r.json();
        const features = [];
        (j.elements || []).forEach((rel) => {
          const ways = (rel.members || [])
            .filter((m) => m.type === "way" && m.geometry && m.role !== "inner")
            .map((m) => m.geometry.map((p) => [p.lon, p.lat]));
          const rings = G.assembleRings(ways);
          if (!rings.length) return;
          const geom = { type: "MultiPolygon", coordinates: rings.map((ring) => [ring]) };
          const ip = G.interiorPoint(geom);
          if (!ip || !G.inGeometry(ip[0], ip[1], f.geometry)) return;
          features.push({ type: "Feature", properties: { osm_id: rel.id, name: (rel.tags && rel.tags.name) || "" }, geometry: geom });
        });
        features.sort((a, b) => a.properties.name.localeCompare(b.properties.name, "tr"));
        return { type: "FeatureCollection", district: id, features: features };
      } catch (err) {
        lastErr = err;
      } finally {
        clearTimeout(timer);
      }
    }
    throw lastErr || new Error("Overpass");
  }

  function ensureMahalle(id) {
    const cur = mahData[id];
    if (cur && (cur.status === "ready" || cur.status === "loading")) return;
    if (cur && cur.status === "failed" && Date.now() - cur.failedAt < 60000) return; // hemen tekrar deneme
    mahData[id] = { status: "loading", features: [] };
    renderLegend();
    (async () => {
      let fc = await fetchLocalMahalle(id);
      let source = "local";
      if (!fc) {
        fc = readMahCache(id);
        source = "cache";
      }
      if (!fc) {
        // Overpass'a aynı anda tek istek
        const job = overpassBusy.then(() => fetchOverpassMahalle(id));
        overpassBusy = job.catch(() => {});
        try {
          fc = await job;
          source = "overpass";
          writeMahCache(id, fc);
        } catch (err) {
          mahData[id] = { status: "failed", features: [], failedAt: Date.now() };
          renderLegend();
          return;
        }
      }
      buildMahalle(id, fc, source);
    })();
  }

  function buildMahalle(id, fc, source) {
    const features = fc.features.filter((f) => f.geometry && (f.geometry.type === "Polygon" || f.geometry.type === "MultiPolygon"));
    features.forEach((f, i) => {
      f.properties._key = `${id}:${i}`;
      f._bbox = G.bboxOf(f.geometry);
    });
    const layer = L.geoJSON(
      { type: "FeatureCollection", features: features },
      {
        pane: "mahPane",
        className: "area",
        style: () => ({}),
        smoothFactor: 1.2,
        onEachFeature: (f, lyr) => {
          lyr.bindTooltip(() => areaTip(shortMah(f.properties.name), state.counts ? state.counts.mah[f.properties._key] || 0 : 0), {
            sticky: true,
            direction: "top",
            className: "area-tip",
            offset: [0, -6],
          });
          lyr.on("click", (ev) => {
            L.DomEvent.stopPropagation(ev);
            selectMahalle(f.properties._key, true);
          });
          lyr.on("mouseover", () => {
            hoverMah = f.properties._key;
            styleMah(lyr);
          });
          lyr.on("mouseout", () => {
            hoverMah = null;
            styleMah(lyr);
          });
        },
      }
    );
    mahData[id] = { status: "ready", features: features, layer: layer, source: source };
    // bu ilçedeki etkinliklere mahalle ata
    state.events.concat(Object.values(state.extra)).forEach((e) => {
      if (e._district === id && hasCoords(e.venue)) assignMah(e, id);
    });
    syncMahalleVisibility();
    refresh({ list: true, markers: false });
  }

  function assignMah(e, id) {
    const d = mahData[id];
    if (!d || d.status !== "ready") return;
    const v = e.venue;
    const f = d.features.find((x) => G.inBbox(v.longitude, v.latitude, x._bbox) && G.inGeometry(v.longitude, v.latitude, x.geometry));
    e._mah = f ? f.properties._key : null;
    e._mahName = f ? f.properties.name : null;
  }
  function mahFeature(key) {
    if (!key) return null;
    const id = key.split(":")[0];
    const d = mahData[id];
    return d && d.features ? d.features.find((f) => f.properties._key === key) || null : null;
  }

  function styleMah(lyr) {
    const key = lyr.feature.properties._key;
    const c = state.counts || { mah: {}, maxMah: 0 };
    const n = c.mah[key] || 0;
    const cls = G.densityClass(n, c.maxMah);
    const sel = state.scope.mah === key;
    const hover = hoverMah === key;
    let fo = cls ? fillAlpha() : currentBase === "light" ? 0.12 : 0.06;
    if (hover) fo = Math.min(0.85, fo + 0.2);
    lyr.setStyle({
      fillColor: cls ? DENSITY[cls] : "#FFFFFF",
      fillOpacity: fo,
      color: sel ? "#1B1A22" : hover ? "#3D3B47" : cls ? edgeColor() : "#9C98A6",
      weight: sel ? 2.4 : hover ? 1.6 : 0.8,
      opacity: sel ? 0.95 : hover ? 0.9 : cls ? 0.95 : 0.55,
    });
    if (sel || hover) lyr.bringToFront();
  }

  function syncMahalleVisibility() {
    const want = new Set();
    if (state.scope.district) want.add(state.scope.district);
    if (map.getZoom() >= MAH_ZOOM) {
      const vb = map.getBounds();
      DISTRICTS.forEach((f) => {
        const b = f._bbox;
        if (vb.intersects(L.latLngBounds([b[1], b[0]], [b[3], b[2]]))) want.add(f.properties.id);
      });
    }
    want.forEach((id) => ensureMahalle(id));
    Object.keys(mahData).forEach((id) => {
      const d = mahData[id];
      if (!d.layer) return;
      const show = want.has(id);
      if (show && !map.hasLayer(d.layer)) d.layer.addTo(map);
      if (!show && map.hasLayer(d.layer)) map.removeLayer(d.layer);
    });
    mahVisible.clear();
    want.forEach((id) => mahVisible.add(id));
    restyleAreas();
  }

  // Etkinliği olan mahallelerin adları (yalnızca çizili olanlar)
  function renderMahLabels() {
    mahLabels.clearLayers();
    if (!state.counts || map.getZoom() < MAH_LABEL_ZOOM) return; // uzaktan bakınca ad yerine ipucu yeterli
    mahVisible.forEach((id) => {
      const d = mahData[id];
      if (!d || d.status !== "ready" || !map.hasLayer(d.layer)) return;
      d.features.forEach((f) => {
        const n = state.counts.mah[f.properties._key] || 0;
        if (!n && state.scope.mah !== f.properties._key) return;
        if (!f._center) {
          const p = G.interiorPoint(f.geometry);
          f._center = p ? [p[1], p[0]] : null;
        }
        if (!f._center) return;
        L.tooltip({ permanent: true, direction: "center", className: "mah-label", interactive: false, pane: "labelPane" })
          .setLatLng(f._center)
          .setContent(el("span", null, shortMah(f.properties.name)))
          .addTo(mahLabels);
      });
    });
  }

  function restyleAreas() {
    styleDistricts();
    Object.keys(mahData).forEach((id) => {
      const d = mahData[id];
      if (d.layer && map.hasLayer(d.layer)) d.layer.eachLayer(styleMah);
    });
    renderMahLabels();
    renderLegend();
  }

  let moveTimer;
  function syncMarkerZoom() {
    const z = map.getZoom();
    map.getContainer().classList.toggle("z-high", z >= LABEL_ZOOM);
    if (z >= MARKER_ZOOM && !map.hasLayer(markerLayer)) markerLayer.addTo(map);
    if (z < MARKER_ZOOM && map.hasLayer(markerLayer)) map.removeLayer(markerLayer);
    syncPlaces();
  }
  let zoomStyleTimer;
  map.on("zoomend", () => {
    syncMarkerZoom();
    clearTimeout(zoomStyleTimer); // tekerlekle akıcı zoom'da her karede değil, durunca bir kez
    zoomStyleTimer = setTimeout(restyleAreas, 120); // renk yoğunluğu zoom'a bağlı
  });
  map.on("moveend", () => {
    clearTimeout(moveTimer);
    moveTimer = setTimeout(syncMahalleVisibility, 250); // kaydırma bitince, tek sefer
  });
  map.on("click", () => {
    if (state.previewId) closePreview();
  });

  // ---------- mekân işaretleri ----------
  const clusterOk = typeof L.markerClusterGroup === "function";
  const markerLayer = Kit.clusterGroup(); // ortak küme stili (map-shared.js)
  const markerByVenue = {};

  function renderMarkers(list) {
    markerLayer.clearLayers();
    Object.keys(markerByVenue).forEach((k) => delete markerByVenue[k]);
    const byVenue = {};
    list.forEach((e) => {
      if (hasCoords(e.venue) && e._district) (byVenue[e.venue.id] = byVenue[e.venue.id] || []).push(e);
    });
    const activeVenue = activeVenueId();
    const markers = Object.values(byVenue).map((evs) => {
      const v = evs[0].venue;
      const n = evs.length;
      const main = evs.slice().sort((a, b) => new Date(a.start_date) - new Date(b.start_date))[0];
      const inScope = evs.some(inScopeEvent);
      const demo = evs.every(isDemo);
      const m = Kit.venueMarker(v, {
        color: catColor(main.category.name),
        count: n,
        active: v.id === activeVenue,
        dim: !inScope,
        demo: demo,
        title: `${v.name} · ${plural(n, "etkinlik")}${demo ? " (demo)" : ""}`,
      });
      m.on("click", (ev) => {
        L.DomEvent.stopPropagation(ev);
        selectVenue(v.id, true);
      });
      markerByVenue[v.id] = m;
      return m;
    });
    if (clusterOk) markerLayer.addLayers(markers);
    else markers.forEach((m) => markerLayer.addLayer(m));
  }

  // ---------- gezilecek yerler (tarihi olmayan, sürekli yerler) ----------
  const PLACES = window.AnkaraPlaces || [];
  // Ulus'ta yerler birbirine yakın: uzaktan bakınca sayılı tek simgede toplanır
  const placeLayer = clusterOk
    ? L.markerClusterGroup({
        showCoverageOnHover: false,
        maxClusterRadius: 28,
        disableClusteringAtZoom: 15,
        iconCreateFunction: (c) =>
          L.divIcon({
            html: `<div class="pm">${RotaIcons.svg("landmark")}<b>${c.getChildCount()}</b></div>`,
            className: "vm-wrap",
            iconSize: [0, 0],
            iconAnchor: [0, 0],
          }),
      })
    : L.layerGroup();
  // Başta kapalı, sol paneldeki düğmeyle açılır; ana sayfadaki karttan gelince açık başlar
  let placesOn = PLACES.length > 0 && new URLSearchParams(location.search).get("katman") === "yerler";

  function placePopup(p) {
    const box = el("div", "place-pop");
    box.append(el("p", "eyebrow", `${p.kind} · ${p.district}`), el("h3", null, p.name), el("p", "place-text", p.text));
    const link = (cls, ic, label, href) => {
      const a = el("a", "btn " + cls);
      a.href = href;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.append(icon(ic, "small"), el("span", null, label));
      return a;
    };
    const actions = el("div", "place-actions");
    actions.append(
      link("btn-dark", "arrow-up-right", "Resmî sayfa", p.url),
      link("btn-light", "navigation", "Yol tarifi", `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lng}`)
    );
    box.append(actions, el("p", "place-note", "Gitmeden önce ziyaret saatlerini kontrol et."));
    return box;
  }

  PLACES.forEach((p) => {
    L.marker([p.lat, p.lng], {
      icon: L.divIcon({
        html: `<div class="pm">${RotaIcons.svg("landmark")}<span class="lbl">${esc(p.name)}</span></div>`,
        className: "vm-wrap",
        iconSize: [0, 0],
        iconAnchor: [0, 0],
      }),
      title: p.name,
      zIndexOffset: 50,
    })
      .bindPopup(() => placePopup(p), {
        className: "place-popup",
        minWidth: 240,
        maxWidth: 270,
        offset: [0, -12],
        autoPanPaddingTopLeft: [16, 60],
        autoPanPaddingBottomRight: [60, 210], // lejant kutunun üstünü kapatmasın
      })
      .addTo(placeLayer);
  });

  // Mekân işaretleri gibi il geneli görünümde gizli, yakınlaşınca çıkar
  function syncPlaces() {
    const show = placesOn && map.getZoom() >= MARKER_ZOOM;
    if (show && !map.hasLayer(placeLayer)) placeLayer.addTo(map);
    if (!show && map.hasLayer(placeLayer)) map.removeLayer(placeLayer);
  }
  const placesBounds = () => L.latLngBounds(PLACES.map((p) => [p.lat, p.lng]));

  $("placesCount").textContent = String(PLACES.length);
  $("placesToggle").setAttribute("aria-pressed", String(placesOn));
  $("placesToggle").onclick = () => {
    placesOn = !placesOn;
    $("placesToggle").setAttribute("aria-pressed", String(placesOn));
    syncPlaces();
    // uzaktan bakarken açılırsa işaretler görünsün diye yaklaş
    if (placesOn && map.getZoom() < MARKER_ZOOM) fitArea(placesBounds(), 14);
  };

  function activeVenueId() {
    if (state.scope.venue) return state.scope.venue;
    if (state.previewId) {
      const e = findEvent(state.previewId);
      if (e && e.venue) return e.venue.id;
    }
    return null;
  }

  // ---------- filtreleme ----------
  function passes(e, except) {
    if (state.searchIds && !state.searchIds.has(e.id)) return false;
    if (except !== "category" && state.catIds.size && !state.catIds.has(e.category.id)) return false;
    if (except !== "date") {
      const r = G.dateRange(state.dateId, new Date(), state.custom);
      if (r) {
        const d = new Date(e.start_date);
        if (d < r[0] || d >= r[1]) return false;
      }
    }
    for (const x of state.extras) {
      if (except === x) continue;
      if (!passesExtra(e, x)) return false;
    }
    return true;
  }
  function passesExtra(e, id) {
    if (id === "free") return e.price !== null && e.price !== undefined && Number(e.price) === 0;
    if (id === "popular") return e.rating !== null && e.rating !== undefined;
    if (id === "upcoming") {
      const t = new Date(e.start_date).getTime() - Date.now();
      return t >= 0 && t <= UPCOMING_MS;
    }
    return true;
  }
  const filtered = (except) => state.events.filter((e) => passes(e, except));

  function inScopeEvent(e) {
    const s = state.scope;
    if (s.venue) return !!e.venue && e.venue.id === s.venue;
    if (s.mah) return e._mah === s.mah;
    if (s.district) return e._district === s.district;
    return true;
  }

  function computeCounts(list) {
    const district = {};
    const mah = {};
    list.forEach((e) => {
      if (e._district) district[e._district] = (district[e._district] || 0) + 1;
      if (e._mah) mah[e._mah] = (mah[e._mah] || 0) + 1;
    });
    const maxOf = (o) => Object.values(o).reduce((m, v) => Math.max(m, v), 0);
    return { district: district, mah: mah, maxDistrict: maxOf(district), maxMah: maxOf(mah) };
  }

  // ---------- sol panel: filtreler ----------
  function renderCategories() {
    const box = $("categoryList");
    box.textContent = "";
    const base = filtered("category");
    if (!state.categories.length) {
      box.appendChild(el("p", "muted-small", state.loadFailed ? "Kategoriler alınamadı." : "Kategori yok."));
      return;
    }
    state.categories.forEach((c) => {
      const n = base.filter((e) => e.category.id === c.id).length;
      // Geçerli filtrelerde (tarih vb.) hiç etkinliği olmayan kategori listede
      // boş göstermek yerine tamamen gizlenir; zaten seçiliyse (kaldırabilsin
      // diye) yine de gösterilir.
      if (!n && !state.catIds.has(c.id)) return;
      const b = el("button", "cat-row" + (n ? "" : " is-empty"));
      b.setAttribute("aria-pressed", String(state.catIds.has(c.id)));
      b.style.setProperty("--cat", catColor(c.name));
      const dot = el("span", "dot");
      dot.style.background = catColor(c.name);
      b.append(el("span", "check"), dot, el("span", "name", titleCase(c.name)), el("span", "count", String(n)));
      b.onclick = () => {
        if (state.catIds.has(c.id)) state.catIds.delete(c.id);
        else state.catIds.add(c.id);
        refresh();
      };
      box.appendChild(b);
    });
  }

  function renderDates() {
    const box = $("dateChips");
    box.textContent = "";
    const base = filtered("date");
    DATE_PRESETS.forEach((p) => {
      const b = el("button", "chip");
      b.setAttribute("role", "radio");
      b.setAttribute("aria-checked", String(state.dateId === p.id));
      b.appendChild(el("span", null, p.name));
      if (p.id !== "custom" && p.id !== "all") {
        const r = G.dateRange(p.id, new Date());
        const n = base.filter((e) => {
          const d = new Date(e.start_date);
          return d >= r[0] && d < r[1];
        }).length;
        b.appendChild(el("span", "count", String(n)));
      }
      b.onclick = () => {
        state.dateId = p.id;
        refresh();
      };
      box.appendChild(b);
    });
    $("customDate").hidden = state.dateId !== "custom";
  }
  $("dateFrom").addEventListener("change", (ev) => {
    state.custom.from = ev.target.value;
    if (state.custom.to && state.custom.from > state.custom.to) $("dateTo").value = state.custom.to = state.custom.from;
    refresh();
  });
  $("dateTo").addEventListener("change", (ev) => {
    state.custom.to = ev.target.value;
    if (state.custom.from && state.custom.to < state.custom.from) $("dateFrom").value = state.custom.from = state.custom.to;
    refresh();
  });

  function renderExtras() {
    const box = $("extraFilters");
    box.textContent = "";
    EXTRAS.forEach((x) => {
      const disabled = x.id === "popular" && state.loaded && !state.events.some((e) => e.rating != null);
      const n = filtered(x.id).filter((e) => passesExtra(e, x.id)).length;
      const b = el("button", "extra-row");
      b.setAttribute("aria-pressed", String(state.extras.has(x.id)));
      if (disabled) {
        b.setAttribute("aria-disabled", "true");
        b.title = "Henüz puanlanmış etkinlik yok; popülerlik kaynak sitedeki izleyici puanından hesaplanır.";
      }
      const txt = el("span", "txt", x.name);
      txt.appendChild(el("span", "sub", disabled ? "Henüz yeterli veri yok" : x.sub));
      b.append(icon(x.icon), txt, el("span", "count", String(n)), el("span", "switch"));
      b.onclick = () => {
        if (disabled) return;
        if (state.extras.has(x.id)) state.extras.delete(x.id);
        else state.extras.add(x.id);
        refresh();
      };
      box.appendChild(b);
    });
  }

  function activeFilterCount() {
    return state.catIds.size + (state.dateId !== "all" ? 1 : 0) + state.extras.size;
  }
  function renderFilterMeta() {
    const n = activeFilterCount();
    $("clearFiltersBtn").hidden = !n;
    const badge = $("activeFilterCount");
    badge.hidden = !n;
    badge.textContent = String(n);
  }
  $("clearFiltersBtn").onclick = () => {
    state.catIds.clear();
    state.dateId = "all";
    state.custom = { from: "", to: "" };
    $("dateFrom").value = $("dateTo").value = "";
    state.extras.clear();
    refresh();
  };

  function renderDataNote() {
    const box = $("dataNote");
    box.textContent = "";
    if (!state.loaded) return;
    const all = state.events.length;
    const onMap = state.events.filter((e) => hasCoords(e.venue) && e._district).length;
    const demo = state.events.filter(isDemo).length;
    box.append(el("b", null, plural(all, "yaklaşan etkinlik")), `; ${onMap} tanesinin mekân konumu var ve haritada.`);
    if (all - onMap) box.append(` ${all - onMap} etkinliğin konumu olmadığı için yalnızca listede.`);
    if (demo) box.append(` ${demo} etkinlik demo verisidir.`);
  }

  // ---------- lejant ----------
  function renderLegend() {
    const c = state.counts || { maxDistrict: 0, maxMah: 0 };
    const mahLevel = Array.from(mahVisible).some((id) => mahData[id] && mahData[id].status === "ready" && mahData[id].features.length);
    const max = mahLevel ? c.maxMah : c.maxDistrict;
    $("legendTitle").textContent = mahLevel ? "Mahallelere göre etkinlik" : "İlçelere göre etkinlik";
    const scale = $("legendScale");
    scale.textContent = "";
    const ranges = G.densityRanges(max);
    const names = ["Çok az", "Az", "Orta", "Yüksek", "Çok yüksek"];
    for (let k = 1; k <= 5; k++) {
      const r = ranges.find((x) => x.cls === k);
      const step = el("div", "legend-step" + (r ? "" : " is-empty"));
      step.title = names[k - 1];
      const sw = el("i");
      sw.style.background = DENSITY[k];
      step.append(sw, el("span", null, r ? (r.min === r.max ? String(r.min) : `${r.min}–${r.max}`) : "–"));
      scale.appendChild(step);
    }
    let hint = "";
    const loading = Array.from(mahVisible).some((id) => mahData[id] && mahData[id].status === "loading");
    const failed = Array.from(mahVisible).filter((id) => mahData[id] && mahData[id].status === "failed");
    const emptyDistricts = Array.from(mahVisible).filter((id) => mahData[id] && mahData[id].status === "ready" && !mahData[id].features.length);
    if (loading) hint = "Mahalle sınırları yükleniyor…";
    else if (failed.length) hint = `${failed.map(dName).join(", ")} için mahalle sınırları alınamadı. İnternet bağlantısını kontrol edip haritayı biraz kaydır.`;
    else if (emptyDistricts.length) hint = `${emptyDistricts.map(dName).join(", ")} için mahalle sınırı verisi yok.`;
    else if (!mahLevel) hint = map.getZoom() < MARKER_ZOOM ? "Mahalleleri ve mekânları görmek için bir ilçeye tıkla ya da yakınlaştır." : "Mahalleleri görmek için bir ilçeye tıkla ya da yakınlaştır.";
    else if (!max) hint = "Seçili filtrelerde bu mahallelerde etkinlik yok.";
    $("legendHint").textContent = hint;
  }

  // ---------- kapsam (ilçe / mahalle / mekân) ----------
  function fitArea(layerOrBounds, maxZoom) {
    const b = layerOrBounds.getBounds ? layerOrBounds.getBounds() : layerOrBounds;
    if (!b || !b.isValid()) return;
    map.flyToBounds(b, Object.assign({ maxZoom: maxZoom, duration: 0.8 }, fitPadding()));
  }
  // Mobilde alt liste haritanın altını kapattığı için o kısım boşluk sayılır
  function fitPadding() {
    if (!mqMobile.matches) return { padding: [48, 48] };
    return { paddingTopLeft: [16, 64], paddingBottomRight: [16, Math.round(window.innerHeight * 0.46) + 16] };
  }

  function selectDistrict(id, fly) {
    state.scope = { district: id, mah: null, venue: null };
    state.previewId = null;
    openSheet("half");
    if (fly) {
      const lyr = districtLayer.getLayers().find((l) => l.feature.properties.id === id);
      if (lyr) fitArea(lyr, 14);
    }
    syncMahalleVisibility();
    refresh();
  }

  function selectMahalle(key, fly) {
    const id = key.split(":")[0];
    state.scope = { district: id, mah: key, venue: null };
    state.previewId = null;
    openSheet("half");
    if (fly) {
      const f = mahFeature(key);
      if (f) fitArea(L.geoJSON(f), 15.5);
    }
    syncMahalleVisibility();
    refresh();
  }

  function selectVenue(venueId, fly) {
    const evs = state.events.filter((e) => e.venue && e.venue.id === venueId);
    const any = evs[0] || Object.values(state.extra).find((e) => e.venue && e.venue.id === venueId);
    if (!any) return;
    state.scope = { district: any._district || null, mah: any._mah || null, venue: venueId };
    state.previewId = null;
    openSheet("half");
    if (fly && hasCoords(any.venue)) map.flyTo([any.venue.latitude, any.venue.longitude], Math.max(map.getZoom(), 15), { duration: 0.7 });
    syncMahalleVisibility();
    refresh();
  }

  function goUp() {
    const s = state.scope;
    if (s.venue) {
      if (s.mah) selectMahalle(s.mah, false);
      else if (s.district) selectDistrict(s.district, false);
      else goAll();
    } else if (s.mah) selectDistrict(s.district, true);
    else if (s.district) goAll();
  }
  function goAll() {
    state.scope = { district: null, mah: null, venue: null };
    state.previewId = null;
    openSheet("peek");
    map.flyToBounds(ANKARA_BOUNDS, Object.assign({ duration: 0.8 }, mqMobile.matches ? fitPadding() : { padding: [24, 24] }));
    syncMahalleVisibility();
    refresh();
  }

  function venueName(id) {
    const e = state.events.find((x) => x.venue && x.venue.id === id) || Object.values(state.extra).find((x) => x.venue && x.venue.id === id);
    return e ? e.venue.name : "Mekân";
  }
  function mahName(key) {
    const f = mahFeature(key);
    return f ? f.properties.name : "Mahalle";
  }

  // [{label, go}] — son öğe bulunulan yer
  function crumbs() {
    const s = state.scope;
    const out = [{ label: "Ankara", go: goAll }];
    if (s.district) out.push({ label: dName(s.district), go: () => selectDistrict(s.district, true) });
    if (s.mah) out.push({ label: shortMah(mahName(s.mah)), go: () => selectMahalle(s.mah, true) });
    if (s.venue) out.push({ label: venueName(s.venue), go: () => selectVenue(s.venue, true) });
    return out;
  }
  function renderCrumbs() {
    const box = $("mapCrumbs");
    box.textContent = "";
    const cs = crumbs();
    cs.forEach((c, i) => {
      if (i) box.appendChild(icon("chevron-right", "small sep"));
      if (i === cs.length - 1) box.appendChild(el("span", "cur", c.label));
      else {
        const b = el("button", null, c.label);
        b.onclick = c.go;
        box.appendChild(b);
      }
    });
  }

  // ---------- sağ panel: liste ----------
  function sortList(list) {
    const byDate = (a, b) => new Date(a.start_date) - new Date(b.start_date);
    if (state.extras.has("popular")) {
      const r = (e) => (e.rating === null || e.rating === undefined ? -Infinity : Number(e.rating));
      return list.sort((a, b) => r(b) - r(a) || byDate(a, b));
    }
    if (state.sort === "date") return list.sort(byDate);
    if (state.sort === "price") {
      const p = (e) => (e.price === null || e.price === undefined ? Infinity : Number(e.price));
      return list.sort((a, b) => p(a) - p(b) || byDate(a, b));
    }
    const rank = (e) => (e.id in state.recRank ? state.recRank[e.id] : Infinity);
    return list.sort((a, b) => rank(a) - rank(b) || byDate(a, b));
  }

  function renderListHead(list) {
    const s = state.scope;
    const cs = crumbs();
    const cur = cs[cs.length - 1];
    $("scopeEyebrow").textContent = cs.length > 1 ? cs.slice(0, -1).map((c) => c.label).join(" · ") : "Tüm ilçeler";
    $("scopeTitle").textContent = s.district || s.mah || s.venue ? (s.mah && !s.venue ? mahName(s.mah) : cur.label) : "Ankara'da etkinlikler";
    const venues = new Set(list.filter((e) => e.venue).map((e) => e.venue.id)).size;
    $("scopeSub").textContent = state.loaded ? `${plural(list.length, "etkinlik")} · ${plural(venues, "mekân")}` : "";
    const back = $("scopeBackBtn");
    back.hidden = cs.length < 2;
    if (cs.length >= 2) $("scopeBackText").textContent = cs[cs.length - 2].label;
    $("listCount").textContent = state.loaded ? (activeFilterCount() || state.searchIds ? "Filtreli" : "") : "";
    $("openListText").textContent = state.loaded ? `Etkinlikler (${list.length})` : "Etkinlikler";
  }
  $("scopeBackBtn").onclick = goUp;

  function renderNotes(list) {
    const box = $("listNotes");
    box.textContent = "";
    if (!state.loaded) return;
    const demo = list.filter(isDemo).length;
    const noCoord = list.filter((e) => !hasCoords(e.venue)).length;
    if (demo) {
      const n = el("div", "note warn");
      n.append(icon("alert-circle"), el("span", null, `${demo === list.length ? "Bu listedeki etkinlikler" : plural(demo, "etkinlik")} demo verisidir (scripts/seed_demo.py), gerçek bir etkinlik değil.`));
      box.appendChild(n);
    }
    if (noCoord && !state.scope.mah && !state.scope.venue) {
      const n = el("div", "note");
      n.append(icon("map-pin"), el("span", null, `${plural(noCoord, "etkinliğin")} mekân konumu yok; listede gösteriliyor ama haritada işaretlenmiyor.`));
      box.appendChild(n);
    }
  }

  function renderList() {
    const box = $("eventList");
    // yüklenirken liste yeniden çizilirse animasyon baştan başlamasın
    if (!state.loaded && !state.loadFailed && box.querySelector(".ankara-loader")) return;
    box.textContent = "";
    if (!state.loaded) {
      box.appendChild(state.loadFailed ? errorBox() : AnkaraLoader.create("Etkinlikler yükleniyor…"));
      renderListHead([]);
      return;
    }
    const list = sortList(filtered().filter(inScopeEvent));
    renderListHead(list);
    renderNotes(list);
    if (!list.length) {
      const empty = el("div", "empty");
      const scoped = state.scope.district || state.scope.mah || state.scope.venue;
      empty.append(
        el("h3", null, state.events.length ? "Burada etkinlik bulunamadı" : "Henüz yaklaşan etkinlik yok"),
        el(
          "p",
          null,
          !state.events.length
            ? "Veritabanında bugünden sonraya ait etkinlik yok. Scraper çalıştırılınca burada görünecek."
            : scoped
            ? "Seçili filtrelere uyan etkinlik bu bölgede yok. Filtreleri gevşetebilir ya da tüm Ankara'ya dönebilirsin."
            : "Seçili filtrelere uyan etkinlik yok. Filtreleri gevşetmeyi dene."
        )
      );
      const actions = el("div");
      if (activeFilterCount() || state.searchIds) {
        const b = el("button", "btn btn-dark", "Filtreleri temizle");
        b.onclick = () => {
          $("clearFiltersBtn").onclick();
          if (state.searchIds) $("clearSearchBtn").onclick();
        };
        actions.appendChild(b);
      }
      if (scoped) {
        const b = el("button", "btn btn-light", "Tüm Ankara");
        b.style.marginLeft = "6px";
        b.onclick = goAll;
        actions.appendChild(b);
      }
      empty.appendChild(actions);
      box.appendChild(empty);
      return;
    }
    const frag = document.createDocumentFragment();
    list.slice(0, 200).forEach((e) => frag.appendChild(card(e)));
    box.appendChild(frag);
    if (list.length > 200) box.appendChild(el("p", "muted-small", `İlk 200 etkinlik gösteriliyor. Bölge veya filtre seçerek daralt.`));
  }

  function errorBox() {
    const b = el("div", "error-box");
    b.append(
      el("h3", null, "Etkinlikler yüklenemedi"),
      el("p", null, location.protocol === "file:" ? "Sayfa file:// ile açılmış. http://localhost üzerinden aç (ör. python3 -m http.server 5500)." : "Backend çalışıyor mu? (uvicorn app.main:app --reload, 127.0.0.1:8000)")
    );
    const r = el("button", "btn btn-dark", "Tekrar dene");
    r.onclick = () => loadData();
    b.appendChild(r);
    return b;
  }

  function thumb(e, cls) {
    const box = el("div", cls);
    const color = catColor(e.category.name);
    const ph = () => {
      box.textContent = titleCase(e.category.name).charAt(0);
      box.style.background = `linear-gradient(140deg, ${color}, ${color}b3)`;
    };
    const img = window.EventImages.create(e.image_url, {
      onError: (failedImage) => {
        failedImage.remove();
        ph();
      }
    });

    if (img) {
      box.appendChild(img);
    } else {
      ph();
    }
    return box;
  }

  function card(e) {
    const a = el("a", "ev-card" + (state.previewId === e.id ? " is-active" : ""));
    a.href = "../events/detail.html?id=" + encodeURIComponent(e.id);
    a.appendChild(thumb(e, "ev-thumb"));
    const body = el("div", "ev-body");
    const top = el("div", "ev-top");
    const tag = el("span", "tag");
    const dot = el("span", "dot");
    dot.style.background = catColor(e.category.name);
    tag.append(dot, el("span", null, titleCase(e.category.name)));
    const pr = priceInfo(e.price, e.sold_out);
    top.append(tag, el("span", "pill " + pr.cls, pr.text));
    if (e.rating != null) {
      const rating = el("span", "pill rating");
      rating.append(icon("sparkles", "small"), el("span", null, `${e.rating.toFixed(1)}${e.rating_count ? ` (${e.rating_count})` : ""}`));
      top.appendChild(rating);
    }
    if (isDemo(e)) top.appendChild(el("span", "pill demo", "Demo"));
    body.append(top, el("h3", "ev-title", e.title));
    const when = el("p", "ev-meta");
    when.append(icon("clock"), el("span", null, dateLabel(e.start_date)));
    const where = el("p", "ev-meta");
    const place = [e.venue ? e.venue.name : "Mekân belirtilmemiş", e._mahName ? shortMah(e._mahName) : null, e._district ? dName(e._district) : null]
      .filter(Boolean)
      .join(" · ");
    where.append(icon("map-pin"), el("span", null, place));
    body.append(when, where);
    if (state.recs[e.id]) {
      const r = el("p", "ev-reason");
      r.append(icon("sparkles"), el("span", null, state.recs[e.id].reason));
      body.appendChild(r);
    }
    a.appendChild(body);

    const locate = el("button", "ev-locate");
    const can = hasCoords(e.venue) && !!e._district;
    locate.title = can ? "Haritada göster ve hızlı bak" : "Mekân konumu yok";
    locate.setAttribute("aria-label", locate.title);
    if (!can) locate.setAttribute("aria-disabled", "true");
    locate.appendChild(icon("map-pin"));
    locate.onclick = (ev) => {
      ev.preventDefault();
      ev.stopPropagation();
      openPreview(e.id, can);
    };
    a.appendChild(locate);

    // Karta tıklamak artık detay sayfasına gitmek yerine konum ikonuyla aynı
    // şeyi yapar: hızlı bakış panelini açar (haritada göster). Detay sayfasına
    // gitmek isteyenler için ctrl/cmd/orta tık ile yeni sekmede açma hâlâ çalışır.
    a.addEventListener("click", (ev) => {
      if (ev.defaultPrevented || ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
      ev.preventDefault();
      if (user) track(e.id, "click");
      openPreview(e.id, can);
    });
    return a;
  }

  $("sortSelect").onchange = (ev) => {
    state.sort = ev.target.value;
    renderList();
  };

  // ---------- sağ panel: hızlı bakış ----------
  function findEvent(id) {
    return state.events.find((x) => x.id === id) || state.extra[id] || null;
  }

  function openPreview(id, fly) {
    const e = findEvent(id);
    if (!e) return;
    state.previewId = id;
    const pv = $("previewView");
    pv.textContent = "";
    pv.scrollTop = 0;

    const bar = el("div", "pv-bar");
    const back = el("button", "chip-btn");
    back.append(icon("chevron-left", "small"), el("span", null, "Listeye dön"));
    back.onclick = closePreview;
    bar.appendChild(back);
    if (hasCoords(e.venue) && e._district) {
      const v = el("button", "chip-btn");
      v.append(icon("map-pin", "small"), el("span", null, "Bu mekândaki her şey"));
      v.onclick = () => selectVenue(e.venue.id, true);
      bar.appendChild(v);
    }

    const hero = thumb(e, "hero");
    if (!hero.querySelector("img")) {
      hero.textContent = "";
      const ph = el("div", "hero-ph", titleCase(e.category.name).charAt(0));
      const c = catColor(e.category.name);
      ph.style.background = `linear-gradient(135deg, ${c}, ${c}aa 60%, #1B1A22)`;
      hero.appendChild(ph);
    }
    const badges = el("div", "hero-badges");
    badges.append(el("span", "badge", titleCase(e.category.name)), el("span", "badge", priceInfo(e.price, e.sold_out).text));
    if (isDemo(e)) badges.appendChild(el("span", "badge", "Demo verisi"));
    hero.appendChild(badges);

    const body = el("div", "pv-body");
    const head = el("div");
    const vl = el("div", "venue-line");
    vl.append(icon("map-pin", "small"), el("span", null, e.venue ? e.venue.name : "Mekân belirtilmemiş"));
    head.append(vl, el("h2", "pv-title", e.title));
    body.appendChild(head);

    const facts = el("div", "facts");
    const fact = (k, v) => {
      const f = el("div", "fact");
      f.append(el("span", null, k), el("b", null, v));
      return f;
    };
    const d = new Date(e.start_date);
    facts.append(
      fact("Tarih", dayLabel(e.start_date)),
      fact("Saat", timeOf(d)),
      fact("Bölge", [e._mahName ? shortMah(e._mahName) : null, e._district ? dName(e._district) : null].filter(Boolean).join(", ") || "Bilinmiyor"),
      fact("Ücret", priceInfo(e.price, e.sold_out).text)
    );
    body.appendChild(facts);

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
    body.appendChild(desc);

    const actions = el("div", "actions");
    const detail = el("a", "btn btn-dark");
    detail.href = "../events/detail.html?id=" + encodeURIComponent(e.id);
    detail.append(el("span", null, "Etkinlik sayfası"), icon("arrow-up-right"));
    const ticket = el("a", "btn btn-light");
    ticket.append(icon("ticket", "small"), el("span", null, "Bilet"));
    ticket.setAttribute("aria-disabled", "true");
    const dir = el("a", "btn btn-light");
    dir.append(icon("navigation", "small"), el("span", null, "Yol tarifi"));
    if (hasCoords(e.venue)) {
      dir.href = `https://www.google.com/maps/dir/?api=1&destination=${e.venue.latitude},${e.venue.longitude}`;
      dir.target = "_blank";
      dir.rel = "noopener noreferrer";
    } else dir.setAttribute("aria-disabled", "true");
    actions.append(detail, ticket, dir);
    body.appendChild(actions);

    const rel = el("div", "related");
    rel.appendChild(el("h4", null, "Benzer etkinlikler"));
    const rl = el("div");
    rl.appendChild(el("p", "muted-small", "Yükleniyor…"));
    rel.appendChild(rl);
    body.appendChild(rel);

    pv.append(bar, hero, body);
    $("listView").hidden = true;
    pv.hidden = false;
    openSheet("full");

    if (fly && hasCoords(e.venue)) focusVenue(e.venue);
    renderMarkers(filtered());
    track(e.id, "view");

    loadDetail(e, desc, ticket);
    loadSimilar(e, rl);
  }

  function focusVenue(v) {
    const m = markerByVenue[v.id];
    const go = () => map.flyTo([v.latitude, v.longitude], Math.max(map.getZoom(), 16), { duration: 0.8 });
    if (m && clusterOk && map.hasLayer(markerLayer) && markerLayer.getVisibleParent(m) !== m) markerLayer.zoomToShowLayer(m, go);
    else go();
  }

  function closePreview() {
    state.previewId = null;
    $("previewView").hidden = true;
    $("listView").hidden = false;
    renderMarkers(filtered());
    renderList();
  }

  async function loadDetail(e, desc, ticket) {
    let d = state.detailCache[e.id];
    if (d === undefined) {
      try {
        d = (await Api.get(`/events/${e.id}`)).data;
      } catch (err) {
        d = null;
      }
      state.detailCache[e.id] = d;
    }
    if (state.previewId !== e.id) return;
    desc.classList.remove("loading");
    desc.textContent = d && d.description ? d.description : d ? "Bu etkinlik için açıklama yok." : "Açıklama alınamadı.";
    if (d && d.source_url && /^https?:\/\//i.test(d.source_url)) {
      ticket.href = d.source_url;
      ticket.target = "_blank";
      ticket.rel = "noopener noreferrer";
      ticket.removeAttribute("aria-disabled");
      ticket.onclick = () => track(e.id, "ticket_click");
    }
  }

  async function loadSimilar(e, box) {
    let items = state.similarCache[e.id];
    if (items === undefined) {
      try {
        items = (await Api.get(`/events/${e.id}/similar?limit=4`)).data;
      } catch (err) {
        items = null;
      }
      state.similarCache[e.id] = items;
    }
    if (state.previewId !== e.id) return;
    box.textContent = "";
    if (!items || !items.length) {
      box.appendChild(el("p", "muted-small", items ? "Benzer etkinlik bulunamadı." : "Benzer etkinlikler alınamadı."));
      return;
    }
    items.forEach((it) => {
      const s = it.event;
      if (!state.events.find((x) => x.id === s.id) && !state.extra[s.id]) {
        s._district = districtOfEvent(s);
        if (s._district && hasCoords(s.venue)) assignMah(s, s._district);
        state.extra[s.id] = s;
      }
      const b = el("button", "rel-item");
      const t = el("div", "rel-text");
      t.append(el("p", "rel-title", s.title), el("p", "rel-sub", `${dayLabel(s.start_date)}${s.venue ? " · " + s.venue.name : ""} · ${it.reason}`));
      b.append(t, icon("arrow-right"));
      b.onclick = () => openPreview(s.id, true);
      box.appendChild(b);
    });
  }

  // Öneri motoruna sinyal (sadece giriş yapılmışsa)
  function track(eventId, type) {
    if (!user) return Promise.resolve();
    return Api.post("/interactions", { event_id: eventId, type: type }).catch(() => {});
  }

  // ---------- arama (doğal dil, İrem'in /search ucu) ----------
  const searchInput = $("searchInput");
  const clearBtn = $("clearSearchBtn");
  let searchTimer;
  let searchSeq = 0;
  searchInput.addEventListener("input", () => {
    clearBtn.hidden = !searchInput.value;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(runSearch, 400);
  });
  searchInput.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") {
      clearTimeout(searchTimer);
      runSearch();
    }
  });
  clearBtn.onclick = () => {
    searchInput.value = "";
    clearBtn.hidden = true;
    runSearch();
  };

  async function runSearch() {
    const q = searchInput.value.trim();
    const seq = ++searchSeq;
    if (!q) {
      state.searchIds = null;
      state.parsed = null;
      renderParsed();
      refresh();
      return;
    }
    try {
      let res = state.searchCache.get(q);
      if (!res) {
        res = await Api.get("/search?" + new URLSearchParams({ q: q, limit: "100" }));
        state.searchCache.set(q, res);
      }
      if (seq !== searchSeq) return;
      state.searchIds = new Set(res.data.map((e) => e.id));
      state.parsed = res.meta && res.meta.parsed_filters;
      renderParsed();
      refresh();
    } catch (err) {
      if (seq === searchSeq) setStatus(err.message || "Arama yapılamadı", true, 4000);
    }
  }

  function renderParsed() {
    const box = $("parsedHint");
    const p = state.parsed;
    box.textContent = "";
    if (!p || !state.searchIds) {
      box.hidden = true;
      return;
    }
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
    if (p.price_min != null) parts.push(`en az ₺${Math.round(p.price_min)}`);
    if (p.keywords) parts.push(`"${p.keywords}"`);
    const shown = state.events.filter((e) => state.searchIds.has(e.id)).length;
    box.append(parts.length ? "Anlaşılan: " : "Arama: ", el("b", null, parts.length ? parts.join(" · ") : searchInput.value.trim()), ` → ${plural(shown, "sonuç")}`);
    box.hidden = false;
  }

  // ---------- durum mesajı ----------
  let statusTimer;
  function setStatus(text, isError, hideAfter) {
    const s = $("mapStatus");
    clearTimeout(statusTimer);
    s.textContent = text || "";
    s.hidden = !text;
    s.classList.toggle("error", !!isError);
    if (text && hideAfter) statusTimer = setTimeout(() => (s.hidden = true), hideAfter);
  }

  // ---------- panel açma/kapama (tablet ve mobil) ----------
  const body = document.body;
  const mqTablet = window.matchMedia("(max-width: 1180px)");
  const mqMobile = window.matchMedia("(max-width: 760px)");
  const afterLayout = () => setTimeout(() => map.invalidateSize({ pan: false }), 340);

  function setFiltersOpen(open) {
    if (mqTablet.matches) {
      body.classList.toggle("filters-open", open);
      $("backdrop").hidden = !open;
    } else {
      body.classList.toggle("filters-hidden", !open);
      afterLayout();
    }
    $("filtersToggle").setAttribute("aria-expanded", String(open));
  }
  const filtersShown = () => (mqTablet.matches ? body.classList.contains("filters-open") : !body.classList.contains("filters-hidden"));
  $("filtersToggle").onclick = () => setFiltersOpen(!filtersShown());
  $("closeFiltersBtn").onclick = () => setFiltersOpen(false);
  $("applyFiltersBtn").onclick = () => {
    setFiltersOpen(false);
    openSheet("half");
  };
  $("backdrop").onclick = () => setFiltersOpen(false);
  function syncFiltersAria() {
    $("filtersToggle").setAttribute("aria-expanded", String(filtersShown()));
    if (!mqTablet.matches) $("backdrop").hidden = true;
    map.invalidateSize({ pan: false });
  }
  mqTablet.addEventListener("change", syncFiltersAria);
  mqMobile.addEventListener("change", syncFiltersAria);

  $("collapseListBtn").onclick = () => {
    body.classList.add("list-collapsed");
    $("openListBtn").hidden = false;
    afterLayout();
  };
  $("openListBtn").onclick = () => {
    body.classList.remove("list-collapsed");
    $("openListBtn").hidden = true;
    afterLayout();
  };
  // Mobil alt liste: peek (sadece başlık) / half (haritanın altı) / full
  function sheetState() {
    return body.classList.contains("sheet-open") ? "full" : body.classList.contains("sheet-half") ? "half" : "peek";
  }
  function setSheet(st) {
    body.classList.toggle("sheet-open", st === "full");
    body.classList.toggle("sheet-half", st === "half");
    $("sheetHandle").setAttribute("aria-expanded", String(st !== "peek"));
  }
  function openSheet(st) {
    if (mqMobile.matches) setSheet(st || "half");
    else if (st !== "peek" && body.classList.contains("list-collapsed")) $("openListBtn").onclick();
  }
  $("sheetHandle").onclick = () => setSheet({ peek: "half", half: "full", full: "peek" }[sheetState()]);

  document.addEventListener("keydown", (ev) => {
    if (ev.key !== "Escape" || ev.target === searchInput) return;
    if (mqTablet.matches && body.classList.contains("filters-open")) setFiltersOpen(false);
    else if (state.previewId) closePreview();
    else if (mqMobile.matches && sheetState() !== "peek") setSheet("peek");
    else goUp();
  });

  // ---------- kontroller ----------
  $("recenterBtn").onclick = goAll;
  $("zoomInBtn").onclick = () => map.zoomIn();
  $("zoomOutBtn").onclick = () => map.zoomOut();

  // ---------- genel yenileme ----------
  function refresh(opts) {
    const o = Object.assign({ list: true, markers: true }, opts);
    const list = filtered();
    state.counts = computeCounts(list);
    renderCategories();
    renderDates();
    renderExtras();
    renderFilterMeta();
    renderDataNote();
    renderCrumbs();
    if (o.markers) renderMarkers(list);
    restyleAreas();
    if (o.list) {
      if (state.previewId && findEvent(state.previewId)) {
        renderListHead(sortList(list.filter(inScopeEvent)));
      } else {
        state.previewId = null;
        $("previewView").hidden = true;
        $("listView").hidden = false;
        renderList();
      }
    }
    if (state.parsed) renderParsed();
  }

  // ---------- veri ----------
  async function loadAllEvents() {
    const from = G.startOfDay(new Date()).toISOString();
    const all = [];
    for (let page = 1; page <= 30; page++) {
      const res = await Api.get("/search?" + new URLSearchParams({ date_from: from, limit: "100", page: String(page) }));
      all.push(...res.data);
      if (all.length >= res.meta.total || !res.data.length) break;
    }
    all.forEach((e) => {
      if (e.venue) {
        e.venue.latitude = e.venue.latitude == null ? null : Number(e.venue.latitude);
        e.venue.longitude = e.venue.longitude == null ? null : Number(e.venue.longitude);
      }
      e._district = districtOfEvent(e);
      e._mah = null;
      e._mahName = null;
    });
    return all;
  }

  function applyRecs(items) {
    state.recs = {};
    state.recRank = {};
    items.forEach((r, i) => {
      state.recs[r.event.id] = { reason: r.reason, score: r.score };
      state.recRank[r.event.id] = i;
    });
  }

  // Popüler: öneri motorunun giriş yapılmamış (cold start) hâli kaydedilme sayısını kullanır;
  // gerekçesi "Şu sıralar popüler" olanlar en az bir kullanıcının kaydettiği etkinliklerdir.
  function applyPopular(items) {
    state.popularIds = new Set(items.filter((r) => /popüler/i.test(r.reason)).map((r) => r.event.id));
    state.popularKnown = true;
  }

  async function loadRecommendations() {
    try {
      const res = await Api.get("/recommendations?limit=50");
      applyRecs(res.data);
      if (!user) applyPopular(res.data);
    } catch (err) {
      applyRecs([]);
    }
    if (user) {
      try {
        const r = await fetch(Api.BASE + "/recommendations?limit=50"); // oturumsuz istek: herkes için popülerlik
        if (r.ok) applyPopular((await r.json()).data || []);
      } catch (err) {
        /* popüler filtresi devre dışı kalır */
      }
    }
  }

  async function loadData() {
    state.loaded = false;
    state.loadFailed = false;
    refresh();
    if (location.protocol === "file:") {
      state.loadFailed = true;
      setStatus("Sayfa file:// ile açıldı; backend'e bağlanmak için http://localhost üzerinden aç.", true);
      refresh();
      return;
    }
    try {
      const [cats, events] = await Promise.all([Api.get("/categories"), loadAllEvents(), loadRecommendations()]);
      state.categories = cats.data;
      state.events = events;
      state.loaded = true;
      setStatus("");
      // mahalle verisi zaten yüklüyse yeni etkinliklere ata
      events.forEach((e) => {
        if (e._district && hasCoords(e.venue) && mahData[e._district] && mahData[e._district].status === "ready") assignMah(e, e._district);
      });
    } catch (err) {
      state.loadFailed = true;
      setStatus(err && err.message ? `Etkinlikler yüklenemedi: ${err.message}` : "Etkinlikler yüklenemedi.", true, 6000);
    }
    refresh();
    if (state.searchIds) runSearch();
  }

  // ---------- başlat ----------
  RotaIcons.render();
  if (mqTablet.matches) $("filtersToggle").setAttribute("aria-expanded", "false");
  else $("filtersToggle").setAttribute("aria-expanded", "true");
  if (placesOn) {
    map.fitBounds(placesBounds(), Object.assign({ animate: false }, fitPadding()));
  }
  syncMarkerZoom();
  refresh();
  loadData();
})();
