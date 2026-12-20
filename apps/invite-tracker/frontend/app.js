/* Celebration Invite Tracker — Vanilla JS SPA */

const PLACEHOLDERS = [
  "{{greeting}}",
  "{{name}}",
  "{{salutation}}",
  "{{honoree_name}}",
  "{{event_title}}",
  "{{date}}",
  "{{time}}",
  "{{venue}}",
  "{{address_line}}",
  "{{maps_line}}",
  "{{dress_code_line}}",
  "{{e_invite_line}}",
  "{{rsvp_line}}",
  "{{rsvp_url}}",
  "{{events_block}}",
  "{{family_signature}}",
];

const state = {
  config: null,
  events: [],
  guests: [],
  templates: [],
  queue: [],
  queueIndex: 0,
  queueSelected: new Set(),
  lastBulkResults: [],
  sendModalGuest: null,
  phoneCheckTimer: null,
  lastPhoneCheck: null,
  cardLang: "mr",
  cardImages: {
    mr: { exists: false, url: "", download_url: "" },
    en: { exists: false, url: "", download_url: "" },
  },
};

// ---------- Helpers ----------

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

function esc(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

const EN_SALUTATION_ABBREVS = new Set([
  "mr", "mrs", "ms", "dr", "prof", "er", "adv", "hon",
  "shri", "smt", "kum", "capt", "col", "brig", "maj", "lt", "gen",
  "rev", "fr", "sr", "jr", "st", "eng",
]);
const MR_SALUTATION_ABBREVS = new Set(["श्री", "सौ", "कु", "डॉ", "प्रा", "चि", "चिं", "स्व", "आ", "मा"]);

function formatSalutation(raw) {
  const cleaned = String(raw ?? "").trim().replace(/\s+/g, " ").replace(/\.{2,}/g, ".");
  if (!cleaned) return "";
  return cleaned.replace(/([A-Za-z\u0900-\u097F]+)(\.?)/g, (full, word, dot) => {
    if (dot === ".") return full;
    if (EN_SALUTATION_ABBREVS.has(word.toLowerCase()) || MR_SALUTATION_ABBREVS.has(word)) {
      return `${word}.`;
    }
    return full;
  });
}

function formatGuestDisplayName(guest) {
  const sal = formatSalutation(guest?.salutation);
  const name = String(guest?.full_name ?? "").trim();
  return sal ? `${sal} ${name}` : name;
}

function toast(msg, kind = "info") {
  const container = $("#toast-container");
  const el = document.createElement("div");
  el.className = `toast ${kind === "ok" ? "toast-ok" : kind === "err" ? "toast-err" : ""}`;
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), 3500);
}

async function api(url, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body && !(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const resp = await fetch(url, { ...options, headers });
  if (resp.status === 401 && !window.location.pathname.startsWith("/login")) {
    window.location.href = "/login";
    throw new Error("Session expired — redirecting to login");
  }
  const isJson = (resp.headers.get("content-type") || "").includes("application/json");
  const data = isJson ? await resp.json() : await resp.text();
  if (!resp.ok) {
    const err = new Error(typeof data === "object" ? data.detail || "Request failed" : data);
    err.status = resp.status;
    err.data = data;
    throw err;
  }
  return data;
}

let lastFocusedBeforeModal = null;

function openModal(id) {
  const el = document.getElementById(id);
  if (!el) return;
  lastFocusedBeforeModal = document.activeElement;
  el.classList.add("open");
  el.setAttribute("aria-hidden", "false");
  const dialog = el.querySelector('[role="dialog"]');
  if (dialog) {
    const firstFocusable = dialog.querySelector(
      'button:not([disabled]), [href], input:not([type="hidden"]):not([disabled]), select:not([disabled]), textarea:not([disabled])'
    );
    setTimeout(() => (firstFocusable || dialog).focus(), 10);
  }
}

function closeModal(id) {
  const el = document.getElementById(id);
  if (!el) return;
  el.classList.remove("open");
  el.setAttribute("aria-hidden", "true");
  if (lastFocusedBeforeModal && typeof lastFocusedBeforeModal.focus === "function") {
    lastFocusedBeforeModal.focus();
    lastFocusedBeforeModal = null;
  }
}

function closeTopOpenModal() {
  const openModals = $$(".modal-backdrop.open");
  if (openModals.length) {
    closeModal(openModals[openModals.length - 1].id);
    return true;
  }
  return false;
}

function formatDateTime(iso) {
  if (!iso) return "—";
  try {
    const d = new Date(iso);
    return d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
  } catch {
    return iso;
  }
}

function formatShortDate(ymd) {
  if (!ymd) return "Date TBA";
  try {
    const d = new Date(`${ymd}T00:00:00`);
    return d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
  } catch {
    return ymd;
  }
}

function statusBadgeClass(status) {
  if (["Sent", "Delivered", "Read", "Confirmed"].includes(status)) return "badge-ok";
  if (["Opened in WA", "Maybe", "Queued"].includes(status)) return "badge-warn";
  if (["Failed", "Declined"].includes(status)) return "badge-danger";
  return "badge-neutral";
}

function populateSelect(selectEl, items, includeAllLabel = null) {
  if (!selectEl) return;
  const current = selectEl.value;
  let html = includeAllLabel ? `<option value="all">${esc(includeAllLabel)}</option>` : "";
  for (const item of items) {
    html += `<option value="${esc(item)}">${esc(item)}</option>`;
  }
  selectEl.innerHTML = html;
  if (current && Array.from(selectEl.options).some((o) => o.value === current)) {
    selectEl.value = current;
  }
}

// ---------- Navigation ----------

function switchTab(tabName) {
  $$(".tab").forEach((t) => {
    const active = t.dataset.tab === tabName;
    t.classList.toggle("active", active);
    t.setAttribute("aria-selected", active ? "true" : "false");
    if (active && typeof t.scrollIntoView === "function") {
      t.scrollIntoView({ inline: "nearest", block: "nearest", behavior: "smooth" });
    }
  });
  $$(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));

  if (tabName === "overview") loadDashboard();
  if (tabName === "guests") loadGuests();
  if (tabName === "queue") loadQueue();
  if (tabName === "settings") {
    loadEventsAndSettings();
    loadTemplates();
  }
  if (tabName === "logs") loadLogs();
}

// ---------- Bootstrap ----------

async function init() {
  state.config = await api("/api/config");
  const { enums, whatsapp, auth } = state.config;

  const logoutBtn = $("#btn-logout");
  if (logoutBtn && auth?.enabled) {
    logoutBtn.style.display = "inline-flex";
    logoutBtn.addEventListener("click", async () => {
      await fetch("/api/auth/logout", { method: "POST" }).catch(() => {});
      window.location.href = "/login";
    });
  }

  const pill = $("#provider-pill");
  if (whatsapp.provider === "cloud_api" && whatsapp.cloud_api_ready) {
    pill.textContent = "Cloud API Ready";
    pill.classList.add("cloud");
    $("#cloud-status-note").textContent = `WhatsApp Provider: Meta Cloud API (${whatsapp.api_version}) configured`;
  } else if (whatsapp.provider === "cloud_api") {
    pill.textContent = "Cloud API (Needs Keys)";
    $("#cloud-status-note").textContent = "WhatsApp Provider: cloud_api selected — add META_WA_* keys in .env (using wa.me fallback)";
  } else {
    pill.textContent = "wa.me Ready";
    $("#cloud-status-note").textContent = "WhatsApp Provider: wa.me Click-to-Chat (Free, zero ban risk)";
  }

  populateSelect($("#filter-group"), enums.group_categories, "All Groups");
  populateSelect($("#filter-side"), enums.host_sides, "All Sides");
  populateSelect($("#queue-group"), enums.group_categories, "All Groups");
  populateSelect($("#queue-side"), enums.host_sides, "All Sides");

  const gf = $("#form-guest");
  populateSelect(gf.elements.group_category, enums.group_categories);
  populateSelect(gf.elements.host_side, enums.host_sides);
  populateSelect(gf.elements.invited_with, enums.invited_with);
  populateSelect(gf.elements.dietary_pref, enums.dietary_prefs);
  populateSelect(gf.elements.invite_channel, enums.invite_channels);
  populateSelect(gf.elements.printed_card_status, enums.printed_card_statuses);

  // Placeholder chips in template modal
  $("#placeholder-chips").innerHTML = PLACEHOLDERS.map(
    (ph) => `<button type="button" class="chip-btn" data-ph="${esc(ph)}">${esc(ph)}</button>`
  ).join("");

  bindEvents();
  await Promise.all([loadCardImageInfo(), loadEventsAndSettings(), loadTemplates(), loadDashboard(), loadGuests()]);
}

async function loadCardImageInfo() {
  try {
    const info = await api("/api/card-image/info");
    state.cardImages = {
      mr: info.mr || { exists: info.exists, url: info.url, download_url: "/api/card-image?lang=mr&download=true" },
      en: info.en || { exists: false, url: "", download_url: "/api/card-image?lang=en&download=true" },
    };
  } catch {
    state.cardImages = {
      mr: { exists: false, url: "", download_url: "" },
      en: { exists: false, url: "", download_url: "" },
    };
  }
  applyCardImageUI();
}

