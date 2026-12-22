/* Etkinlik listesi ve detay sayfasının ortak yardımcıları.
 * Harita sayfasındaki hızlı bakış paneliyle (search/map.js) aynı bilgileri aynı biçimde gösterir:
 * kategori rengi, fiyat etiketi, "Bugün • 20:00" tarih yazısı, mekân ve ilçe, görsel ya da renkli kapak.
 * Gerekenler: ../js/ankara-districts.js, ../search/map-geo.js, ../search/map-icons.js
 * Dış kaynaktan gelen metinler innerHTML'e girmez, hep textContent ile yazılır.
 */
(function () {
  "use strict";

  const G = window.MapGeo;
  const MONTHS = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
  const DAYS = ["Paz", "Pzt", "Sal", "Çar", "Per", "Cum", "Cmt"];
  const CATEGORY_COLOR_VARS = { konser: "--c-konser", tiyatro: "--c-tiyatro", sinema: "--c-sinema", bale: "--c-bale", sergi: "--c-sergi" };

  const cssVar = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const catName = (e) => (e.category && typeof e.category === "object" ? e.category.name : e.category) || "";
  const catColor = (name) => cssVar(CATEGORY_COLOR_VARS[String(name || "").toLocaleLowerCase("tr-TR")] || "--c-default") || "#64616E";
  const titleCase = (s) => (s ? s.charAt(0).toLocaleUpperCase("tr-TR") + s.slice(1) : "");
  // Kartlarda uzun açıklamanın tamamı yerine tek cümlesi gösterilir (detay
  // sayfası/önizleme panelleri hâlâ tam açıklamayı gösteriyor, bkz. detail.js/map.js).
  function oneSentence(text, maxLen) {
    maxLen = maxLen || 160;
    const t = String(text || "").replace(/\s+/g, " ").trim();
    if (!t) return "";
    const match = t.match(/^.+?[.!?](?=\s|$)/);
    let sentence = match ? match[0] : t;
    if (sentence.length > maxLen) {
      sentence = sentence.slice(0, maxLen).replace(/\s+\S*$/, "") + "…";
    }
    return sentence;
  }
  const hasCoords = (v) => !!v && v.latitude != null && v.longitude != null && !isNaN(v.latitude) && !isNaN(v.longitude);
  const isDemo = (e) => String(e.source || "").toLowerCase() === "demo";

  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function icon(name, extra) {
    const s = el("span", "ic" + (extra ? " " + extra : ""));
    s.innerHTML = window.RotaIcons ? RotaIcons.svg(name) : ""; // sabit ikon listesi, dış veri değil
    return s;
  }
  function priceInfo(p, soldOut) {
    if (soldOut) return { cls: "soldout", text: "Tükendi" };
    if (p === null || p === undefined) return { cls: "unknown", text: "Fiyat yok" };
    return Number(p) === 0 ? { cls: "free", text: "Ücretsiz" } : { cls: "paid", text: `₺${Math.round(Number(p)).toLocaleString("tr-TR")}` };
  }
  const timeOf = (d) => d.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
  function startOfDay(d) {
    const x = new Date(d);
    x.setHours(0, 0, 0, 0);
    return x;
  }
  function dayLabel(iso) {
    const d = new Date(iso);
    const diff = Math.round((startOfDay(d) - startOfDay(new Date())) / 86400000);
    if (diff === 0) return "Bugün";
    if (diff === 1) return "Yarın";
    return `${DAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]}`;
  }
  const dateLabel = (iso) => `${dayLabel(iso)} • ${timeOf(new Date(iso))}`;

  // İlçe: mekân koordinatı ilçe poligonunun içinde mi; koordinat yoksa adresteki ilçe adı (harita ile aynı)
  const DISTRICTS = (window.ANKARA_DISTRICTS && window.ANKARA_DISTRICTS.features) || [];
  DISTRICTS.forEach((f) => { if (G) f._bbox = G.bboxOf(f.geometry); });
  const districtList = DISTRICTS.map((f) => ({ id: f.properties.id, name: f.properties.name }));
  function districtName(venue) {
    if (!G || !venue) return "";
    let id = null;
    if (hasCoords(venue)) {
      const f = DISTRICTS.find((x) => G.inBbox(venue.longitude, venue.latitude, x._bbox) && G.inGeometry(venue.longitude, venue.latitude, x.geometry));
      id = f ? f.properties.id : null;
    } else {
      id = G.districtFromText(venue.address, districtList);
    }
    const f = DISTRICTS.find((x) => x.properties.id === id);
    return f ? f.properties.name : "";
  }

  // Görsel varsa görsel, yoksa ya da yüklenemezse kategori renginde baş harf
  function thumb(e, cls, big) {
    const box = el("div", cls);
    const color = catColor(catName(e));
    // Görsel yoksa baş harf yerine: kategori renginde zemin + Angora simgesi + kategori adı
    const ph = () => {
      const p = el("div", "thumb-ph" + (big ? " is-big" : ""));
      p.style.background = big
        ? `linear-gradient(135deg, ${color}, ${color}aa 60%, #1B1A22)`
        : `linear-gradient(140deg, ${color}, ${color}b3)`;
      const mark = el("img", "thumb-ph-mark");
      mark.src = "../img/logo/angora-simge.svg";
      mark.alt = "";
      p.appendChild(mark);
      if (!box.classList.contains("rel-thumb")) p.appendChild(el("span", "thumb-ph-label", titleCase(catName(e)) || "Etkinlik"));
      box.prepend(p);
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

  window.EventUI = { el, icon, catName, catColor, titleCase, oneSentence, hasCoords, isDemo, priceInfo, timeOf, dayLabel, dateLabel, districtName, thumb };
})();
