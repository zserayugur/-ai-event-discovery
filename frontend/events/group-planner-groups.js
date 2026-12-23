/* Kayıtlı gruplar, arkadaş davetleri ve grup müsaitliği (events/group-planner.html'deki
 * "Kayıtlı grup" sekmesi). group-planner.js'teki misafir/ad-hoc akıştan ayrı: burada
 * gerçek hesaplar birbirini e-postayla davet eder, her üye kendi hesabından giriş yapıp
 * kendi müsaitliğini girer. Uç noktalar Elifnaz'ın PR #31'i (backend/app/api/routes/groups.py).
 */
(function () {
    "use strict";

    if (!Api.requireLogin("../user/login.html")) {
        return;
    }

    function el(tag, cls, text) {
        const node = document.createElement(tag);
        if (cls) node.className = cls;
        if (text !== undefined && text !== null) node.textContent = text;
        return node;
    }

    function btn(text, cls, handler) {
        const node = el("button", cls, text);
        node.type = "button";
        node.addEventListener("click", handler);
        return node;
    }

    // Backend hata mesajları İngilizce; sitenin geri kalanıyla tutarlı olsun diye
    // bilinen kodlar Türkçeye çevriliyor, bilinmeyenler olduğu gibi gösteriliyor.
    const ERROR_MESSAGES = {
        GROUP_NOT_FOUND: "Grup bulunamadı.",
        GROUP_OWNER_REQUIRED: "Bu işlemi yalnızca grup sahibi yapabilir.",
        SELF_INVITATION: "Kendini davet edemezsin.",
        GROUP_MEMBER_NOT_FOUND: "Bu kişi artık grupta değil.",
        GROUP_OWNER_CANNOT_LEAVE: "Grup sahibi ayrılamaz, istersen grubu silebilirsin.",
        INVITEE_NOT_FOUND: "Bu e-postayla kayıtlı bir kullanıcı yok.",
        ALREADY_GROUP_MEMBER: "Bu kişi zaten grup üyesi.",
        GROUP_FULL: "Grup üye sınırına ulaştı.",
        INVITATION_ALREADY_PENDING: "Bu kişiye zaten bekleyen bir davet var.",
        STALE_INVITATION: "Davet bu sırada değişti, sayfayı yenileyip tekrar dene.",
        INVITATION_ALREADY_RESPONDED: "Bu davete zaten cevap verilmiş.",
        GROUP_WRITE_CONFLICT: "Grup bu sırada değişti, tekrar dene.",
        INVALID_AVAILABILITY: "Girilen saat aralığı geçersiz.",
    };

    function errorText(error) {
        return ERROR_MESSAGES[error.code] || error.message || "Bir şeyler ters gitti.";
    }

    function showError(box, error) {
        box.textContent = errorText(error);
        box.hidden = false;
    }

    function clearError(box) {
        box.hidden = true;
        box.textContent = "";
    }

    const dateFormatter = new Intl.DateTimeFormat("tr-TR", {
        timeZone: "Europe/Istanbul",
        dateStyle: "medium",
        timeStyle: "short",
    });

    function formatDate(value) {
        if (!value) return "Tarih bilinmiyor";
        const date = new Date(value);
        return Number.isFinite(date.getTime()) ? dateFormatter.format(date) : "Tarih bilinmiyor";
    }

    function formatDuration(minutes) {
        const total = Math.round(Number(minutes) || 0);
        const hours = Math.floor(total / 60);
        const rest = total % 60;
        return [hours ? hours + " saat" : "", rest || !hours ? rest + " dakika" : ""].filter(Boolean).join(" ");
    }

    function hasKnownEnd(event) {
        return Boolean(event.end_date) && Date.parse(event.end_date) > Date.parse(event.start_date);
    }

    // Liste ve profil sayfalarıyla aynı kart (../user/event-card.js)
    function createEventCard(event) {
        const card = UserCards.create(event);

        card.body.insertBefore(
            el("p", "gp-card-note", hasKnownEnd(event) ? "Bitiş: " + formatDate(event.end_date) : "Bitiş saati bilinmiyor"),
            card.actions
        );

        const enoughSeats = event.group_seat_status === "sufficient";
        card.body.insertBefore(
            el(
                "p",
                enoughSeats ? "gp-card-note gp-seat-sufficient" : "gp-card-note",
                enoughSeats ? event.required_seats + " kişi için yeterli koltuk var" : "Koltuk bilgisi yok"
            ),
            card.actions
        );

        const link = el("a", "detail-link", "Detay →");
        link.href = UserCards.detailUrl(event);
        card.actions.append(link);

        return card.element;
    }

    const groupListBox = document.getElementById("gg-group-list");
    const createForm = document.getElementById("gg-create-form");
    const createNameInput = document.getElementById("gg-new-name");
    const createError = document.getElementById("gg-create-error");

    const guideSection = document.getElementById("gg-guide");
    const LAST_GROUP_KEY = "angora-son-grup";

    let myGroups = [];
    let selectedGroupId = null;
    let currentGroup = null;

    async function loadGroups() {
        try {
            const res = await Api.get("/groups");
            myGroups = res.data;
            guideSection.hidden = myGroups.length > 0;
            renderGroupList();
        } catch (error) {
            groupListBox.replaceChildren(el("p", "empty", errorText(error)));
        }
    }

    // Sağ taraf boş kalmasın: açık grup yoksa son açılan, o da yoksa en yeni grup açılır
    function openDefaultGroup() {
        if (selectedGroupId !== null || !myGroups.length) return;
        const last = readLastGroupId();
        selectGroup((myGroups.find((group) => group.id === last) || myGroups[0]).id);
    }

    function readLastGroupId() {
        try {
            return Number(localStorage.getItem(LAST_GROUP_KEY));
        } catch (error) {
            return 0; // tarayıcı depolamaya izin vermiyor
        }
    }

    function saveLastGroupId(groupId) {
        try {
            localStorage.setItem(LAST_GROUP_KEY, String(groupId));
        } catch (error) {
            /* hatırlanmazsa en yeni grup açılır */
        }
    }

    function renderGroupList() {
        groupListBox.replaceChildren();

        if (!myGroups.length) {
            groupListBox.appendChild(el("p", "empty", "Henüz bir grubun yok."));
            return;
        }

        myGroups.forEach((group) => {
            const row = el("button", "gg-row");
            row.type = "button";
            row.setAttribute("aria-current", String(group.id === selectedGroupId));

            const info = el("span", "gg-row-info");
            info.append(
                el("strong", null, group.name),
                el("span", null, group.member_count + " üye" + (group.is_owner ? " · sahibi sensin" : ""))
            );

            row.appendChild(info);
            row.addEventListener("click", () => selectGroup(group.id));
            groupListBox.appendChild(row);
        });
    }

    createForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        clearError(createError);

        const name = createNameInput.value.trim();
        if (!name) return;

        try {
            const res = await Api.post("/groups", { name });
            createNameInput.value = "";
            await loadGroups();
            selectGroup(res.data.id);
        } catch (error) {
            showError(createError, error);
        }
    });

    // --- Gelen davetlerim ---
    const inviteListBox = document.getElementById("gg-invite-list");
    const inviteRespondError = document.getElementById("gg-invite-respond-error");

    async function loadInvites() {
        try {
            const res = await Api.get("/groups/invitations/me");
            renderInviteList(res.data.filter((invite) => invite.status === "pending"));
        } catch (error) {
            inviteListBox.replaceChildren(el("p", "empty", errorText(error)));
        }
    }

    function renderInviteList(pendingInvites) {
        inviteListBox.replaceChildren();

        if (!pendingInvites.length) {
            inviteListBox.appendChild(el("p", "empty", "Bekleyen davetin yok."));
            return;
        }

        pendingInvites.forEach((invite) => {
            const row = el("div", "gg-row gg-invite-row");

            const info = el("span", "gg-row-info");
            info.append(
                el("strong", null, invite.group_name),
                el("span", null, invite.inviter_name + " davet etti · " + formatDate(invite.created_at))
            );

            const actions = el("span", "gg-invite-actions");
            actions.append(
                btn("Kabul et", "btn secondary", () => respondInvite(invite, "accept")),
                btn("Reddet", "gp-remove", () => respondInvite(invite, "reject"))
            );

            row.append(info, actions);
            inviteListBox.appendChild(row);
        });
    }

    async function respondInvite(invite, decision) {
        clearError(inviteRespondError);
        try {
            // created_at'ı backend'den geldiği STRING haliyle gönder; new Date() üzerinden
            // geçirmek hassasiyet kaybına yol açıp STALE_INVITATION hatası veriyor.
            await Api.post("/groups/invitations/" + invite.id + "/" + decision, { created_at: invite.created_at });
            await loadInvites();
            if (decision === "accept") {
                await loadGroups();
                openDefaultGroup();
            }
        } catch (error) {
            showError(inviteRespondError, error);
        }
    }

    // --- Grup detayı ---
    const detailSection = document.getElementById("gg-detail");
    const detailTitle = document.getElementById("gg-detail-title");
    const deleteGroupBtn = document.getElementById("gg-delete-group");
    const leaveGroupBtn = document.getElementById("gg-leave-group");
    const membersBox = document.getElementById("gg-members");
    const membersError = document.getElementById("gg-members-error");

    const inviteSection = document.getElementById("gg-invite-section");
    const inviteForm = document.getElementById("gg-invite-form");
    const inviteEmailInput = document.getElementById("gg-invite-email");
    const inviteError = document.getElementById("gg-invite-error");
    const sentInvitesBox = document.getElementById("gg-sent-invites");

    const myIntervalsBox = document.getElementById("gg-my-intervals");
    const addIntervalBtn = document.getElementById("gg-add-interval");
    const saveAvailabilityBtn = document.getElementById("gg-save-availability");
    const availabilityError = document.getElementById("gg-availability-error");
    const availabilitySaved = document.getElementById("gg-availability-saved");

    const groupCalendar = GroupCalendar.create(document.getElementById("gg-calendar"), {
        onAddDay: (day) => {
            if (!currentGroup || addIntervalBtn.disabled ||
                saveAvailabilityBtn.disabled) return;
            addIntervalRow(day + "T18:00", day + "T22:00");
            availabilitySaved.hidden = true;
            document.getElementById("gg-availability-title").scrollIntoView({ behavior: "smooth", block: "start" });
        },
    });

    const commonStatusBox = document.getElementById("gg-common-status");
    const commonIntervalsBox = document.getElementById("gg-common-intervals");
    const ggEventsList = document.getElementById("gg-events");
    const ggEventCount = document.getElementById("gg-event-count");
    const ggLoadMore = document.getElementById("gg-load-more");

    let groupSwitchVersion = 0;
    let commonRefreshVersion = 0;

    async function selectGroup(groupId) {
        const version = ++groupSwitchVersion;
        ++commonRefreshVersion;
        ++selectionVersion;
        ++ggRequestVersion;

        currentGroup = null;
        selectionReady = false;
        selectedEventIds = new Set();

        ggBusy = false;
        ggPage = 0;
        ggTotalPages = 0;
        ggRenderedIds = new Set();

        commonStatusBox.replaceChildren();
        commonIntervalsBox.replaceChildren();
        selectedEventsBox.replaceChildren();
        ggEventsList.replaceChildren();
        membersBox.replaceChildren();
        myIntervalsBox.replaceChildren();
        sentInvitesBox.replaceChildren();

        ggEventCount.textContent = "";
        ggLoadMore.hidden = true;
        deleteGroupBtn.hidden = true;
        leaveGroupBtn.hidden = true;
        inviteSection.hidden = true;
        saveAvailabilityBtn.disabled = true;
        addIntervalBtn.disabled = true;
        groupCalendar.clear();

        syncSelectionButtons();

        const active = () => version === groupSwitchVersion;
        selectedGroupId = groupId;
        saveLastGroupId(groupId);
        renderGroupList();
        detailSection.hidden = false;
        detailTitle.textContent = "Yükleniyor...";
        clearError(availabilityError);
        clearError(inviteError);
        clearError(membersError);
        availabilitySaved.hidden = true;

        try {
            const res = await Api.get("/groups/" + groupId);
            if (!active()) return;
            currentGroup = res.data;
            renderDetailHeader();
            groupCalendar.show(groupId);

            await loadMyAvailability(groupId);
            if (!active()) return;

            if (currentGroup.is_owner) {
                await loadSentInvites(groupId);
            }

            if (!active()) return;
            await refreshCommonAndEvents();
        } catch (error) {
            if (!active()) return;
            detailTitle.textContent = "Grup yüklenemedi";
            membersBox.replaceChildren(el("p", "empty", errorText(error)));
        }
    }

    function renderDetailHeader() {
        detailTitle.textContent = currentGroup.name;
        deleteGroupBtn.hidden = !currentGroup.is_owner;
        leaveGroupBtn.hidden = currentGroup.is_owner;
        inviteSection.hidden = !currentGroup.is_owner;

        membersBox.replaceChildren();
        currentGroup.members.forEach((member) => {
            const isOwner = member.role === "owner";
            const chip = el("span", "gg-member-chip" + (isOwner ? " is-owner" : ""), member.name + (isOwner ? " · sahibi" : ""));
            if (currentGroup.is_owner && !isOwner) {
                const removeBtn = btn("×", "gg-member-remove", () => removeMember(member));
                removeBtn.title = "Gruptan çıkar";
                removeBtn.setAttribute("aria-label", member.name + " adlı üyeyi gruptan çıkar");
                chip.appendChild(removeBtn);
            }
            membersBox.appendChild(chip);
        });
    }

    async function removeMember(member) {
        const group = currentGroup;
        if (!group || !group.is_owner) return;

        const version = groupSwitchVersion;
        const active = () => version === groupSwitchVersion &&
            currentGroup === group;
        if (!window.confirm(member.name + " gruptan çıkarılsın mı? Girdiği müsaitlikler de silinir.")) return;
        clearError(membersError);

        try {
            await Api.del("/groups/" + group.id + "/members/" + member.user_id);
        } catch (error) {
            if (active()) showError(membersError, error);
            return;
        }

        loadGroups();
        if (!active()) return;

        // Sayfa baştan yüklenmez; kaydedilmemiş müsaitlik aralıkları kaybolmasın
        group.members = group.members.filter((item) => item.user_id !== member.user_id);
        renderDetailHeader();
        groupCalendar.show(group.id);
        loadSentInvites(group.id);
        refreshCommonAndEvents();
    }

    function closeDetail() {
        ++groupSwitchVersion;
        ++commonRefreshVersion;
        ++selectionVersion;
        ++ggRequestVersion;

        groupCalendar.clear();
        selectionReady = false;
        selectedEventIds = new Set();
        ggBusy = false;

        saveAvailabilityBtn.disabled = true;
        addIntervalBtn.disabled = true;

        detailSection.hidden = true;
        currentGroup = null;
        selectedGroupId = null;
        syncSelectionButtons();
    }

    leaveGroupBtn.addEventListener("click", async () => {
        if (!currentGroup) return;

        const group = currentGroup;
        const version = groupSwitchVersion;
        const active = () => version === groupSwitchVersion &&
            currentGroup === group;
        if (!window.confirm('"' + group.name + '" grubundan ayrılmak istiyor musun? Girdiğin müsaitlikler silinir.')) return;
        clearError(membersError);

        try {
            const me = await Api.get("/users/me");
            await Api.del("/groups/" + group.id + "/members/" + me.data.id);
            if (active()) closeDetail();
            await loadGroups();
            openDefaultGroup();
        } catch (error) {
            if (active()) showError(membersError, error);
        }
    });

    deleteGroupBtn.addEventListener("click", async () => {
        if (!currentGroup) return;

        const group = currentGroup;
        const version = groupSwitchVersion;
        const active = () => version === groupSwitchVersion &&
            currentGroup === group;
        if (!window.confirm('"' + group.name + '" grubunu silmek istediğine emin misin?')) return;

        try {
            await Api.del("/groups/" + group.id);
            if (active()) closeDetail();
            await loadGroups();
            openDefaultGroup();
        } catch (error) {
            if (active()) window.alert(errorText(error));
        }
    });

    inviteForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        clearError(inviteError);

        const email = inviteEmailInput.value.trim();
        if (!email || !currentGroup) return;

        const groupId = currentGroup.id;
        const version = groupSwitchVersion;
        const active = () => version === groupSwitchVersion &&
            currentGroup && currentGroup.id === groupId;

        try {
            await Api.post("/groups/" + groupId + "/invitations", { email });
            if (!active()) return;
            inviteEmailInput.value = "";
            await loadSentInvites(groupId);
        } catch (error) {
            if (active()) showError(inviteError, error);
        }
    });

    async function loadSentInvites(groupId) {
        const version = groupSwitchVersion;
        const active = () => version === groupSwitchVersion &&
            currentGroup && currentGroup.id === groupId;

        try {
            const res = await Api.get("/groups/" + groupId + "/invitations");
            if (!active()) return;
            renderSentInvites(res.data);
        } catch (error) {
            if (!active()) return;
            sentInvitesBox.replaceChildren(el("p", "empty", errorText(error)));
        }
    }

    function renderSentInvites(invites) {
        sentInvitesBox.replaceChildren();

        if (!invites.length) {
            sentInvitesBox.appendChild(el("p", "empty", "Henüz davet göndermedin."));
            return;
        }

        const STATUS_LABEL = { pending: "Bekliyor", accepted: "Kabul etti", rejected: "Reddetti" };

        invites.forEach((invite) => {
            const row = el("div", "gg-row gg-invite-row");

            const info = el("span", "gg-row-info");
            info.append(el("strong", null, invite.invitee_name), el("span", null, formatDate(invite.created_at)));

            const status = el("span", "gg-status " + invite.status, STATUS_LABEL[invite.status] || invite.status);

            row.append(info, status);
            sentInvitesBox.appendChild(row);
        });
    }

    // --- Müsaitlik aralığı editörü ---
    function tomorrowDateInTurkey() {
        const parts = new Intl.DateTimeFormat("en-CA", {
            timeZone: "Europe/Istanbul",
            year: "numeric",
            month: "2-digit",
            day: "2-digit",
        }).formatToParts(new Date());
        const values = Object.fromEntries(parts.map((part) => [part.type, part.value]));
        const date = new Date(Date.UTC(Number(values.year), Number(values.month) - 1, Number(values.day) + 1));
        return date.toISOString().slice(0, 10);
    }

    // "2026-12-25T18:00:00+03:00" -> "2026-12-25T18:00" (Türkiye saatiyle, datetime-local input için)
    function toLocalInputValue(isoString) {
        const parts = new Intl.DateTimeFormat("sv-SE", {
            timeZone: "Europe/Istanbul",
            year: "numeric",
            month: "2-digit",
            day: "2-digit",
            hour: "2-digit",
            minute: "2-digit",
            hour12: false,
        }).formatToParts(new Date(isoString));
        const v = Object.fromEntries(parts.map((part) => [part.type, part.value]));
        return `${v.year}-${v.month}-${v.day}T${v.hour}:${v.minute}`;
    }

    const noIntervalsNote = el("p", "gp-muted", "Kayıtlı müsaitliğin yok. Aralık ekleyip kaydedebilirsin.");

    function updateIntervalControls() {
        const rows = myIntervalsBox.querySelectorAll(".gp-interval");
        addIntervalBtn.disabled = rows.length >= 30;
        noIntervalsNote.hidden = rows.length > 0;
    }

    function addIntervalRow(startValue, endValue) {
        if (myIntervalsBox.querySelectorAll(".gp-interval").length >= 30) return;

        const date = tomorrowDateInTurkey();
        const row = el("div", "gp-interval");

        const head = el("div", "gp-interval-head");
        head.append(el("strong", null, "Müsaitlik aralığı"));
        head.appendChild(
            btn("Aralığı kaldır", "gp-remove", () => {
                row.remove();
                availabilitySaved.hidden = true;
                updateIntervalControls();
            })
        );

        const grid = el("div", "gp-time-grid");

        const startLabel = el("label", "gp-field");
        startLabel.append(el("span", null, "Başlangıç"));
        const startInput = el("input", "gg-start");
        startInput.type = "datetime-local";
        startInput.required = true;
        startInput.value = startValue || date + "T18:00";
        startLabel.appendChild(startInput);

        const endLabel = el("label", "gp-field");
        endLabel.append(el("span", null, "Bitiş"));
        const endInput = el("input", "gg-end");
        endInput.type = "datetime-local";
        endInput.required = true;
        endInput.value = endValue || date + "T22:00";
        endLabel.appendChild(endInput);

        grid.append(startLabel, endLabel);
        row.append(head, grid);
        myIntervalsBox.appendChild(row);

        updateIntervalControls();
    }

    addIntervalBtn.addEventListener("click", () => {
        if (!currentGroup || saveAvailabilityBtn.disabled) return;
        addIntervalRow();
        availabilitySaved.hidden = true;
    });

    // Saat değiştirilince eski "Kaydedildi" mesajı yanıltmasın
    myIntervalsBox.addEventListener("input", () => {
        availabilitySaved.hidden = true;
    });

    function collectIntervals() {
        const rows = Array.from(myIntervalsBox.querySelectorAll(".gp-interval"));
        const pattern = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/;

        return rows.map((row) => {
            const start = row.querySelector(".gg-start").value;
            const end = row.querySelector(".gg-end").value;

            if (!pattern.test(start) || !pattern.test(end)) {
                throw new Error("Tarih ve saatleri doldur.");
            }

            const startIso = start + ":00+03:00";
            const endIso = end + ":00+03:00";

            if (Date.parse(endIso) <= Date.parse(startIso)) {
                throw new Error("Bitiş başlangıçtan sonra olmalı.");
            }

            return { start: startIso, end: endIso };
        });
    }

    async function loadMyAvailability(groupId) {
        const version = groupSwitchVersion;
        const active = () => version === groupSwitchVersion &&
            currentGroup && currentGroup.id === groupId;

        myIntervalsBox.replaceChildren(noIntervalsNote);
        noIntervalsNote.hidden = true;
        saveAvailabilityBtn.disabled = true;
        addIntervalBtn.disabled = true;

        try {
            const res = await Api.get("/groups/" + groupId + "/availability/me");
            if (!active()) return;

            res.data.intervals.forEach((interval) => {
                addIntervalRow(toLocalInputValue(interval.start), toLocalInputValue(interval.end));
            });

            updateIntervalControls();
            saveAvailabilityBtn.disabled = false;
        } catch (error) {
            if (active()) {
                saveAvailabilityBtn.disabled = true;
                addIntervalBtn.disabled = true;
                showError(availabilityError, error);
            }
        }
    }

    saveAvailabilityBtn.addEventListener("click", async () => {
        if (!currentGroup) return;
        clearError(availabilityError);
        availabilitySaved.hidden = true;
        const groupId = currentGroup.id;
        const version = groupSwitchVersion;
        const active = () => version === groupSwitchVersion &&
            currentGroup && currentGroup.id === groupId;

        saveAvailabilityBtn.disabled = true;

        try {
            const intervals = collectIntervals();
            await Api.put("/groups/" + groupId + "/availability/me", { intervals });
            if (!active()) return;
            availabilitySaved.textContent = intervals.length
                ? "Müsaitliğin kaydedildi ve grup takvimine eklendi."
                : "Müsaitliğin silindi.";
            availabilitySaved.hidden = false;
            groupCalendar.show(groupId);
            await refreshCommonAndEvents();
        } catch (error) {
            if (active()) showError(availabilityError, error);
        } finally {
            if (active()) saveAvailabilityBtn.disabled = false;
        }
    });

    // --- Ortak müsaitlik + uygun etkinlikler ---
    const STATUS_MESSAGES = {
        insufficient_members: "Kendi müsaitliğini şimdiden kaydedebilirsin. Ortak saat için gruba en az bir arkadaşının katılması gerekiyor.",
        no_common_availability: "Üyelerin ortak müsait saati bulunamadı.",
    };



    const selectedEventsBox =
        document.getElementById("gg-selected-events");

    let selectedEventIds = new Set();
    let selectionVersion = 0;
    let selectionReady = false;
    const pendingSelections = new Set();

    function syncSelectionButtons() {
        document.querySelectorAll(".gg-select-event").forEach(button => {
            const eventId = Number(button.dataset.eventId);
            const groupId = Number(button.dataset.groupId);
            const selected = selectedEventIds.has(eventId);
            const pending = pendingSelections.has(groupId + ":" + eventId);

            button.disabled = !selectionReady || selected || pending ||
                !currentGroup || currentGroup.id !== groupId ||
                !currentGroup.is_owner;

            button.textContent = selected
                ? "Gruba eklendi"
                : pending ? "Kaydediliyor..." : "Gruba ekle";
        });
    }

    async function loadSelectedEvents(groupId) {
        const version = ++selectionVersion;

        selectionReady = false;
        selectedEventIds = new Set();
        syncSelectionButtons();

        selectedEventsBox.replaceChildren(
            el("p", "gp-muted", "Y\u00fckleniyor...")
        );

        const active = () => currentGroup &&
            currentGroup.id === groupId &&
            version === selectionVersion;

        try {
            const items = new Map();
            let page = 1;
            let totalPages = 1;

            do {
                const res = await Api.get(
                    "/groups/" + groupId +
                    "/events?page=" + page + "&limit=100"
                );

                if (!active()) return;

                res.data.forEach(item => {
                    items.set(item.event_id, item.event);
                });

                totalPages = res.pagination.total_pages;
                page++;
            } while (page <= totalPages);

            if (!active()) return;

            selectedEventIds = new Set(items.keys());
            selectedEventsBox.replaceChildren();

            if (!items.size) {
                selectedEventsBox.appendChild(
                    el("p", "empty", "Hen\u00fcz etkinlik se\u00e7ilmedi.")
                );
            }

            items.forEach(event => {
                const row = el("div", "gg-row");
                const info = el("div", "gg-row-info");

                info.append(
                    el("strong", null, event.title),
                    el("span", null, formatDate(event.start_date))
                );

                const link = el("a", "detail-link", "Detay");
                link.href = UserCards.detailUrl(event);

                row.append(info, link);
                selectedEventsBox.appendChild(row);
            });

            selectionReady = true;
        } catch (error) {
            if (active()) {
                selectedEventsBox.replaceChildren(
                    el("p", "empty", errorText(error))
                );
                selectedEventsBox.appendChild(
                    btn("Tekrar dene", "btn secondary",
                        () => loadSelectedEvents(groupId))
                );
            }
        } finally {
            if (active()) syncSelectionButtons();
        }
    }

    async function addSelectedEvent(groupId, event, status) {
        if (!currentGroup || currentGroup.id !== groupId ||
            !currentGroup.is_owner || !selectionReady) return;

        const key = groupId + ":" + event.id;

        if (selectedEventIds.has(event.id) ||
            pendingSelections.has(key)) return;

        const version = groupSwitchVersion;
        const active = () => version === groupSwitchVersion &&
            currentGroup && currentGroup.id === groupId;

        pendingSelections.add(key);
        syncSelectionButtons();

        try {
            await Api.post("/groups/" + groupId + "/events", {
                event_id: event.id
            });

            if (active()) {
                status.textContent = "Etkinlik gruba eklendi.";
                await loadSelectedEvents(groupId);
                if (active()) groupCalendar.show(groupId);
            }
        } catch (error) {
            if (active()) {
                if (error.code === "GROUP_EVENT_ALREADY_SELECTED") {
                    status.textContent = "Bu etkinlik zaten gruba eklenmi\u015f.";
                    await loadSelectedEvents(groupId);
                if (active()) groupCalendar.show(groupId);
                } else {
                    status.textContent = errorText(error);
                }
            }
        } finally {
            pendingSelections.delete(key);
            syncSelectionButtons();
        }
    }

    function slotTimestamp(value) {
        if (!value) return NaN;
        const raw = String(value);
        return Date.parse(
            /(?:Z|[+-]\d{2}:\d{2})$/i.test(raw)
                ? raw : raw + "+03:00"
        );
    }

    function eventFitsSlot(event, interval) {
        const start = slotTimestamp(event.start_date);
        const end = slotTimestamp(event.end_date);
        const lower = slotTimestamp(interval.start);
        const upper = slotTimestamp(interval.end);

        return Number.isFinite(start) &&
            start >= lower &&
            start < upper &&
            (!Number.isFinite(end) || end <= start || end <= upper);
    }

    async function openSlotEvents(interval, slot, groupId) {
        if (!currentGroup || currentGroup.id !== groupId) return;

        const existing = slot.querySelector(".gg-slot-picker");
        if (existing) {
            existing.remove();
            return;
        }

        const picker = el("div", "gg-slot-picker");
        const status = el("p", "gp-muted", "Etkinlikler y\u00fckleniyor...");
        status.setAttribute("role", "status");
        picker.appendChild(status);
        slot.appendChild(picker);

        const active = () => picker.isConnected &&
            currentGroup && currentGroup.id === groupId;

        try {
            const matches = new Map();
            let page = 1;
            let totalPages = 1;

            do {
                const res = await Api.get(
                    "/groups/" + groupId +
                    "/availability/events?page=" + page + "&limit=100"
                );

                if (!active()) return;

                res.data.events.forEach(event => {
                    if (eventFitsSlot(event, interval)) {
                        matches.set(event.id, event);
                    }
                });

                totalPages = res.pagination.total_pages;
                page++;
            } while (page <= totalPages);

            if (!active()) return;

            status.textContent = matches.size
                ? matches.size + " uygun etkinlik bulundu."
                : "Bu saat aral\u0131\u011f\u0131na uygun etkinlik bulunamad\u0131.";

            const list = el("div", "events-grid");

            matches.forEach(event => {
                const card = createEventCard(event);

                const addButton = btn(
                    "Gruba ekle",
                    "btn secondary gg-select-event",
                    () => addSelectedEvent(groupId, event, status)
                );

                addButton.dataset.eventId = String(event.id);
                addButton.dataset.groupId = String(groupId);

                card.appendChild(addButton);
                list.appendChild(card);
            });

            picker.appendChild(list);
            syncSelectionButtons();
        } catch (error) {
            if (active()) status.textContent = errorText(error);
        }
    }

    function renderCommon(data) {
        commonStatusBox.replaceChildren();
        commonIntervalsBox.replaceChildren();

        let message = STATUS_MESSAGES[data.status];
        if (data.status === "waiting_for_members") {
            message = data.ready_member_count + " / " + data.participant_count + " üye müsaitliğini girdi, bekleniyor.";
        } else if (data.status === "available") {
            message = "Toplam ortak müsaitlik: " + formatDuration(data.total_common_minutes);
        }

        commonStatusBox.append(el("strong", null, data.participant_count + " üye"), el("p", null, message));

        data.common_intervals.forEach((interval) => {
            const slot = el("div", "gp-common-slot");
            slot.append(
                el("strong", null, formatDate(interval.start)),
                el("p", null, "Bitiş: " + formatDate(interval.end)),
                el("span", "gp-muted", formatDuration(interval.duration_minutes))
            );

            if (currentGroup && currentGroup.is_owner) {
                const groupId = currentGroup.id;

                slot.appendChild(
                    btn(
                        "+ Etkinlik olu\u015ftur",
                        "btn secondary gg-create-event",
                        () => openSlotEvents(interval, slot, groupId)
                    )
                );
            }

            commonIntervalsBox.appendChild(slot);
        });
    }

    let ggRequestVersion = 0;
    let ggPage = 0;
    let ggTotalPages = 0;
    let ggRenderedIds = new Set();
    let ggBusy = false;

    async function refreshCommonAndEvents() {
        if (!currentGroup) return;

        const groupId = currentGroup.id;
        const version = ++commonRefreshVersion;

        const active = () => currentGroup &&
            currentGroup.id === groupId &&
            version === commonRefreshVersion;

        ++ggRequestVersion;
        ggBusy = false;
        ggLoadMore.hidden = true;

        try {
            const res = await Api.get(
                "/groups/" + groupId + "/availability/common"
            );

            if (!active()) return;
            renderCommon(res.data);
        } catch (error) {
            if (!active()) return;

            commonStatusBox.replaceChildren(
                el("p", "empty", errorText(error))
            );
            commonIntervalsBox.replaceChildren();
        }

        if (!active()) return;
        await loadSelectedEvents(groupId);

        if (!active()) return;
        await loadGroupEvents(1, false);
    }

    async function loadGroupEvents(page, append) {
        if (!currentGroup || ggBusy) return;

        const version = ++ggRequestVersion;
        ggBusy = true;
        ggLoadMore.disabled = true;

        if (!append) {
            ggRenderedIds = new Set();
            ggEventsList.replaceChildren();
        }

        try {
            const params = new URLSearchParams({ page: String(page), limit: "10" });
            const res = await Api.get("/groups/" + currentGroup.id + "/availability/events?" + params.toString());

            if (version !== ggRequestVersion) return;

            const data = res.data;
            data.events.forEach((event) => {
                if (!ggRenderedIds.has(event.id)) {
                    ggEventsList.appendChild(createEventCard(event));
                    ggRenderedIds.add(event.id);
                }
            });

            if (!append && data.events.length === 0) {
                ggEventsList.appendChild(
                    el(
                        "p",
                        "empty gp-no-events",
                        data.has_common_availability
                            ? "Ortak saatlerinize uygun etkinlik bulunamadı."
                            : "Önce ortak müsait saat bulunması gerekiyor."
                    )
                );
            }

            ggPage = res.pagination.page;
            ggTotalPages = res.pagination.total_pages;
            ggEventCount.textContent = ggRenderedIds.size + " / " + res.pagination.total + " etkinlik";
            ggLoadMore.hidden = ggPage >= ggTotalPages;
        } catch (error) {
            if (version !== ggRequestVersion) return;
            ggEventsList.replaceChildren(el("p", "empty", errorText(error)));
        } finally {
            if (version === ggRequestVersion) {
                ggBusy = false;
                ggLoadMore.disabled = false;
            }
        }
    }

    ggLoadMore.addEventListener("click", () => {
        if (!ggBusy && ggPage < ggTotalPages) loadGroupEvents(ggPage + 1, true);
    });

    // Initialize persistent groups.
    loadGroups().then(openDefaultGroup);
    loadInvites();
})();