function getActiveCardInfo() {
  const chosen = state.cardImages[state.cardLang];
  if (chosen?.exists) return chosen;
  return state.cardImages.mr?.exists ? state.cardImages.mr : state.cardImages.en;
}

function setCardLang(lang) {
  const next = lang === "en" ? "en" : "mr";
  if (next === "en" && !state.cardImages.en?.exists) {
    toast("English card image not uploaded yet — showing Marathi card", "info");
    return;
  }
  state.cardLang = next;
  applyCardImageUI();
}

function autoSyncCardLangForTemplate(templateId) {
  const tpl = state.templates.find((t) => t.id === Number(templateId));
  if (!tpl) return;
  const isEnglish = /english/i.test(tpl.name) && !/[\u0900-\u097F]/.test(tpl.body);
  const targetLang = isEnglish ? "en" : "mr";
  if (state.cardImages[targetLang]?.exists && state.cardLang !== targetLang) {
    state.cardLang = targetLang;
    applyCardImageUI();
  }
}

function applyCardImageUI() {
  const active = getActiveCardInfo();
  const hasAny = !!(state.cardImages.mr?.exists || state.cardImages.en?.exists);
  const isEn = active?.lang === "en";

  $$("[data-set-card-lang]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.setCardLang === (active?.lang || state.cardLang));
    const disabled = btn.dataset.setCardLang === "en" && !state.cardImages.en?.exists;
    btn.disabled = disabled;
    btn.title = disabled ? "Upload English card in Templates & Events" : "";
  });

  const banner = $("#overview-card-banner");
  const qPanel = $("#q-card-panel");
  const msStrip = $("#ms-card-strip");

  if (hasAny && active?.exists && active.url) {
    if (banner) banner.style.display = "flex";
    if ($("#ov-card-img")) $("#ov-card-img").src = active.url;
    if ($("#ov-card-badge")) $("#ov-card-badge").textContent = isEn ? "Warm Invitation · English Card" : "स्नेह निमंत्रण · Marathi Card";
    if ($("#ov-card-title")) $("#ov-card-title").textContent = isEn ? "Aarya's 5th Birthday & Naming Ceremony" : "आर्याचा पाचवा वाढदिवस & नामकरण सोहळा";
    if ($("#ov-card-meta")) {
      $("#ov-card-meta").textContent = isEn
        ? "Friday, 25 December 2026 · 5:00 PM onwards · Laxminagar, Nimgaon Ketki, Near Ram Dairy."
        : "शुक्रवार, २५ डिसेंबर २०२६ · सायंकाळी ५ वाजल्यापासून · लक्ष्मीनगर, निमगाव केतकी, राम डेअरीजवळ.";
    }
    if ($("#ov-card-download")) $("#ov-card-download").href = active.download_url;
    if (qPanel) qPanel.style.display = "flex";
    if ($("#q-card-img")) $("#q-card-img").src = active.url;
    if ($("#q-card-download")) $("#q-card-download").href = active.download_url;
    if (msStrip) msStrip.style.display = "flex";
    if ($("#ms-card-img")) $("#ms-card-img").src = active.url;
    if ($("#ms-card-download")) $("#ms-card-download").href = active.download_url;
    if ($("#lightbox-card-img")) $("#lightbox-card-img").src = active.url;
    if ($("#lightbox-card-download")) $("#lightbox-card-download").href = active.download_url;
  } else {
    if (banner) banner.style.display = "none";
    if (qPanel) qPanel.style.display = "none";
    if (msStrip) msStrip.style.display = "none";
  }

  for (const lang of ["mr", "en"]) {
    const info = state.cardImages[lang];
    const imgEl = $(`#settings-card-img-${lang}`);
    const dlEl = $(`#settings-card-dl-${lang}`);
    const stEl = $(`#settings-card-status-${lang}`);
    if (info?.exists && info.url) {
      if (imgEl) {
        imgEl.src = info.url;
        imgEl.style.display = "block";
      }
      if (dlEl) {
        dlEl.href = info.download_url;
        dlEl.style.display = "inline-flex";
      }
      if (stEl) stEl.textContent = `${lang === "en" ? "English" : "Marathi"} card ready (${info.filename}).`;
    } else {
      if (imgEl) imgEl.style.display = "none";
      if (dlEl) dlEl.style.display = "none";
      if (stEl) stEl.textContent = `No ${lang === "en" ? "English" : "Marathi"} card uploaded yet.`;
    }
  }
}

async function copyCardImageToClipboard() {
  const active = getActiveCardInfo();
  if (!active?.exists || !active.url) {
    toast("No invitation card uploaded yet", "err");
    return;
  }
  try {
    const img = new Image();
    img.crossOrigin = "anonymous";
    await new Promise((resolve, reject) => {
      img.onload = resolve;
      img.onerror = reject;
      img.src = active.url;
    });
    const canvas = document.createElement("canvas");
    canvas.width = img.naturalWidth;
    canvas.height = img.naturalHeight;
    canvas.getContext("2d").drawImage(img, 0, 0);
    const pngBlob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
    if (!pngBlob || !navigator.clipboard || !window.ClipboardItem) {
      throw new Error("Clipboard image copy not supported in this browser");
    }
    await navigator.clipboard.write([new ClipboardItem({ "image/png": pngBlob })]);
    toast(`${active.lang === "en" ? "English" : "Marathi"} card image copied! Paste (Cmd+V) in WhatsApp.`, "ok");
  } catch (err) {
    toast(`Copy unavailable — use Download instead (${err.message})`, "err");
  }
}

async function handleCardUpload(e) {
  const file = e.target.files?.[0];
  const lang = e.target.dataset.cardUpload === "en" ? "en" : "mr";
  if (!file) return;
  const fd = new FormData();
  fd.append("file", file);
  try {
    const res = await api(`/api/card-image?lang=${lang}`, { method: "POST", body: fd });
    state.cardImages[lang] = {
      lang,
      exists: res.exists,
      url: res.url,
      download_url: res.download_url,
      filename: res.filename,
    };
    state.cardLang = lang;
    applyCardImageUI();
    toast(`${lang === "en" ? "English" : "Marathi"} invitation card updated!`, "ok");
  } catch (err) {
    toast(err.message, "err");
  } finally {
    e.target.value = "";
  }
}

