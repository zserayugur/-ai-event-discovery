/* Harita görünümü (İrem): gerçek /api/search verisiyle çalışır.
 * Palet/yapı frontend/prototypes/harita-uydu.html'den (Seray) alındı. */
(function () {
  const CATEGORY_COLORS = {
    konser: "--c-konser",
    tiyatro: "--c-tiyatro",
    sinema: "--c-sinema",
    bale: "--c-bale",
    sergi: "--c-sergi",
  };
  const DATE_PRESETS = [
    { id: "all", name: "Tümü" },
    { id: "today", name: "Bugün" },
    { id: "tomorrow", name: "Yarın" },
    { id: "weekend", name: "Bu hafta sonu" },
    { id: "week", name: "Bu hafta" },
    { id: "month", name: "Bu ay" },
  ];
  const MONTHS = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];

  const cssVar = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const colorFor = (categoryName) => cssVar(CATEGORY_COLORS[categoryName] || "--c-default");

  function dayBounds(d) {
    const start = new Date(d);
    start.setHours(0, 0, 0, 0);
    const end = new Date(start);
    end.setDate(end.getDate() + 1);
    end.setMilliseconds(-1);
    return [start, end];
  }

  function rangeFor(presetId) {
    const now = new Date();
    if (presetId === "today") return dayBounds(now);
    if (presetId === "tomorrow") {
      const t = new Date(now);
      t.setDate(t.getDate() + 1);
      return dayBounds(t);
    }
    if (presetId === "weekend") {
      const daysUntilSaturday = (6 - now.getDay()) % 7;
      const sat = new Date(now);
      sat.setDate(sat.getDate() + daysUntilSaturday);
      const sun = new Date(sat);
      sun.setDate(sun.getDate() + 1);
      return [dayBounds(sat)[0], dayBounds(sun)[1]];
    }
    if (presetId === "week") {
      const daysUntilSunday = (7 - now.getDay()) % 7;
      const sun = new Date(now);
      sun.setDate(sun.getDate() + daysUntilSunday);
      return [dayBounds(now)[0], dayBounds(sun)[1]];
    }
    if (presetId === "month") {
      const start = dayBounds(now)[0];
      const nextMonth = new Date(now.getFullYear(), now.getMonth() + 1, 1);
      nextMonth.setMilliseconds(-1);
      return [start, nextMonth];
    }
    return [null, null];
  }

  function formatPrice(price) {
    return price === null || price === undefined || price === 0 ? "Ücretsiz" : `${price} ₺`;
  }

  function formatDate(iso) {
    const d = new Date(iso);
    const time = d.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
    return `${d.getDate()} ${MONTHS[d.getMonth()]}, ${time}`;
  }

  const state = { categories: [], categoryId: null, dateId: "all", q: "", events: [], selectedId: null };

  // ---------- Harita ----------
  const map = L.map("map", { zoomControl: true, minZoom: 8, maxZoom: 19 }).setView([39.93, 32.82], 11);
  const esri = (svc, opts = {}) =>
    L.tileLayer(`https://server.arcgisonline.com/ArcGIS/rest/services/${svc}/MapServer/tile/{z}/{y}/{x}`, {
      maxZoom: 19,
      ...opts,
    });
  const esriAttr = "Esri, HERE, Garmin, © OpenStreetMap katkıcıları";
  const dark = esri("World_Street_Map", { className: "dark-tiles", attribution: esriAttr }).addTo(map);
  const streetMap = esri("World_Street_Map", { attribution: esriAttr });
  const sat = L.layerGroup([
    esri("World_Imagery", { attribution: "Esri, Maxar, Earthstar Geographics" }),
    esri("Reference/World_Boundaries_and_Places", { pane: "overlayPane" }),
  ]);
  L.control.layers({ "Koyu harita": dark, "Sokak haritası": streetMap, Uydu: sat }, null, { position: "topright" }).addTo(map);

  const districtLayer = L.geoJSON(window.ANKARA_DISTRICTS, {
    style: () => ({ color: "#7EA8F2", weight: 2, opacity: 0.55, dashArray: "6 4", fillOpacity: 0 }),
    onEachFeature: (f, layer) => {
      layer.bindTooltip(f.properties.name, { permanent: true, direction: "center", className: "dist-label" });
      layer.on("click", () => map.flyToBounds(layer.getBounds(), { duration: 0.6 }));
    },
  }).addTo(map);
  map.on("zoomend", () => {
    const z = map.getZoom();
    map.getContainer().classList.toggle("z-high", z >= 16);
    districtLayer.eachLayer((l) => {
      const t = l.getTooltip();
      if (t) t.setOpacity(z <= 13 ? 1 : 0);
    });
  });

  const pinLayer = L.layerGroup().addTo(map);
  const body = document.getElementById("body");
  const statusEl = document.getElementById("mapStatus");
  const setStatus = (t) => {
    statusEl.textContent = t || "";
    statusEl.hidden = !t;
  };

  function buildPins() {
    pinLayer.clearLayers();
    const byVenue = {};
    const withoutVenue = [];
    state.events.forEach((e) => {
      if (e.venue && e.venue.latitude != null && e.venue.longitude != null) {
        (byVenue[e.venue.id] = byVenue[e.venue.id] || []).push(e);
      } else {
        withoutVenue.push(e);
      }
    });
    state.withoutVenueCount = withoutVenue.length;

    Object.values(byVenue).forEach((evs) => {
      const main = evs[0];
      const sel = evs.some((e) => e.id === state.selectedId);
      const n = evs.length;
      const size = n > 1 ? 22 : 16;
      const icon = L.divIcon({
        className: "venue",
        iconSize: [size, size],
        iconAnchor: [size / 2, size / 2],
        html: `<div class="pin ${sel ? "sel" : ""}" style="width:${size}px;height:${size}px;background:${colorFor(main.category.name)}">${n > 1 ? n : ""}</div><span class="venue-name">${main.venue.name}</span>`,
      });
      const mk = L.marker([main.venue.latitude, main.venue.longitude], { icon, riseOnHover: true }).bindTooltip(
        evs.map((e) => `<b>${e.title}</b>`).join("<br>") + `<br><span style="opacity:.7">${main.venue.name}</span>`,
        { direction: "top", offset: [0, -size / 2 - 2], className: "ev-tip" }
      );
      mk.on("click", () => (n === 1 ? select(evs[0].id, true) : renderVenueList(main.venue.name, evs)));
      mk.addTo(pinLayer);
    });
  }

  // ---------- Panel ----------
  function chip(label, pressed, onClick, color) {
    const b = document.createElement("button");
    b.className = "chip";
    b.setAttribute("aria-pressed", pressed);
    if (color) {
      const d = document.createElement("span");
      d.className = "dot";
      d.style.background = `var(${color})`;
      b.appendChild(d);
    }
    b.append(label);
    b.onclick = onClick;
    return b;
  }

  function renderFilters() {
    const c = document.getElementById("cats");
    c.innerHTML = "";
    c.appendChild(
      chip("Hepsi", state.categoryId === null, () => {
        state.categoryId = null;
        loadEvents();
      })
    );
    state.categories.forEach((cat) =>
      c.appendChild(
        chip(
          cat.name,
          state.categoryId === cat.id,
          () => {
            state.categoryId = cat.id;
            loadEvents();
          },
          CATEGORY_COLORS[cat.name] || "--c-default"
        )
      )
    );

    const d = document.getElementById("dates");
    d.innerHTML = "";
    DATE_PRESETS.forEach((p) =>
      d.appendChild(
        chip(p.name, state.dateId === p.id, () => {
          state.dateId = p.id;
          loadEvents();
        })
      )
    );
  }

  function row(e) {
    const li = document.createElement("button");
    li.className = "row";
    const d = new Date(e.start_date);
    li.innerHTML = `<div class="date"><span class="d">${d.getDate()}</span><span class="m">${MONTHS[d.getMonth()]}</span></div>
      <div style="min-width:0"><div class="cat" style="color:${colorFor(e.category.name)}"><span class="dot" style="background:${colorFor(e.category.name)}"></span>${e.category.name}</div>
      <p class="t"></p><div class="sub"></div></div>`;
    li.querySelector(".t").textContent = e.title;
    li.querySelector(".sub").textContent = (e.venue ? e.venue.name + " · " : "") + formatPrice(e.price);
    li.onclick = () => select(e.id, true);
    return li;
  }

  function renderList() {
    if (state.selectedId !== null) {
      const ev = state.events.find((e) => e.id === state.selectedId);
      if (ev) return renderDetail(ev);
    }
    body.innerHTML = "";
    const meta = document.createElement("div");
    meta.className = "meta";
    meta.innerHTML = `<strong>${state.events.length}</strong> etkinlik`;
    body.appendChild(meta);
    if (state.withoutVenueCount) {
      const note = document.createElement("div");
      note.className = "meta";
      note.textContent = `${state.withoutVenueCount} etkinlik mekân konumu olmadığı için haritada gösterilemiyor.`;
      body.appendChild(note);
    }
    if (!state.events.length) {
      body.insertAdjacentHTML("beforeend", '<div class="empty">Filtrelere uyan etkinlik bulunamadı.</div>');
      return;
    }
    const ul = document.createElement("ul");
    ul.className = "list";
    state.events.forEach((e) => ul.appendChild(row(e)));
    body.appendChild(ul);
  }

  function renderVenueList(venueName, evs) {
    body.innerHTML = "";
    const back = document.createElement("button");
    back.className = "back";
    back.textContent = "← Listeye dön";
    back.onclick = renderList;
    const meta = document.createElement("div");
    meta.className = "meta";
    meta.innerHTML = `<strong>${evs.length}</strong> etkinlik · ${venueName}`;
    const ul = document.createElement("ul");
    ul.className = "list";
    evs.forEach((e) => ul.appendChild(row(e)));
    body.append(back, meta, ul);
  }

  function renderDetail(e) {
    body.innerHTML = "";
    const w = document.createElement("div");
    w.className = "detail";
    w.innerHTML = `<button class="back">← Listeye dön</button>
      ${e.image_url ? `<img src="${e.image_url}" alt="">` : ""}
      <div class="cat" style="color:${colorFor(e.category.name)}"><span class="dot" style="background:${colorFor(e.category.name)}"></span>${e.category.name}</div>
      <h2></h2><dl></dl><p></p>`;
    w.querySelector("h2").textContent = e.title;
    const dl = w.querySelector("dl");
    const rows = [
      ["Ne zaman", formatDate(e.start_date)],
      ["Mekân", e.venue ? e.venue.name : "Belirtilmemiş"],
      ["Nerede", e.venue && e.venue.address ? e.venue.address : "—"],
      ["Bilet", formatPrice(e.price)],
    ];
    rows.forEach(([k, v]) => {
      const dt = document.createElement("dt");
      dt.textContent = k;
      const dd = document.createElement("dd");
      dd.textContent = v;
      dl.append(dt, dd);
    });
    w.querySelector("p").textContent = e.description || "";
    if (e.source_url) {
      const a = document.createElement("a");
      a.className = "ticket-link";
      a.href = e.source_url;
      a.target = "_blank";
      a.rel = "noopener";
      a.textContent = "Bilete git";
      w.appendChild(a);
    }
    w.querySelector(".back").onclick = () => {
      state.selectedId = null;
      buildPins();
      renderList();
    };
    body.appendChild(w);
  }

  function select(id, fly) {
    state.selectedId = id;
    buildPins();
    renderDetail(state.events.find((e) => e.id === id));
    const ev = state.events.find((e) => e.id === id);
    if (fly && ev && ev.venue) {
      map.flyTo([ev.venue.latitude, ev.venue.longitude], Math.max(map.getZoom(), 16), { duration: 0.6 });
    }
  }

  // ---------- Veri ----------
  async function loadEvents() {
    setStatus("Yükleniyor…");
    const params = new URLSearchParams({ limit: "100" });
    if (state.categoryId !== null) params.set("category_id", state.categoryId);
    if (state.q) params.set("q", state.q);
    const [from, to] = rangeFor(state.dateId);
    if (from) params.set("date_from", from.toISOString());
    if (to) params.set("date_to", to.toISOString());

    try {
      const res = await Api.get("/search?" + params.toString());
      state.events = res.data;
      setStatus("");
    } catch (err) {
      setStatus(err instanceof Api.ApiError ? err.message : "Etkinlikler yüklenemedi.");
      state.events = [];
    }
    state.selectedId = null;
    buildPins();
    renderList();
  }

  let searchTimer;
  document.getElementById("q").addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.q = e.target.value.trim();
      loadEvents();
    }, 350);
  });

  (async function init() {
    try {
      const res = await Api.get("/categories");
      state.categories = res.data;
    } catch (err) {
      state.categories = [];
    }
    renderFilters();
    loadEvents();
  })();
})();
