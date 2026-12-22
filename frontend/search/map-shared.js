/* Ortak harita görünümü (Seray).
 * Harita sayfası (search/map.js) ve ana sayfadaki harita (home.js) aynı altlığı, aynı ilçe yoğunluk
 * renklerini, aynı mekân işaretini ve aynı küme (markercluster) stilini buradan alır.
 * Stiller: search/map-shared.css. Yoğunluk sınıfı: search/map-geo.js (MapGeo.densityClass).
 *
 *   const layer = RotaMapKit.addBasemap(map);            // OpenFreeMap liberty, sadeleştirilmiş
 *   RotaMapKit.districtStyle(cls, { selected, hover, dim })  // ilçe poligonu stili
 *   RotaMapKit.venueMarker(venue, { color, count, active, dim, demo })
 *   const markers = RotaMapKit.clusterGroup();           // markercluster yoksa düz layerGroup
 *   RotaMapKit.syncZoomClass(map)                         // yakınlaşınca mekân adlarını göster
 */
(function () {
  const LABEL_ZOOM = 15; // mekân adları bu zoomdan sonra görünür
  const MARKER_ZOOM = 10; // il geneli görünümde sadece yoğunluk renkleri; mekânlar yakınlaşınca çıkar

  const cssVar = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const esc = (s) =>
    String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

  // Liberty stilini sadeleştir: yollar beyaz, yol numarası tabelaları ve POI simgeleri gizli.
  // Böylece yoğunluk renkleri ve mekân işaretleri öne çıkar.
  function softenBasemap(layer) {
    const gl = layer.getMaplibreMap && layer.getMaplibreMap();
    if (!gl) return;
    const apply = () => {
      (gl.getStyle().layers || []).forEach((ly) => {
        const id = ly.id;
        try {
          if (ly.type === "line" && /road|highway|bridge|tunnel/.test(id) && !/rail|path|track|ferry/.test(id)) {
            gl.setPaintProperty(id, "line-color", /casing/.test(id) ? "#DEDBD5" : "#FFFFFF");
          } else if (ly.type === "symbol" && /shield|poi/.test(id)) {
            gl.setLayoutProperty(id, "visibility", "none");
          }
        } catch (err) {
          /* stil değişmişse o katmanı atla */
        }
      });
    };
    if (gl.isStyleLoaded()) apply();
    else gl.once("load", apply);
  }

  const ESRI_ATTR = "Esri, HERE, Garmin, © OpenStreetMap katkıcıları";

  // Açık altlık: OpenFreeMap "liberty" vektör stili (anahtar gerekmez); MapLibre yoksa Esri sokak.
  function lightBasemap() {
    if (L.maplibreGL) {
      const layer = L.maplibreGL({
        style: "https://tiles.openfreemap.org/styles/liberty",
        attribution: '<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a> © OpenStreetMap katkıcıları',
      });
      // katman her eklendiğinde (altlık değiştirip geri dönünce de) sadeleştir
      layer.on("add", () => softenBasemap(layer));
      return layer;
    }
    return L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 19,
      attribution: ESRI_ATTR,
    });
  }

  function addBasemap(map) {
    const layer = lightBasemap().addTo(map);
    map.getContainer().classList.add("base-light");
    return layer;
  }

  // Yoğunluk renkleri (map-shared.css: --d1..--d5)
  function densityColor(cls) {
    return cls ? cssVar("--d" + cls) : "#FFFFFF";
  }

  // Yakınlaştıkça renkler soluklaşır, altlıktaki sokak/mahalle adları okunur kalır (iki haritada ortak).
  function zoomFade(map) {
    const z = map.getZoom();
    return z <= 9.5 ? 1 : z >= 13 ? 0.4 : 1 - ((z - 9.5) / 3.5) * 0.6;
  }

  // Dolgu saydamlığı (soluklaşma hariç). base: "light" | "sat" | "dark"
  function baseAlpha(base) {
    return base === "sat" ? 0.38 : base === "dark" ? 0.32 : 0.36;
  }

  // İlçe poligonu stili. cls: 0..5 (MapGeo.densityClass). base: "light" | "sat" | "dark"
  function districtStyle(cls, opts) {
    const o = opts || {};
    const base = o.base || "light";
    const alpha = baseAlpha(base);
    const edge = base === "light" ? "#FFFFFF" : "rgba(255,255,255,.85)";
    let fillOpacity = cls ? alpha : base === "light" ? 0 : 0.05;
    if (o.fade != null) fillOpacity *= o.fade; // yakınlaştıkça sokak adları okunabilsin
    if (o.dim) fillOpacity *= 0.35;
    if (o.hideFill) fillOpacity = 0;
    if (o.hover && !o.hideFill) fillOpacity = Math.min(0.85, fillOpacity + 0.18 * (o.fade != null ? o.fade : 1));
    return {
      fillColor: densityColor(cls),
      fillOpacity: fillOpacity,
      color: o.selected ? "#1B1A22" : o.hover ? "#3D3B47" : cls ? edge : "#8E8A99",
      weight: o.selected ? 2.6 : o.hover ? 1.8 : cls ? 1.2 : 0.8,
      opacity: o.selected ? 0.95 : o.hover ? 0.9 : cls ? 0.95 : 0.45,
    };
  }

  // Bir mekân = bir işaret; birden çok etkinlik varsa sayı rozeti
  function venueMarkerHtml(name, o) {
    const cls = "vm" + (o.active ? " is-active" : "") + (o.dim ? " is-dim" : "") + (o.demo ? " is-demo" : "");
    return (
      `<div class="${cls}" style="--c:${esc(o.color)}">` +
      `<span class="core"></span><span class="lbl">${esc(name)}</span>` +
      (o.count > 1 ? `<span class="n">${o.count}</span>` : "") +
      `</div>`
    );
  }

  function venueMarker(venue, opts) {
    const o = Object.assign({ count: 1 }, opts);
    return L.marker([venue.latitude, venue.longitude], {
      icon: L.divIcon({ html: venueMarkerHtml(venue.name, o), className: "vm-wrap", iconSize: [0, 0], iconAnchor: [0, 0] }),
      title: o.title || venue.name,
      keyboard: true,
      zIndexOffset: o.active ? 1000 : o.dim ? 0 : 100,
      evCount: o.count,
    });
  }

  function clusterGroup() {
    if (typeof L.markerClusterGroup !== "function") return L.layerGroup();
    return L.markerClusterGroup({
      showCoverageOnHover: false,
      maxClusterRadius: 46,
      spiderfyOnMaxZoom: true,
      disableClusteringAtZoom: 16,
      chunkedLoading: true,
      iconCreateFunction: (cluster) => {
        const total = cluster.getAllChildMarkers().reduce((s, m) => s + (m.options.evCount || 1), 0);
        const size = total < 10 ? 36 : total < 50 ? 42 : 50;
        return L.divIcon({ html: `<div class="cl">${total}</div>`, className: "cl-wrap", iconSize: [size, size] });
      },
    });
  }

  // Tekerlek/trackpad zoom'u: Leaflet'in kendi tekerlek zoom'u animasyon sürerken gelen kaydırmaları
  // yok sayıyor, trackpad'de zoom takılıyordu. Haritayı scrollWheelZoom: false, zoomSnap: 0 ile kur.
  function smoothWheelZoom(map) {
    let acc = 0, pt = null, raf = 0;
    map.getContainer().addEventListener(
      "wheel",
      (e) => {
        e.preventDefault();
        const px = e.deltaMode === 1 ? e.deltaY * 16 : e.deltaMode === 2 ? e.deltaY * 400 : e.deltaY;
        acc -= px * (e.ctrlKey ? 0.02 : 0.006); // ctrlKey: trackpad'de iki parmakla sıkıştırma
        pt = map.mouseEventToContainerPoint(e);
        if (!raf) raf = requestAnimationFrame(apply);
      },
      { passive: false }
    );
    function apply() {
      raf = 0;
      const step = Math.max(-1, Math.min(1, acc)); // karede en fazla 1 seviye, kalan sonraki kareye
      acc -= step;
      const z = Math.max(map.getMinZoom(), Math.min(map.getMaxZoom(), map.getZoom() + step));
      if (Math.abs(z - map.getZoom()) > 0.001) map.setZoomAround(pt, z, { animate: false });
      if (z <= map.getMinZoom() || z >= map.getMaxZoom()) acc = 0;
      if (Math.abs(acc) > 0.001) raf = requestAnimationFrame(apply);
    }
  }

  function syncZoomClass(map) {
    map.getContainer().classList.toggle("z-high", map.getZoom() >= LABEL_ZOOM);
  }

  window.RotaMapKit = {
    LABEL_ZOOM,
    MARKER_ZOOM,
    softenBasemap,
    lightBasemap,
    addBasemap,
    densityColor,
    zoomFade,
    baseAlpha,
    districtStyle,
    venueMarkerHtml,
    venueMarker,
    clusterGroup,
    syncZoomClass,
    smoothWheelZoom,
  };
})();