function bindEvents() {
  $$(".tab").forEach((btn) => btn.addEventListener("click", () => switchTab(btn.dataset.tab)));

  $$("[data-close-modal]").forEach((btn) =>
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal))
  );
  $$(".modal-backdrop").forEach((bg) =>
    bg.addEventListener("click", (e) => {
      if (e.target === bg) closeModal(bg.id);
    })
  );

  $("#btn-add-guest-top").addEventListener("click", () => openGuestModal());
  const addGuestSecondary = $("#btn-add-guest");
  if (addGuestSecondary) addGuestSecondary.addEventListener("click", () => openGuestModal());
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeTopOpenModal();
  });
  $("#btn-empty-add").addEventListener("click", () => openGuestModal());
  $("#btn-empty-import").addEventListener("click", () => openImportModal());
  $("#btn-empty-settings").addEventListener("click", () => switchTab("settings"));
  $("#btn-open-import").addEventListener("click", () => openImportModal());
  $("#btn-sync-rsvp").addEventListener("click", async () => {
    const btn = $("#btn-sync-rsvp");
    btn.disabled = true;
    const orig = btn.textContent;
    btn.textContent = "Syncing…";
    try {
      const pushed = await api("/api/rsvp-sync/push-guests", { method: "POST" });
      const pulled = await api("/api/rsvp-sync/pull", { method: "POST" });
      await Promise.all([loadDashboard(), loadGuests()]);
      toast(`Synced ${pushed.upserted || 0} guests & pulled ${pulled.applied_guests || 0} RSVP(s)`);
    } catch (err) {
      toast(err.message || "RSVP sync failed", "error");
    } finally {
      btn.disabled = false;
      btn.textContent = orig;
    }
  });

  $("#btn-export-csv").addEventListener("click", () => (window.location.href = "/api/export/csv"));
  $("#btn-export-json").addEventListener("click", () => (window.location.href = "/api/export/json"));

  $$("[data-jump-queue]").forEach((btn) =>
    btn.addEventListener("click", () => {
      $("#queue-event").value = btn.dataset.jumpQueue;
      $("#queue-mode").value = "not_sent";
      switchTab("queue");
    })
  );

  // Guest filters
  let searchTimer = null;
  $("#filter-q").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadGuests, 200);
  });
  [
    "#filter-event",
    "#filter-invite-status",
    "#filter-rsvp",
    "#filter-group",
    "#filter-side",
    "#filter-duplicates",
    "#filter-reminders",
  ].forEach((sel) => $(sel).addEventListener("change", loadGuests));

  $("#btn-clear-filters").addEventListener("click", () => {
    $("#filter-q").value = "";
    $("#filter-event").value = "all";
    $("#filter-invite-status").value = "all";
    $("#filter-rsvp").value = "all";
    $("#filter-group").value = "all";
    $("#filter-side").value = "all";
    $("#filter-duplicates").checked = false;
    $("#filter-reminders").checked = false;
    loadGuests();
  });

  // Guest form + live salutation dot + live phone validation
  const gf = $("#form-guest");
  gf.elements.salutation.addEventListener("blur", () => {
    gf.elements.salutation.value = formatSalutation(gf.elements.salutation.value);
  });
  gf.elements.mobile_raw.addEventListener("input", () => {
    clearTimeout(state.phoneCheckTimer);
    state.phoneCheckTimer = setTimeout(runLivePhoneCheck, 220);
  });
  gf.addEventListener("submit", submitGuestForm);

  // Queue controls
  ["#queue-mode", "#queue-event", "#queue-group", "#queue-side"].forEach((sel) =>
    $(sel).addEventListener("change", loadQueue)
  );
  $("#btn-refresh-queue").addEventListener("click", loadQueue);
  $("#q-scope-select").addEventListener("change", () => {
    populateTemplateOptions($("#q-template-select"), $("#q-scope-select").value);
    refreshQueuePreview();
  });
  $("#q-template-select").addEventListener("change", () => {
    autoSyncCardLangForTemplate($("#q-template-select").value);
    refreshQueuePreview();
  });
  $("#btn-q-open-wa-web").addEventListener("click", () => triggerQueueSend("wa_me", "Opened in WA", false, "web"));
  $("#btn-q-open-wa").addEventListener("click", () => triggerQueueSend("wa_me", "Opened in WA", false, "me"));
  $("#btn-q-mark-sent").addEventListener("click", () => triggerQueueSend("wa_me", "Sent", true));
  $("#btn-q-cloud-send").addEventListener("click", () => triggerQueueSend("cloud_api", "Sent", true));
  $("#btn-q-copy").addEventListener("click", () => copyText($("#q-message-text").value));
  $("#btn-q-skip").addEventListener("click", () => {
    if (state.queue.length <= 1) return;
    state.queueIndex = (state.queueIndex + 1) % state.queue.length;
    renderQueueCompose();
  });

  // Bulk multi-send controls
  $("#btn-q-select-all").addEventListener("click", () => {
    state.queueSelected = new Set(state.queue.map((g) => g.id));
    renderQueueList();
  });
  $("#btn-q-select-none").addEventListener("click", () => {
    state.queueSelected = new Set();
    renderQueueList();
  });
  $("#btn-bulk-open-web").addEventListener("click", () => runBulkSend("wa_me", "Opened in WA", true));
  $("#btn-bulk-cloud-send").addEventListener("click", () => runBulkSend("cloud_api", "Sent", false));
  $("#btn-bulk-mark-sent").addEventListener("click", () => runBulkSend("wa_me", "Sent", false));
  $("#btn-bulk-copy-broadcast").addEventListener("click", copyBroadcastPayload);

  // Quick send modal
  $("#ms-scope").addEventListener("change", () => {
    populateTemplateOptions($("#ms-template"), $("#ms-scope").value);
    refreshSendModalPreview();
  });
  $("#ms-template").addEventListener("change", () => {
    autoSyncCardLangForTemplate($("#ms-template").value);
    refreshSendModalPreview();
  });
  $("#btn-ms-copy").addEventListener("click", () => copyText($("#ms-message").value));
  $("#btn-ms-open-web").addEventListener("click", () => triggerModalSend("wa_me", "Opened in WA", false, "web"));
  $("#btn-ms-open").addEventListener("click", () => triggerModalSend("wa_me", "Opened in WA", false, "me"));
  $("#btn-ms-mark-sent").addEventListener("click", () => triggerModalSend("wa_me", "Sent", true));
  $("#btn-ms-cloud").addEventListener("click", () => triggerModalSend("cloud_api", "Sent", true));

  // WhatsApp Preview / Edit mode toggles (highlights URLs & RSVP links in blue)
  document.querySelectorAll(".wa-mode-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      setWaPreviewMode(btn.dataset.target, btn.dataset.waMode);
    });
  });
  $("#q-message-text").addEventListener("input", () => {
    $("#q-message-preview").innerHTML = renderWaRichPreview($("#q-message-text").value);
  });
  $("#ms-message").addEventListener("input", () => {
    $("#ms-message-preview").innerHTML = renderWaRichPreview($("#ms-message").value);
  });

  // Settings & events forms
  $("#form-event-naming").addEventListener("submit", (e) => saveEventForm(e, "naming_ceremony"));
  $("#form-event-birthday").addEventListener("submit", (e) => saveEventForm(e, "birthday"));
  $("#form-global-settings").addEventListener("submit", saveGlobalSettings);

  // Templates
  $("#btn-new-template").addEventListener("click", () => openTemplateModal(null));
  $("#form-template").addEventListener("submit", saveTemplate);
  $("#btn-delete-template").addEventListener("click", deleteTemplate);
  $("#placeholder-chips").addEventListener("click", (e) => {
    const btn = e.target.closest(".chip-btn");
    if (!btn) return;
    const ta = $("#mt-body");
    const start = ta.selectionStart;
    const end = ta.selectionEnd;
    const val = ta.value;
    ta.value = val.slice(0, start) + btn.dataset.ph + val.slice(end);
    ta.focus();
    ta.selectionStart = ta.selectionEnd = start + btn.dataset.ph.length;
  });

  // Logs & CSV Import
  $("#btn-refresh-logs").addEventListener("click", loadLogs);
  $("#btn-csv-preview").addEventListener("click", () => runCsvImport(false));
  $("#btn-csv-commit").addEventListener("click", () => runCsvImport(true));

  const btnPrint = $("#btn-print-page");
  if (btnPrint) btnPrint.addEventListener("click", () => window.print());

  // Card image preview / copy / language / upload
  document.body.addEventListener("click", (e) => {
    const langBtn = e.target.closest("[data-set-card-lang]");
    if (langBtn && !langBtn.disabled) {
      setCardLang(langBtn.dataset.setCardLang);
    }
    if (e.target.closest("[data-open-card-lightbox]")) {
      if (getActiveCardInfo()?.exists) openModal("modal-card-lightbox");
    }
    if (e.target.closest("[data-copy-card-img]")) {
      copyCardImageToClipboard();
    }
  });
  $$("[data-card-upload]").forEach((inp) => inp.addEventListener("change", handleCardUpload));
}

async function copyText(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
    } else {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.focus();
      ta.select();
      const ok = document.execCommand("copy");
      ta.remove();
      if (!ok) throw new Error("Copy command rejected");
    }
    toast("Copied full message with emojis!", "ok");
  } catch {
    toast("Could not copy automatically — select text and press Cmd+C", "err");
  }
}

function isMobileDevice() {
  return /Android|iPhone|iPad|iPod/i.test(navigator.userAgent || "");
}

function pickWhatsAppUrl(res, launchTarget = "web") {
  if (launchTarget === "web" && !isMobileDevice() && res.wa_web_url) {
    return res.wa_web_url;
  }
  return res.wa_url || res.wa_api_url || res.wa_web_url;
}

// ---------- Overview Dashboard ----------

async function loadDashboard() {
  const d = await api("/api/dashboard");
  $("#kpi-families").textContent = d.total_families;
  $("#nav-guest-count").textContent = d.total_families;
  $("#nav-queue-count").textContent = d.families_pending_send;
  $("#kpi-split").textContent = `${d.invited_both} both · ${d.invited_birthday_only} birthday · ${d.invited_naming_only} naming`;
  $("#kpi-headcount").textContent = d.total_expected_headcount;
  $("#kpi-adults-kids").textContent = `${d.total_expected_adults} adults · ${d.total_expected_kids} kids`;
  $("#kpi-sent").textContent = d.families_sent;
  $("#kpi-pending-send").textContent = `${d.families_pending_send} families pending send`;
  $("#kpi-attention").textContent = d.duplicate_phone_guests + d.missing_phone_guests + d.printed_pending;
  $("#kpi-attention-sub").textContent = `${d.duplicate_phone_guests} duplicates · ${d.missing_phone_guests} no phone · ${d.printed_pending} cards`;

  // Alerts
  const alerts = [];
  if (d.duplicate_phone_guests > 0) {
    alerts.push(
      `<div class="alert-banner alert-warn">
        <span>⚠ <strong>${d.duplicate_phone_guests}</strong> guest entries share a duplicate WhatsApp mobile number.</span>
        <button class="btn btn-sm btn-secondary" id="btn-alert-dups" type="button">View Duplicates</button>
      </div>`
    );
  }
  const remTotal = (d.events.naming_ceremony.reminders_due || 0) + (d.events.birthday.reminders_due || 0);
  if (remTotal > 0) {
    alerts.push(
      `<div class="alert-banner alert-warn">
        <span>⏰ Pending RSVP reminders due for guests invited 3+ days ago.</span>
        <button class="btn btn-sm btn-secondary" id="btn-alert-rem" type="button">Open Reminder Queue</button>
      </div>`
    );
  }
  $("#overview-alerts").innerHTML = alerts.join("");
  const dupBtn = $("#btn-alert-dups");
  if (dupBtn) {
    dupBtn.addEventListener("click", () => {
      $("#filter-duplicates").checked = true;
      switchTab("guests");
    });
  }
  const remBtn = $("#btn-alert-rem");
  if (remBtn) {
    remBtn.addEventListener("click", () => {
      $("#queue-mode").value = "reminders";
      switchTab("queue");
    });
  }

  // Event cards
  renderEventSummaryCard("naming", d.events.naming_ceremony);
  renderEventSummaryCard("birthday", d.events.birthday);

  // Breakdowns
  renderBarList($("#breakdown-diet"), d.breakdowns.dietary_headcount, "guests");
  renderBarList($("#breakdown-side"), d.breakdowns.host_side_families, "families");
  renderBarList($("#breakdown-group"), d.breakdowns.group_families, "families");

  $("#overview-empty-cta").style.display = d.total_families === 0 ? "block" : "none";
}

