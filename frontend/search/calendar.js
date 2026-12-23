/* Takvim görünümü (İrem): /api/search üzerinden ay bazlı etkinlikleri çeker.
   "Benim takvimim" modu /users/me/calendar'ı (favoriler + grupların seçtiği etkinlikler)
   çekip ay/kategori/arama'ya göre istemci tarafında süzer (uç nokta tarih filtresi
   desteklemiyor). Kendi müsaitliklerimiz ve etkinliğin hangi gruptan geldiği
   /users/me/group-calendar'dan gelir (Seray). */
(function () {
  // Kategori renkleri harita sayfasıyla aynı (css/rota-theme.css)
  const CATEGORY_COLORS = {
    konser: "#C84B31",
    tiyatro: "#7C3AED",
    sinema: "#0F766E",
    bale: "#BE185D",
    sergi: "#B45309",
  };
  const DEFAULT_COLOR = "#64616E";
  const WEEKDAYS = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"];
  const MONTHS = [
    "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
  ];
  const colorFor = (name) => CATEGORY_COLORS[name] || DEFAULT_COLOR;
  // innerHTML'e giren dış metinler (başlık, mekân, kategori adı) kaçışlanır
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const dateKey = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

  const state = {
    view: new Date(),       // ayın herhangi bir günü
    selectedKey: null,
    categoryId: null,
    categories: [],
    q: "",
    mode: "all",             // "all" (tüm etkinlikler) | "mine" (benim takvimim: favoriler + gruplar)
    eventsByDay: {},         // "YYYY-MM-DD" -> [event, ...]
    availabilityByDay: {},   // "YYYY-MM-DD" -> [{ from, to, group_name }, ...] (sadece "mine")
    groupsByEvent: {},       // etkinlik id -> [grup adı, ...] (sadece "mine")
  };

  function monthBounds(view) {
    const start = new Date(view.getFullYear(), view.getMonth(), 1);
    const end = new Date(view.getFullYear(), view.getMonth() + 1, 0, 23, 59, 59, 999);
    return [start, end];
  }

  function addToDay(e) {
    const key = dateKey(new Date(e.start_date));
    (state.eventsByDay[key] = state.eventsByDay[key] || []).push(e);
  }

  async function loadMonthAll(start, end) {
    const baseParams = {
      limit: "100",
      date_from: start.toISOString(),
      date_to: end.toISOString(),
    };
    if (state.categoryId !== null) baseParams.category_id = String(state.categoryId);
    if (state.q) baseParams.q = state.q;

    // Yoğun aylarda (100'den fazla etkinlik) tek istek yetmiyor; ayın
    // tamamı gelene kadar sayfa sayfa çekiyoruz (bkz. meta.total).
    let page = 1;
    let total = Infinity;
    const all = [];
    while (all.length < total) {
      const params = new URLSearchParams({ ...baseParams, page: String(page) });
      const res = await Api.get("/search?" + params.toString());
      total = res.meta.total;
      if (res.data.length === 0) break;
      all.push(...res.data);
      page += 1;
    }
    all.forEach(addToDay);
  }

  async function loadMonthMine(start, end) {
    // /users/me/calendar tarih/kategori/kelime filtresi desteklemiyor;
    // tamamını çekip ay/kategori/arama'ya göre burada süzüyoruz.
    // Kişisel etkinlik sayısı normalde az olduğundan bu, /search'teki sayfalama kadar
    // maliyetli değil.
    const groups = (await Api.get("/users/me/group-calendar")).data;
    groups.events.forEach((e) => {
      (state.groupsByEvent[e.event_id] = state.groupsByEvent[e.event_id] || []).push(e.group_name);
    });
    groups.availability.forEach((a) => {
      CalendarDays.splitByDay(a.start, a.end).forEach((part) => {
        (state.availabilityByDay[part.key] = state.availabilityByDay[part.key] || []).push({ ...part, group_name: a.group_name });
      });
    });

    let page = 1;
    let total = Infinity;
    const all = [];
    while (all.length < total) {
      const res = await Api.get(`/users/me/calendar?page=${page}&limit=100`);
      total = res.meta.total;
      if (res.data.length === 0) break;
      all.push(...res.data);
      page += 1;
    }
    const q = state.q.toLocaleLowerCase("tr-TR");
    all
      .filter((e) => {
        const d = new Date(e.start_date);
        if (d < start || d > end) return false;
        if (state.categoryId !== null && e.category.id !== state.categoryId) return false;
        if (q && !e.title.toLocaleLowerCase("tr-TR").includes(q)) return false;
        return true;
      })
      .forEach(addToDay);
  }

  async function loadMonth() {
    const [start, end] = monthBounds(state.view);
    state.eventsByDay = {};
    state.availabilityByDay = {};
    state.groupsByEvent = {};

    if (state.mode === "mine" && !Api.isLoggedIn()) {
      return; // refresh() sonrasında renderDayPanel giriş mesajını gösterir
    }

    try {
      if (state.mode === "mine") {
        await loadMonthMine(start, end);
      } else {
        await loadMonthAll(start, end);
      }
    } catch (err) {
      document.getElementById("dayTitle").textContent = "Etkinlikler yüklenemedi.";
    }
  }

  function renderWeekdays() {
    const el = document.getElementById("weekdays");
    el.innerHTML = WEEKDAYS.map((d) => `<div>${d}</div>`).join("");
  }

  function renderGrid() {
    document.getElementById("monthLabel").textContent = `${MONTHS[state.view.getMonth()]} ${state.view.getFullYear()}`;
    const grid = document.getElementById("grid");
    grid.innerHTML = "";

    const first = new Date(state.view.getFullYear(), state.view.getMonth(), 1);
    const startOffset = (first.getDay() + 6) % 7; // Pazartesi=0
    const daysInMonth = new Date(state.view.getFullYear(), state.view.getMonth() + 1, 0).getDate();
    const today = dateKey(new Date());

    for (let i = 0; i < startOffset; i++) {
      grid.appendChild(dayCell(null));
    }
    for (let d = 1; d <= daysInMonth; d++) {
      const date = new Date(state.view.getFullYear(), state.view.getMonth(), d);
      grid.appendChild(dayCell(date, dateKey(date) === today));
    }
  }

  function dayCell(date, isToday) {
    const cell = document.createElement("div");
    cell.className = "day" + (date ? "" : " outside") + (isToday ? " today" : "");
    if (!date) return cell;

    const key = dateKey(date);
    if (key === state.selectedKey) cell.classList.add("selected");
    const events = state.eventsByDay[key] || [];
    const dots = events
      .slice(0, 6)
      .map((e) => `<span class="dot" style="background:${colorFor(e.category.name)}"></span>`)
      .join("");
    const more = events.length > 6 ? `<span class="more">+${events.length - 6}</span>` : "";
    if (state.availabilityByDay[key]) cell.classList.add("has-free");
    const free = state.availabilityByDay[key] ? '<span class="free">Müsait</span>' : "";
    cell.innerHTML = `<span class="num">${date.getDate()}</span><div class="dots">${dots}${more}</div>${free}`;
    cell.onclick = () => {
      state.selectedKey = key;
      renderGrid();
      renderDayPanel();
    };
    return cell;
  }

  function renderDayPanel() {
    const title = document.getElementById("dayTitle");
    const list = document.getElementById("dayList");
    if (state.mode === "mine" && !Api.isLoggedIn()) {
      title.textContent = "Benim takvimim";
      list.innerHTML = '<li class="empty">Takvimini görmek için <a href="../user/login.html">giriş yap</a>.</li>';
      return;
    }
    if (!state.selectedKey) {
      title.textContent = "Bir gün seçin";
      list.innerHTML = "";
      return;
    }
    const [y, m, d] = state.selectedKey.split("-").map(Number);
    title.textContent = `${d} ${MONTHS[m - 1]} ${y}`;
    const events = (state.eventsByDay[state.selectedKey] || []).sort((a, b) => a.start_date.localeCompare(b.start_date));
    const availability = (state.availabilityByDay[state.selectedKey] || [])
      .map((a) => `<li class="availability">
          <span class="time">${CalendarDays.clock(a.from)}</span>
          <span class="cat-dot"></span>
          <div>
            <a href="../events/group-planner.html">Müsaitsin (${CalendarDays.clock(a.from)}–${CalendarDays.clock(a.to)})</a>
            <div class="venue">${esc(a.group_name)} grubu</div>
          </div>
        </li>`)
      .join("");
    if (!events.length) {
      list.innerHTML = availability || '<li class="empty">Bu gün için etkinlik yok.</li>';
      return;
    }
    list.innerHTML = availability + events
      .map((e) => {
        const time = new Date(e.start_date).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
        const venue = e.venue ? e.venue.name : "";
        const groups = (state.groupsByEvent[e.id] || []).map((name) => `<div class="venue group">★ ${esc(name)} grubuyla</div>`).join("");
        return `<li>
          <span class="time">${time}</span>
          <span class="cat-dot" style="background:${colorFor(e.category.name)}"></span>
          <div>
            <a href="../events/detail.html?id=${encodeURIComponent(e.id)}">${esc(e.title)}</a>
            <div class="venue">${esc(venue)}</div>${groups}
          </div>
        </li>`;
      })
      .join("");
  }

  function renderCategoryChips() {
    const el = document.getElementById("cats");
    el.innerHTML = "";
    const allBtn = document.createElement("button");
    allBtn.className = "chip";
    allBtn.setAttribute("aria-pressed", state.categoryId === null);
    allBtn.textContent = "Hepsi";
    allBtn.onclick = () => {
      state.categoryId = null;
      refresh();
    };
    el.appendChild(allBtn);
    state.categories.forEach((cat) => {
      const b = document.createElement("button");
      b.className = "chip";
      b.setAttribute("aria-pressed", state.categoryId === cat.id);
      b.innerHTML = `<span class="dot" style="background:${colorFor(cat.name)}"></span>${esc(cat.name.charAt(0).toLocaleUpperCase("tr-TR") + cat.name.slice(1))}`;
      b.onclick = () => {
        state.categoryId = cat.id;
        refresh();
      };
      el.appendChild(b);
    });
  }

  async function refresh() {
    renderCategoryChips();
    await loadMonth();
    renderGrid();
    renderDayPanel();
  }

  document.getElementById("prevMonth").onclick = () => {
    state.view = new Date(state.view.getFullYear(), state.view.getMonth() - 1, 1);
    refresh();
  };
  document.getElementById("nextMonth").onclick = () => {
    state.view = new Date(state.view.getFullYear(), state.view.getMonth() + 1, 1);
    refresh();
  };
  document.getElementById("todayBtn").onclick = () => {
    state.view = new Date();
    state.selectedKey = dateKey(new Date());
    refresh();
  };

  function setMode(mode) {
    if (state.mode === mode) return;
    state.mode = mode;
    document.getElementById("viewModeAllBtn").setAttribute("aria-pressed", String(mode === "all"));
    document.getElementById("viewModeMineBtn").setAttribute("aria-pressed", String(mode === "mine"));
    refresh();
  }
  document.getElementById("viewModeAllBtn").onclick = () => setMode("all");
  document.getElementById("viewModeMineBtn").onclick = () => setMode("mine");

  let searchTimer;
  document.getElementById("q").addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.q = e.target.value.trim();
      refresh();
    }, 350);
  });

  (async function init() {
    renderWeekdays();
    try {
      const res = await Api.get("/categories");
      state.categories = res.data;
    } catch (err) {
      state.categories = [];
    }
    state.selectedKey = dateKey(new Date());
    await refresh();
  })();
})();