function renderEventSummaryCard(prefix, ev) {
  $(`#ov-${prefix}-title`).textContent = ev.title;
  const metaParts = [];
  metaParts.push(ev.event_date ? formatShortDate(ev.event_date) : "Date TBA");
  metaParts.push(ev.venue_name || "Venue TBA");
  $(`#ov-${prefix}-meta`).textContent = metaParts.join(" · ");

  const pct = ev.invited_families ? Math.round((ev.sent_families / ev.invited_families) * 100) : 0;
  $(`#ov-${prefix}-progress`).style.width = `${pct}%`;
  $(`#ov-${prefix}-progress-text`).textContent = `${ev.sent_families} / ${ev.invited_families} sent (${pct}%)`;

  $(`#ov-${prefix}-stats`).innerHTML = `
    <div class="mini-stat"><span class="num">${ev.rsvp_confirmed}</span><span class="lbl">Confirmed</span></div>
    <div class="mini-stat"><span class="num">${ev.confirmed_adults + ev.confirmed_kids}</span><span class="lbl">Confirmed Pax</span></div>
    <div class="mini-stat"><span class="num">${ev.rsvp_pending}</span><span class="lbl">RSVP Pending</span></div>
    <div class="mini-stat"><span class="num">${ev.rsvp_declined}</span><span class="lbl">Declined</span></div>
  `;
}

function renderBarList(el, dataMap, unit) {
  const entries = Object.entries(dataMap || {}).sort((a, b) => b[1] - a[1]);
  if (!entries.length) {
    el.innerHTML = `<p class="muted">No data yet.</p>`;
    return;
  }
  const maxVal = Math.max(...entries.map((e) => e[1]), 1);
  el.innerHTML = entries
    .map(
      ([label, val]) => `
      <div>
        <div class="bar-row-head"><strong>${esc(label)}</strong><span>${val} ${esc(unit)}</span></div>
        <div class="bar-track"><div class="bar-fill" style="width:${Math.round((val / maxVal) * 100)}%"></div></div>
      </div>`
    )
    .join("");
}

// ---------- Guests Table ----------

async function loadGuests() {
  const params = new URLSearchParams({
    q: $("#filter-q").value.trim(),
    event: $("#filter-event").value,
    invite_status: $("#filter-invite-status").value,
    rsvp_status: $("#filter-rsvp").value,
    group: $("#filter-group").value,
    side: $("#filter-side").value,
    duplicates_only: $("#filter-duplicates").checked ? "true" : "false",
    needs_reminder: $("#filter-reminders").checked ? "true" : "false",
  });
  state.guests = await api(`/api/guests?${params.toString()}`);
  renderGuestsTable();
}

function renderEventCell(guest, slug) {
  const inv = guest.invitations?.[slug];
  if (!inv || !inv.is_invited) {
    return `<span class="badge badge-neutral">Not Invited</span>`;
  }
  const inviteStatuses = state.config.enums.invite_statuses;
  const rsvpStatuses = state.config.enums.rsvp_statuses;
  return `
    <div class="event-cell">
      <div style="display:flex;gap:4px;align-items:center;flex-wrap:wrap;">
        <span class="badge ${statusBadgeClass(inv.invite_status)}">${esc(inv.invite_status)}</span>
        ${inv.attended ? `<span class="badge badge-ok">✓ Here</span>` : ""}
      </div>
      <div style="display:flex;gap:4px;align-items:center;">
        <select class="inline-select" data-inline-inv="${guest.id}" data-slug="${slug}" data-field="invite_status" aria-label="Invite status">
          ${inviteStatuses.map((s) => `<option value="${esc(s)}" ${s === inv.invite_status ? "selected" : ""}>${esc(s)}</option>`).join("")}
        </select>
        <select class="inline-select" data-inline-inv="${guest.id}" data-slug="${slug}" data-field="rsvp_status" aria-label="RSVP status">
          ${rsvpStatuses.map((s) => `<option value="${esc(s)}" ${s === inv.rsvp_status ? "selected" : ""}>${esc(s)}</option>`).join("")}
        </select>
      </div>
    </div>
  `;
}

function renderGuestsTable() {
  const tbody = $("#guests-tbody");
  const empty = $("#guests-empty");
  if (!state.guests.length) {
    tbody.innerHTML = "";
    empty.style.display = "block";
    return;
  }
  empty.style.display = "none";

  tbody.innerHTML = state.guests
    .map((g) => {
      const displayName = formatGuestDisplayName(g);
      const phoneHtml = g.whatsapp_e164
        ? `<div class="mono">${esc(g.whatsapp_e164)}</div>
           ${g.is_duplicate_phone ? `<span class="badge badge-warn">⚠ Duplicate</span>` : ""}`
        : `<span class="badge badge-danger">No Phone</span>`;
      const metaBits = [g.city, g.outstation ? "Outstation" : "", g.invite_channel !== "WhatsApp" ? g.invite_channel : ""].filter(Boolean);

      return `
      <tr>
        <td data-label="Guest / Family">
          <div class="guest-name">${esc(displayName)}</div>
          <div class="guest-meta">${esc(metaBits.join(" · ") || "Local")}</div>
          ${g.notes ? `<div class="guest-meta">📝 ${esc(g.notes.slice(0, 60))}</div>` : ""}
        </td>
        <td data-label="WhatsApp Mobile">${phoneHtml}</td>
        <td data-label="Group &amp; Pax">
          <span class="badge badge-neutral">${esc(g.group_category)}</span>
          <span class="badge badge-neutral">${esc(g.host_side)}</span>
          <div class="guest-meta">${g.default_adults}A + ${g.default_kids}K · ${esc(g.dietary_pref)}</div>
        </td>
        <td data-label="Naming Ceremony">${renderEventCell(g, "naming_ceremony")}</td>
        <td data-label="Birthday">${renderEventCell(g, "birthday")}</td>
        <td data-label="Actions" class="col-actions">
          <div class="row-actions">
            ${g.whatsapp_e164 ? `<button class="btn btn-wa btn-sm" data-action="send" data-id="${g.id}" type="button">WhatsApp</button>` : ""}
            <button class="btn btn-secondary btn-sm" data-action="detail" data-id="${g.id}" type="button">Details</button>
            <button class="btn btn-ghost btn-sm" data-action="edit" data-id="${g.id}" type="button">Edit</button>
            <button class="btn btn-danger-ghost btn-sm" data-action="delete" data-id="${g.id}" type="button">Del</button>
          </div>
        </td>
      </tr>`;
    })
    .join("");

  tbody.querySelectorAll("[data-inline-inv]").forEach((sel) => {
    sel.addEventListener("change", async () => {
      const id = sel.dataset.inlineInv;
      const slug = sel.dataset.slug;
      const field = sel.dataset.field;
      try {
        await api(`/api/invitations/${id}/${slug}`, {
          method: "PATCH",
          body: JSON.stringify({ [field]: sel.value }),
        });
        toast("Updated", "ok");
        await Promise.all([loadGuests(), loadDashboard()]);
      } catch (err) {
        toast(err.message, "err");
      }
    });
  });

  tbody.querySelectorAll("[data-action]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = Number(btn.dataset.id);
      const guest = state.guests.find((x) => x.id === id);
      if (!guest) return;
      if (btn.dataset.action === "send") openSendModal(guest);
      if (btn.dataset.action === "edit") openGuestModal(guest);
      if (btn.dataset.action === "detail") openDetailModal(id);
      if (btn.dataset.action === "delete") deleteGuest(guest);
    });
  });
}

// ---------- Add / Edit Guest Modal ----------

function openGuestModal(guest = null) {
  const form = $("#form-guest");
  form.reset();
  $("#phone-validation-feedback").textContent = "";
  $("#phone-validation-feedback").className = "phone-feedback";
  $("#allow-dup-wrap").style.display = "none";
  form.elements.allow_duplicate.checked = false;
  state.lastPhoneCheck = null;

  if (guest) {
    $("#modal-guest-title").textContent = "Edit Guest";
    form.elements.guest_id.value = guest.id;
    form.elements.salutation.value = guest.salutation || "";
    form.elements.full_name.value = guest.full_name || "";
    form.elements.mobile_raw.value = guest.mobile_raw || guest.whatsapp_e164 || "";
    form.elements.group_category.value = guest.group_category;
    form.elements.host_side.value = guest.host_side;
    form.elements.invited_with.value = guest.invited_with;
    form.elements.dietary_pref.value = guest.dietary_pref;
    form.elements.default_adults.value = guest.default_adults;
    form.elements.default_kids.value = guest.default_kids;
    form.elements.invite_channel.value = guest.invite_channel;
    form.elements.printed_card_status.value = guest.printed_card_status;
    form.elements.city.value = guest.city || "";
    form.elements.outstation.checked = !!guest.outstation;
    form.elements.notes.value = guest.notes || "";
    form.elements.invite_birthday.checked = !!guest.invitations?.birthday?.is_invited;
    form.elements.invite_naming_ceremony.checked = !!guest.invitations?.naming_ceremony?.is_invited;
    if (form.elements.mobile_raw.value) runLivePhoneCheck();
  } else {
    $("#modal-guest-title").textContent = "Add Guest";
    form.elements.guest_id.value = "";
    form.elements.default_adults.value = 2;
    form.elements.default_kids.value = 0;
    form.elements.invite_birthday.checked = true;
    form.elements.invite_naming_ceremony.checked = true;
  }
  openModal("modal-guest");
}

async function runLivePhoneCheck() {
  const form = $("#form-guest");
  const raw = form.elements.mobile_raw.value.trim();
  const fb = $("#phone-validation-feedback");
  const dupWrap = $("#allow-dup-wrap");
  const excludeId = form.elements.guest_id.value;

  if (!raw) {
    fb.textContent = "";
    fb.className = "phone-feedback";
    dupWrap.style.display = "none";
    return;
  }

  const url = `/api/phone/validate?raw=${encodeURIComponent(raw)}${excludeId ? `&exclude_guest_id=${excludeId}` : ""}`;
  try {
    const res = await api(url);
    state.lastPhoneCheck = res;
    if (!res.valid) {
      fb.textContent = `✕ ${res.error}`;
      fb.className = "phone-feedback phone-err";
      dupWrap.style.display = "none";
    } else if (res.duplicates?.length) {
      const names = res.duplicates.map((d) => d.full_name).join(", ");
      fb.textContent = `⚠ Normalized: ${res.display} — already used by: ${names}`;
      fb.className = "phone-feedback phone-dup";
      dupWrap.style.display = "inline-flex";
    } else {
      fb.textContent = `✓ WhatsApp ready: ${res.display}`;
      fb.className = "phone-feedback phone-ok";
      dupWrap.style.display = "none";
      form.elements.allow_duplicate.checked = false;
    }
  } catch {
    fb.textContent = "";
  }
}

async function submitGuestForm(e) {
  e.preventDefault();
  const f = e.target.elements;
  const guestId = f.guest_id.value;
  if (!f.invite_birthday.checked && !f.invite_naming_ceremony.checked) {
    toast("Select at least one event (Birthday or Naming Ceremony)", "err");
    return;
  }

  const payload = {
    full_name: f.full_name.value.trim(),
    salutation: formatSalutation(f.salutation.value),
    mobile_raw: f.mobile_raw.value.trim(),
    group_category: f.group_category.value,
    host_side: f.host_side.value,
    invited_with: f.invited_with.value,
    dietary_pref: f.dietary_pref.value,
    default_adults: Number(f.default_adults.value || 0),
    default_kids: Number(f.default_kids.value || 0),
    invite_channel: f.invite_channel.value,
    printed_card_status: f.printed_card_status.value,
    city: f.city.value.trim(),
    outstation: f.outstation.checked,
    invite_birthday: f.invite_birthday.checked,
    invite_naming_ceremony: f.invite_naming_ceremony.checked,
    notes: f.notes.value.trim(),
    allow_duplicate: f.allow_duplicate.checked,
  };

  try {
    if (guestId) {
      await api(`/api/guests/${guestId}`, { method: "PUT", body: JSON.stringify(payload) });
      toast("Guest updated", "ok");
    } else {
      await api("/api/guests", { method: "POST", body: JSON.stringify(payload) });
      toast("Guest added", "ok");
    }
    closeModal("modal-guest");
    await Promise.all([loadGuests(), loadDashboard()]);
  } catch (err) {
    if (err.status === 409) {
      $("#allow-dup-wrap").style.display = "inline-flex";
      const fb = $("#phone-validation-feedback");
      fb.textContent = `⚠ ${err.message}`;
      fb.className = "phone-feedback phone-dup";
    }
    toast(err.message, "err");
  }
}

async function deleteGuest(guest) {
  if (!confirm(`Delete ${guest.full_name}? Their send logs will also be removed.`)) return;
  try {
    await api(`/api/guests/${guest.id}`, { method: "DELETE" });
    toast("Guest deleted", "ok");
    await Promise.all([loadGuests(), loadDashboard()]);
  } catch (err) {
    toast(err.message, "err");
  }
}

// ---------- Guest Details / Check-in / History ----------

async function openDetailModal(guestId) {
  const g = await api(`/api/guests/${guestId}`);
  $("#md-title").textContent = formatGuestDisplayName(g);
  $("#md-subtitle").textContent = `${g.whatsapp_e164 || "No phone"} · ${g.group_category} · ${g.host_side}`;

  const eventBoxes = ["naming_ceremony", "birthday"]
    .map((slug) => {
      const inv = g.invitations?.[slug];
      if (!inv) return "";
      const title = slug === "birthday" ? "Daughter's Birthday" : "Naming Ceremony";
      const lid = `det-${slug}`;
      return `
        <div class="detail-event-box" data-det-slug="${slug}">
          <div class="card-title-row">
            <strong>${title}</strong>
            <span class="badge ${inv.is_invited ? "badge-ok" : "badge-neutral"}">${inv.is_invited ? "Invited" : "Not Invited"}</span>
          </div>
          ${inv.is_invited ? `
          <div class="form-grid">
            <div class="field"><label for="${lid}-ist">Invite Status</label>
              <select id="${lid}-ist" class="select" data-f="invite_status">${state.config.enums.invite_statuses.map((s) => `<option ${s === inv.invite_status ? "selected" : ""}>${esc(s)}</option>`).join("")}</select>
            </div>
            <div class="field"><label for="${lid}-rsvp">RSVP Status</label>
              <select id="${lid}-rsvp" class="select" data-f="rsvp_status">${state.config.enums.rsvp_statuses.map((s) => `<option ${s === inv.rsvp_status ? "selected" : ""}>${esc(s)}</option>`).join("")}</select>
            </div>
            <div class="field"><label for="${lid}-ad">Confirmed Adults</label>
              <input id="${lid}-ad" class="input" type="number" min="0" data-f="confirmed_adults" value="${inv.confirmed_adults ?? g.default_adults}" />
            </div>
            <div class="field"><label for="${lid}-kd">Confirmed Kids</label>
              <input id="${lid}-kd" class="input" type="number" min="0" data-f="confirmed_kids" value="${inv.confirmed_kids ?? g.default_kids}" />
            </div>
            <div class="field span-2"><label for="${lid}-note">Blessing / Gift Note</label>
              <input id="${lid}-note" class="input" data-f="blessing_or_gift_note" value="${esc(inv.blessing_or_gift_note || "")}" placeholder="Optional thank-you note" />
            </div>
            <div class="field checkbox-field">
              <label class="inline-check"><input type="checkbox" data-f="attended" ${inv.attended ? "checked" : ""} /><span>Attended / Checked-in</span></label>
            </div>
            <div class="field" style="justify-content:flex-end;">
              <button class="btn btn-primary btn-sm" type="button" data-save-det="${slug}">Save ${title}</button>
            </div>
          </div>
          <p class="helper-text">Sent: ${formatDateTime(inv.sent_at)} · Reminder: ${formatDateTime(inv.reminder_sent_at)}</p>` : ""}
        </div>`;
    })
    .join("");

  const logsHtml = (g.send_logs || []).length
    ? g.send_logs
        .map(
          (l) => `<li><strong>${esc(l.event_scope)}</strong> via <code>${esc(l.provider)}</code> — ${esc(l.status)} (${formatDateTime(l.created_at)})</li>`
        )
        .join("")
    : `<li class="muted">No WhatsApp sends logged yet.</li>`;

  $("#md-body").innerHTML = `${eventBoxes}<h3>Send History</h3><ul style="padding-left:18px;margin-top:6px;">${logsHtml}</ul>`;

  $("#md-body")
    .querySelectorAll("[data-save-det]")
    .forEach((btn) => {
      btn.addEventListener("click", async () => {
        const slug = btn.dataset.saveDet;
        const box = btn.closest(".detail-event-box");
        const body = {
          invite_status: box.querySelector('[data-f="invite_status"]').value,
          rsvp_status: box.querySelector('[data-f="rsvp_status"]').value,
          confirmed_adults: Number(box.querySelector('[data-f="confirmed_adults"]').value || 0),
          confirmed_kids: Number(box.querySelector('[data-f="confirmed_kids"]').value || 0),
          blessing_or_gift_note: box.querySelector('[data-f="blessing_or_gift_note"]').value,
          attended: box.querySelector('[data-f="attended"]').checked,
        };
        try {
          await api(`/api/invitations/${guestId}/${slug}`, { method: "PATCH", body: JSON.stringify(body) });
          toast("Saved event details", "ok");
          await Promise.all([loadGuests(), loadDashboard()]);
        } catch (err) {
          toast(err.message, "err");
        }
      });
    });

  openModal("modal-detail");
}

// ---------- Templates & Single Send Modal ----------

function populateTemplateOptions(selectEl, scope) {
  const matching = state.templates.filter((t) => t.event_scope === scope);
  const others = state.templates.filter((t) => t.event_scope !== scope);
  const ordered = [...matching, ...others];
  selectEl.innerHTML = ordered
    .map((t) => `<option value="${t.id}">${esc(t.name)}${t.event_scope === scope ? " ★" : ""}</option>`)
    .join("");
}

function openSendModal(guest) {
  state.sendModalGuest = guest;
  const b = !!guest.invitations?.birthday?.is_invited;
  const n = !!guest.invitations?.naming_ceremony?.is_invited;
  const scope = b && n ? "both" : b ? "birthday" : "naming_ceremony";
  $("#ms-subtitle").textContent = `${formatGuestDisplayName(guest)} · ${guest.whatsapp_e164 || "No phone"}`;
  $("#ms-scope").value = scope;
  populateTemplateOptions($("#ms-template"), scope);
  $("#btn-ms-cloud").style.display = state.config.whatsapp.cloud_api_ready ? "inline-flex" : "none";
  refreshSendModalPreview();
  openModal("modal-send");
}

function linkifyUrls(text) {
  return esc(text || "").replace(
    /(https?:\/\/[^\s<]+)/g,
    '<a class="wa-link" href="$1" target="_blank" rel="noopener noreferrer">$1</a>'
  );
}

function renderWaRichPreview(text) {
  const escaped = esc(text || "");
  return escaped
    .replace(/\*([^*\n]+)\*/g, "<strong>$1</strong>")
    .replace(
      /(https?:\/\/[^\s<]+)/g,
      '<a class="wa-link" href="$1" target="_blank" rel="noopener noreferrer">$1</a>'
    );
}

function setWaPreviewMode(target, mode) {
  const isPreview = mode === "preview";
  const previewEl = $(target === "ms" ? "#ms-message-preview" : "#q-message-preview");
  const textareaEl = $(target === "ms" ? "#ms-message" : "#q-message-text");
  if (previewEl && textareaEl) {
    if (isPreview) {
      previewEl.innerHTML = renderWaRichPreview(textareaEl.value);
    }
    previewEl.style.display = isPreview ? "block" : "none";
    textareaEl.style.display = isPreview ? "none" : "block";
  }
  document.querySelectorAll(`.wa-mode-btn[data-target="${target}"]`).forEach((b) => {
    b.classList.toggle("active", b.dataset.waMode === mode);
  });
}

function renderRsvpHint(el, res) {
  if (!el) return;
  if (res && (res.rsvp_url_mr || res.rsvp_url_en)) {
    const parts = [];
    if (res.rsvp_url_mr) {
      parts.push(`<a class="wa-link" href="${esc(res.rsvp_url_mr)}" target="_blank" rel="noopener noreferrer">मराठी RSVP ↗</a>`);
    }
    if (res.rsvp_url_en) {
      parts.push(`<a class="wa-link" href="${esc(res.rsvp_url_en)}" target="_blank" rel="noopener noreferrer">English RSVP ↗</a>`);
    }
    el.style.display = "block";
    el.innerHTML = `✅ Guest RSVP links: ${parts.join(" · ")}`;
  } else {
    el.style.display = "none";
  }
}

async function refreshSendModalPreview() {
  if (!state.sendModalGuest) return;
  const tplId = Number($("#ms-template").value) || null;
  try {
    const res = await api("/api/whatsapp/preview", {
      method: "POST",
      body: JSON.stringify({
        guest_id: state.sendModalGuest.id,
        scope: $("#ms-scope").value,
        template_id: tplId,
      }),
    });
    $("#ms-message").value = res.rendered_message;
    $("#ms-message-preview").innerHTML = renderWaRichPreview(res.rendered_message);
    renderRsvpHint($("#ms-rsvp-hint"), res);
    setWaPreviewMode("ms", "preview");
  } catch (err) {
    toast(err.message, "err");
  }
}

async function triggerModalSend(provider, markStatus, shouldClose, launchTarget = "web") {
  if (!state.sendModalGuest) return;
  try {
    const res = await api("/api/whatsapp/send", {
      method: "POST",
      body: JSON.stringify({
        guest_id: state.sendModalGuest.id,
        scope: $("#ms-scope").value,
        template_id: Number($("#ms-template").value) || null,
        provider,
        custom_message: $("#ms-message").value,
        mark_status: markStatus,
      }),
    });
    if (provider === "wa_me" && markStatus === "Opened in WA") {
      const targetUrl = pickWhatsAppUrl(res, launchTarget);
      window.open(targetUrl, "_blank", "noopener,noreferrer");
      toast(
        launchTarget === "web"
          ? "Opened WhatsApp Web (emojis preserved) — click Send, then Mark Sent!"
          : "Opened WhatsApp App — if emojis drop, click Copy Text & paste!",
        "ok"
      );
    } else if (res.ok) {
      toast(`Marked as ${res.invite_status}`, "ok");
    } else {
      toast(res.error_detail || "Send failed", "err");
    }
    await Promise.all([loadGuests(), loadDashboard()]);
    if (shouldClose) closeModal("modal-send");
  } catch (err) {
    toast(err.message, "err");
  }
}

// ---------- Batch WhatsApp Queue ----------

async function loadQueue() {
  const params = new URLSearchParams({
    mode: $("#queue-mode").value,
    event: $("#queue-event").value,
    group: $("#queue-group").value,
    side: $("#queue-side").value,
  });
  state.queue = await api(`/api/whatsapp/queue?${params.toString()}`);
  state.queueSelected = new Set(state.queue.map((g) => g.id));
  state.queueIndex = 0;
  const cloudBtn = $("#btn-bulk-cloud-send");
  if (cloudBtn) {
    cloudBtn.style.display = state.config?.whatsapp?.cloud_api_ready ? "inline-flex" : "none";
  }
  renderQueueList();
  renderQueueCompose();
}

function updateBulkSelectedBadge() {
  const count = state.queueSelected.size;
  const badge = $("#bulk-selected-badge");
  if (badge) badge.textContent = `${count} selected`;
  const disabled = count === 0;
  ["#btn-bulk-open-web", "#btn-bulk-cloud-send", "#btn-bulk-mark-sent", "#btn-bulk-copy-broadcast"].forEach((sel) => {
    const el = $(sel);
    if (el) el.disabled = disabled;
  });
}

function renderQueueList() {
  $("#queue-progress-label").textContent = `${state.queue.length} guest${state.queue.length === 1 ? "" : "s"} in queue`;
  updateBulkSelectedBadge();
  const list = $("#queue-list");
  if (!state.queue.length) {
    list.innerHTML = `<li class="muted" style="padding:10px 0;">Empty</li>`;
    return;
  }
  list.innerHTML = state.queue
    .map(
      (g, i) => `
      <li class="queue-item-row">
        <label class="queue-item-check" title="Select ${esc(g.full_name)} for multi-send">
          <input type="checkbox" data-qcheck="${g.id}" ${state.queueSelected.has(g.id) ? "checked" : ""} />
        </label>
        <button class="queue-item ${i === state.queueIndex ? "active" : ""}" data-qi="${i}" type="button">
          <span class="queue-item-name">${esc(g.full_name)}</span>
          <span class="queue-item-sub">
            <span class="mono">${esc(g.whatsapp_e164)}</span>
            <span>${esc(g.recommended_scope.replace("_", " "))}</span>
          </span>
        </button>
      </li>`
    )
    .join("");
  list.querySelectorAll("[data-qcheck]").forEach((cb) =>
    cb.addEventListener("change", () => {
      const id = Number(cb.dataset.qcheck);
      if (cb.checked) state.queueSelected.add(id);
      else state.queueSelected.delete(id);
      updateBulkSelectedBadge();
    })
  );
  list.querySelectorAll("[data-qi]").forEach((btn) =>
    btn.addEventListener("click", () => {
      state.queueIndex = Number(btn.dataset.qi);
      renderQueueList();
      renderQueueCompose();
    })
  );
}

async function runBulkSend(provider, markStatus, openTabs) {
  const guestIds = state.queue.filter((g) => state.queueSelected.has(g.id)).map((g) => g.id);
  if (!guestIds.length) {
    toast("Select at least one guest first", "err");
    return;
  }
  const actionLabel =
    provider === "cloud_api"
      ? `auto-send WhatsApp messages to ${guestIds.length} guest(s) via Cloud API`
      : markStatus === "Sent"
      ? `mark all ${guestIds.length} selected guest(s) as Sent`
      : `prepare & open WhatsApp Web for ${guestIds.length} selected guest(s)`;

  if (guestIds.length > 3 && !confirm(`Proceed to ${actionLabel}?`)) return;

  const scopeChoice = $("#queue-event").value === "all" ? "auto" : $("#queue-event").value;
  const templateId = Number($("#q-template-select")?.value) || null;

  try {
    const res = await api("/api/whatsapp/bulk-send", {
      method: "POST",
      body: JSON.stringify({
        guest_ids: guestIds,
        scope: $("#queue-mode").value === "reminders" ? "reminder" : scopeChoice,
        template_id: templateId,
        provider,
        mark_status: markStatus,
        delay_ms: 600,
      }),
    });

    if (provider === "cloud_api" && res.cloud_api_ready === false) {
      toast(res.detail || "Meta Cloud API not configured", "err");
      return;
    }

    state.lastBulkResults = res.results || [];
    let openedCount = 0;
    let blockedCount = 0;
    if (openTabs) {
      // Open up to 5 tabs immediately to respect browser popup limits; remaining get one-click links below
      const maxAutoOpen = 5;
      for (const r of state.lastBulkResults) {
        if (!r.ok) continue;
        if (openedCount >= maxAutoOpen) {
          blockedCount += 1;
          continue;
        }
        const url = pickWhatsAppUrl(r, "web");
        const win = window.open(url, "_blank", "noopener,noreferrer");
        if (win) openedCount += 1;
        else blockedCount += 1;
      }
    }

    renderBulkResults(res, openTabs ? { openedCount, blockedCount } : null);
    if (provider === "cloud_api") {
      toast(`Cloud API done: ${res.summary.ok} sent, ${res.summary.failed} failed`, res.summary.failed ? "err" : "ok");
    } else if (markStatus === "Sent") {
      toast(`Marked ${res.summary.ok} guest(s) as Sent!`, "ok");
      await loadQueue();
    } else {
      const msg = blockedCount
        ? `Prepared ${res.summary.ok} invites — opened ${openedCount} tab(s), ${blockedCount} ready in the list below`
        : `Opened WhatsApp Web for all ${openedCount} selected guest(s)!`;
      toast(msg, "ok");
    }
    loadDashboard();
  } catch (err) {
    toast(err.message, "err");
  }
}

function renderBulkResults(res, tabStats) {
  const panel = $("#bulk-results-panel");
  if (!panel) return;
  panel.style.display = "block";
  const s = res.summary || { total: 0, ok: 0, failed: 0, skipped: 0 };
  const rows = (res.results || [])
    .map((r) => {
      const targetUrl = pickWhatsAppUrl(r, "web");
      return `
        <li class="bulk-result-row">
          <div>
            <strong>${esc(r.full_name)}</strong>
            <span class="mono muted" style="margin-left:6px;">${esc(r.recipient_e164 || "")}</span>
            ${r.error_detail ? `<div class="phone-err">${esc(r.error_detail)}</div>` : ""}
          </div>
          <div style="display:flex;gap:6px;align-items:center;">
            <span class="badge ${r.ok ? "badge-ok" : "badge-danger"}">${esc(r.invite_status || r.status)}</span>
            ${r.ok && targetUrl ? `<a class="btn btn-wa btn-sm" href="${esc(targetUrl)}" target="_blank" rel="noopener noreferrer">Open ↗</a>` : ""}
          </div>
        </li>`;
    })
    .join("");

  panel.innerHTML = `
    <div class="bulk-results-head">
      <div>
        <strong>Batch Result:</strong> ${s.ok} ready/sent · ${s.failed} failed · ${s.skipped} skipped
        ${tabStats?.blockedCount ? `<span class="muted"> (${tabStats.blockedCount} tab(s) waiting below — click Open ↗ or allow popups)</span>` : ""}
      </div>
      <button type="button" class="btn btn-ghost btn-sm" id="btn-hide-bulk-results">Dismiss</button>
    </div>
    <ul class="bulk-results-list">${rows}</ul>
  `;
  const closeBtn = $("#btn-hide-bulk-results");
  if (closeBtn) closeBtn.addEventListener("click", () => (panel.style.display = "none"));
}

async function copyBroadcastPayload() {
  const selected = state.queue.filter((g) => state.queueSelected.has(g.id) && g.whatsapp_e164);
  if (!selected.length) {
    toast("No selected guests with mobile numbers", "err");
    return;
  }
  const numbers = selected.map((g) => g.whatsapp_e164).join(", ");
  const rawMsg = ($("#q-message-text")?.value || "").trim();
  // Remove single-guest greeting line so it reads cleanly in a WhatsApp Broadcast List
  const genericMsg = rawMsg
    .replace(/^(सस्नेह नमस्कार|नमस्कार|Dear|Hello|Hi)[^\n]*\n+/im, "")
    .trim();
  const payload = `NUMBERS (${selected.length}):\n${numbers}\n\nMESSAGE:\n${genericMsg}`;
  await copyText(payload);
}

async function renderQueueCompose() {
  if (!state.queue.length) {
    $("#queue-empty-state").style.display = "block";
    $("#queue-active-state").style.display = "none";
    return;
  }
  $("#queue-empty-state").style.display = "none";
  $("#queue-active-state").style.display = "block";

  const g = state.queue[state.queueIndex];
  const scopeLabel = {
    both: "Combined Invite (Both)",
    birthday: "Birthday Only",
    naming_ceremony: "Naming Ceremony Only",
    reminder: "RSVP Reminder",
    thank_you: "Thank You",
  }[g.recommended_scope] || g.recommended_scope;

  $("#q-scope-badge").textContent = scopeLabel;
  $("#q-guest-name").textContent = formatGuestDisplayName(g);
  $("#q-guest-meta").textContent = `${g.group_category} · ${g.host_side} · ${g.default_adults}A + ${g.default_kids}K`;
  $("#q-guest-phone").textContent = g.whatsapp_e164 || "";
  $("#q-dup-badge").style.display = g.is_duplicate_phone ? "inline-flex" : "none";
  $("#q-scope-select").value = g.recommended_scope;
  populateTemplateOptions($("#q-template-select"), g.recommended_scope);
  $("#btn-q-cloud-send").style.display = state.config.whatsapp.cloud_api_ready ? "inline-flex" : "none";
  await refreshQueuePreview();
}

async function refreshQueuePreview() {
  const g = state.queue[state.queueIndex];
  if (!g) return;
  try {
    const res = await api("/api/whatsapp/preview", {
      method: "POST",
      body: JSON.stringify({
        guest_id: g.id,
        scope: $("#q-scope-select").value,
        template_id: Number($("#q-template-select").value) || null,
      }),
    });
    $("#q-message-text").value = res.rendered_message;
    $("#q-message-preview").innerHTML = renderWaRichPreview(res.rendered_message);
    renderRsvpHint($("#q-rsvp-hint"), res);
    setWaPreviewMode("q", "preview");
    const hint = $("#q-media-hint");
    if (res.media_url) {
      hint.style.display = "block";
      hint.innerHTML = `💌 E-invite card link included automatically: <a class="wa-link" href="${esc(res.media_url)}" target="_blank" rel="noopener noreferrer">${esc(res.media_url)}</a>`;
    } else {
      hint.style.display = "none";
    }
  } catch (err) {
    toast(err.message, "err");
  }
}

async function triggerQueueSend(provider, markStatus, advance, launchTarget = "web") {
  const g = state.queue[state.queueIndex];
  if (!g) return;
  try {
    const res = await api("/api/whatsapp/send", {
      method: "POST",
      body: JSON.stringify({
        guest_id: g.id,
        scope: $("#q-scope-select").value,
        template_id: Number($("#q-template-select").value) || null,
        provider,
        custom_message: $("#q-message-text").value,
        mark_status: markStatus,
      }),
    });
    if (provider === "wa_me" && markStatus === "Opened in WA") {
      const targetUrl = pickWhatsAppUrl(res, launchTarget);
      window.open(targetUrl, "_blank", "noopener,noreferrer");
      toast(
        launchTarget === "web"
          ? `Opened WhatsApp Web (emoji-safe) for ${g.full_name}`
          : `Opened WhatsApp App for ${g.full_name} — use Copy Text if emojis drop`,
        "ok"
      );
    } else if (res.ok) {
      toast(`${g.full_name} → ${res.invite_status}`, "ok");
    } else {
      toast(res.error_detail || "Cloud API send failed", "err");
    }
    loadDashboard();
    if (advance) {
      state.queue.splice(state.queueIndex, 1);
      if (state.queueIndex >= state.queue.length) state.queueIndex = 0;
      renderQueueList();
      renderQueueCompose();
    }
  } catch (err) {
    toast(err.message, "err");
  }
}

// ---------- Events, Settings & Templates ----------

async function loadEventsAndSettings() {
  const [events, settings] = await Promise.all([api("/api/events"), api("/api/settings")]);
  state.events = events;

  const map = { naming_ceremony: $("#form-event-naming"), birthday: $("#form-event-birthday") };
  for (const ev of events) {
    const form = map[ev.slug];
    if (!form) continue;
    for (const [k, v] of Object.entries(ev)) {
      if (form.elements[k]) form.elements[k].value = v ?? "";
    }
  }
  const namingEv = events.find((e) => e.slug === "naming_ceremony");
  const birthdayEv = events.find((e) => e.slug === "birthday");
  const mapsUrl = namingEv?.maps_url || birthdayEv?.maps_url || "";
  const ovMap = $("#ov-maps-link");
  if (ovMap) {
    if (mapsUrl) {
      ovMap.href = mapsUrl;
      ovMap.style.display = "inline-flex";
    } else {
      ovMap.style.display = "none";
    }
  }
  const honoree = namingEv?.honoree_name;
  const sig = settings.family_signature || "";
  if (honoree && honoree !== "Our Little Princess") {
    $("#app-subtitle").textContent = `${honoree} — वाढदिवस आणि नामकरण सोहळा${sig ? ` · ${sig}` : ""}`;
  }
  updateCountdownPill(namingEv?.event_date || birthdayEv?.event_date || "");

  const sf = $("#form-global-settings");
  sf.elements.default_country_code.value = settings.default_country_code || "91";
  sf.elements.family_signature.value = settings.family_signature || "Our Family";
  sf.elements.combined_invite_preference.value = settings.combined_invite_preference || "combined";
  if (sf.elements.rsvp_meal_options) sf.elements.rsvp_meal_options.value = settings.rsvp_meal_options || "Veg";
  if (sf.elements.rsvp_default_meal) sf.elements.rsvp_default_meal.value = settings.rsvp_default_meal || "Veg";
}

function updateCountdownPill(isoDate) {
  const pill = $("#countdown-pill");
  if (!pill) return;
  if (!isoDate) {
    pill.style.display = "none";
    return;
  }
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const target = new Date(`${isoDate}T00:00:00`);
  if (Number.isNaN(target.getTime())) {
    pill.style.display = "none";
    return;
  }
  const days = Math.round((target - today) / (1000 * 60 * 60 * 24));
  pill.style.display = "inline-flex";
  if (days > 1) pill.textContent = `🎉 ${days} days to go`;
  else if (days === 1) pill.textContent = "🎉 Tomorrow!";
  else if (days === 0) pill.textContent = "🎉 Today's the Celebration!";
  else pill.textContent = `✨ Celebrated ${Math.abs(days)}d ago`;
}

async function saveEventForm(e, slug) {
  e.preventDefault();
  const fd = new FormData(e.target);
  const payload = Object.fromEntries(fd.entries());
  try {
    await api(`/api/events/${slug}`, { method: "PUT", body: JSON.stringify(payload) });
    toast("Event details saved", "ok");
    await Promise.all([loadEventsAndSettings(), loadDashboard()]);
  } catch (err) {
    toast(err.message, "err");
  }
}

async function saveGlobalSettings(e) {
  e.preventDefault();
  const payload = Object.fromEntries(new FormData(e.target).entries());
  try {
    await api("/api/settings", { method: "PUT", body: JSON.stringify(payload) });
    toast("Preferences saved", "ok");
  } catch (err) {
    toast(err.message, "err");
  }
}

async function loadTemplates() {
  state.templates = await api("/api/templates");
  const container = $("#templates-list");
  container.innerHTML = state.templates
    .map(
      (t) => `
      <div class="template-card">
        <div class="card-title-row" style="margin-bottom:0;">
          <strong>${esc(t.name)}</strong>
          <span class="badge ${t.event_scope === "birthday" ? "badge-birthday" : t.event_scope === "naming_ceremony" ? "badge-naming" : "badge-neutral"}">${esc(t.event_scope)}</span>
        </div>
        <pre class="template-preview">${esc(t.body)}</pre>
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <span class="muted" style="font-size:0.76rem;">${t.is_default ? "★ Default" : ""}${t.wa_template_name ? ` · Meta: ${esc(t.wa_template_name)}` : ""}</span>
          <button class="btn btn-secondary btn-sm" data-edit-tpl="${t.id}" type="button">Edit</button>
        </div>
      </div>`
    )
    .join("");
  container.querySelectorAll("[data-edit-tpl]").forEach((btn) =>
    btn.addEventListener("click", () => {
      const tpl = state.templates.find((x) => x.id === Number(btn.dataset.editTpl));
      openTemplateModal(tpl);
    })
  );
}

function openTemplateModal(tpl) {
  const f = $("#form-template").elements;
  if (tpl) {
    $("#mt-title").textContent = "Edit Template";
    f.id.value = tpl.id;
    f.name.value = tpl.name;
    f.event_scope.value = tpl.event_scope;
    f.body.value = tpl.body;
    f.wa_template_name.value = tpl.wa_template_name || "";
    f.is_default.checked = !!tpl.is_default;
    $("#btn-delete-template").style.display = "inline-flex";
  } else {
    $("#mt-title").textContent = "New Template";
    $("#form-template").reset();
    f.id.value = "";
    $("#btn-delete-template").style.display = "none";
  }
  openModal("modal-template");
}

async function saveTemplate(e) {
  e.preventDefault();
  const f = e.target.elements;
  const payload = {
    name: f.name.value.trim(),
    event_scope: f.event_scope.value,
    body: f.body.value,
    wa_template_name: f.wa_template_name.value.trim(),
    is_default: f.is_default.checked,
  };
  try {
    if (f.id.value) {
      await api(`/api/templates/${f.id.value}`, { method: "PUT", body: JSON.stringify(payload) });
    } else {
      await api("/api/templates", { method: "POST", body: JSON.stringify(payload) });
    }
    toast("Template saved", "ok");
    closeModal("modal-template");
    loadTemplates();
  } catch (err) {
    toast(err.message, "err");
  }
}

async function deleteTemplate() {
  const id = $("#form-template").elements.id.value;
  if (!id || !confirm("Delete this message template?")) return;
  try {
    await api(`/api/templates/${id}`, { method: "DELETE" });
    toast("Template deleted", "ok");
    closeModal("modal-template");
    loadTemplates();
  } catch (err) {
    toast(err.message, "err");
  }
}

// ---------- Send Logs ----------

async function loadLogs() {
  const logs = await api("/api/send-logs");
  const tbody = $("#logs-tbody");
  const empty = $("#logs-empty");
  if (!logs.length) {
    tbody.innerHTML = "";
    empty.style.display = "block";
    return;
  }
  empty.style.display = "none";
  tbody.innerHTML = logs
    .map(
      (l) => `
      <tr>
        <td data-label="Time" style="white-space:nowrap;">${formatDateTime(l.created_at)}</td>
        <td data-label="Guest"><strong>${esc(formatGuestDisplayName(l))}</strong></td>
        <td data-label="Mobile" class="mono">${esc(l.recipient_e164)}</td>
        <td data-label="Scope"><span class="badge badge-neutral">${esc(l.event_scope)}</span></td>
        <td data-label="Provider"><code>${esc(l.provider)}</code></td>
        <td data-label="Status"><span class="badge ${statusBadgeClass(l.status === "sent" ? "Sent" : l.status === "failed" ? "Failed" : "Opened in WA")}">${esc(l.status)}</span></td>
        <td data-label="Message" class="log-msg-cell" title="${esc(l.rendered_message)}"><div class="log-msg-body">${linkifyUrls(l.rendered_message)}</div></td>
      </tr>`
    )
    .join("");
}

// ---------- CSV Import ----------

function openImportModal() {
  $("#csv-file-input").value = "";
  $("#csv-preview-area").innerHTML = "";
  $("#btn-csv-commit").disabled = true;
  openModal("modal-import");
}

async function runCsvImport(commit) {
  const file = $("#csv-file-input").files[0];
  if (!file) {
    toast("Please choose a CSV file first", "err");
    return;
  }
  const fd = new FormData();
  fd.append("file", file);
  const skipDups = $("#csv-skip-dups").checked ? "true" : "false";
  try {
    const res = await api(`/api/import/csv?commit=${commit ? "true" : "false"}&skip_duplicates=${skipDups}`, {
      method: "POST",
      body: fd,
    });
    const s = res.summary;
    const rowsHtml = res.rows
      .slice(0, 40)
      .map(
        (r) => `
        <tr>
          <td>${r.row}</td>
          <td>${esc(r.name)}</td>
          <td class="mono">${esc(r.phone || "")}</td>
          <td><span class="badge ${r.status === "error" ? "badge-danger" : r.status === "duplicate_skipped" ? "badge-warn" : "badge-ok"}">${esc(r.status)}</span></td>
          <td>${esc(r.reason || r.events || "")}</td>
        </tr>`
      )
      .join("");
    $("#csv-preview-area").innerHTML = `
      <div class="alert-banner alert-warn" style="margin-top:8px;">
        <span>${commit ? "Imported" : "Ready"}: <strong>${s.ready_or_imported}</strong> · Skipped duplicates: <strong>${s.skipped}</strong> · Errors: <strong>${s.errors}</strong></span>
      </div>
      <div class="table-wrap" style="max-height:240px;border:1px solid var(--border);border-radius:10px;">
        <table class="data-table"><thead><tr><th>Row</th><th>Name</th><th>Phone</th><th>Status</th><th>Details</th></tr></thead><tbody>${rowsHtml}</tbody></table>
      </div>`;
    $("#btn-csv-commit").disabled = commit || s.ready_or_imported === 0;
    if (commit) {
      toast(`Imported ${s.ready_or_imported} guests!`, "ok");
      await Promise.all([loadGuests(), loadDashboard()]);
    }
  } catch (err) {
    toast(err.message, "err");
  }
}

init().catch((err) => {
  console.error(err);
  toast(`Failed to load app: ${err.message}`, "err");
});
