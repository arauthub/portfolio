const I18N = {
  mr: {
    kicker: "सस्नेह निमंत्रण",
    title: "राऊत परिवार · RSVP",
    docTitle: "RSVP · सस्नेह निमंत्रण — राऊत परिवार",
    loading: "माहिती लोड होत आहे…",
    errorTitle: "निमंत्रण सापडले नाही",
    errorDesc: "ही वैयक्तिक RSVP लिंक अवैध आहे किंवा मुदत संपली आहे. कृपया व्हॉट्सॲपवर पाठवलेली लिंक पुन्हा तपासा.",
    closedTitle: "RSVP नोंदणी बंद झाली आहे",
    closedDesc: "या कार्यक्रमासाठी RSVP प्रतिसाद स्वीकारणे आता बंद झाले आहे. कृपया थेट संपर्क साधा.",
    greeting: (name) => `नमस्कार ${name} 🙏`,
    inviteIntro: "दोन्ही आनंदसोहळ्यांसाठी एकत्रित उपस्थिती व सदस्य संख्या कळवावी, ही नम्र विनंती.",
    combinedBadge: "🌸 एकत्रित आनंदसोहळा",
    eventTitlesFallback: {
      birthday: "🎂 आर्याचा पाचवा वाढदिवस",
      naming_ceremony: "👶 धाकट्या लेकीचा नामकरण सोहळा",
    },
    dateFallback: "शुक्रवार, २५ डिसेंबर २०२६",
    timeFallback: "सायंकाळी ५:०० वाजल्यापासून",
    venueFallback: "लक्ष्मीनगर, निमगाव केतकी, राम डेअरीजवळ.",
    mapsLabel: "Google Maps दिशा पहा ↗",
    dressLabel: "पेहराव",
    attendanceLabel: "तुमची उपस्थिती",
    choices: {
      Confirmed: "येत आहोत 🎉",
      Maybe: "नक्की नाही 🤔",
      Declined: "येता येणार नाही 🙏",
    },
    adultsLabel: "प्रौढ (Adults)",
    kidsLabel: "लहान मुले (Kids)",
    noteLabel: "शुभेच्छा किंवा संदेश (ऐच्छिक)",
    notePlaceholder: "आर्या व आमच्या चिमुकलीसाठी शुभेच्छा लिहा…",
    dietaryLabel: "जेवणाची पसंती",
    dietary: {
      Veg: "शाकाहारी (Veg)",
      "Non-Veg": "मांसाहारी (Non-Veg)",
      Jain: "जैन (Jain)",
      Mixed: "मिश्र (Mixed)",
      Unknown: "नंतर कळवू",
    },
    submitBtn: "RSVP जतन करा",
    savingBtn: "जतन होत आहे…",
    footnote: "तुम्ही हीच लिंक पुन्हा उघडून कधीही तुमचा प्रतिसाद बदलू शकता.",
    selectStatusErr: "कृपया तुमचा उपस्थितीचा प्रतिसाद निवडा.",
    successTitle: "मनःपूर्वक धन्यवाद! 🌸",
    successDesc: "तुमचा RSVP प्रतिसाद यशस्वीरीत्या जतन झाला आहे. तुमची उपस्थिती आमच्यासाठी खूप आनंदाची असेल!",
    editAgain: "माहिती बदला",
  },
  en: {
    kicker: "Warm Invitation",
    title: "Raut Family · RSVP",
    docTitle: "RSVP · Warm Invitation — Raut Family",
    loading: "Loading your invitation…",
    errorTitle: "Invitation Not Found",
    errorDesc: "This personal RSVP link looks invalid or expired. Please check the link sent to you on WhatsApp.",
    closedTitle: "RSVP Submissions Closed",
    closedDesc: "RSVP responses are now closed for this celebration. Please reach out to us directly.",
    greeting: (name) => `Hello ${name} 🙏`,
    inviteIntro: "Kindly confirm your attendance and guest count for our celebration together!",
    combinedBadge: "🌸 Twin Celebrations",
    eventTitlesFallback: {
      birthday: "🎂 Aarya's 5th Birthday",
      naming_ceremony: "👶 Baby's Naming Ceremony",
    },
    dateFallback: "Friday, 25 December 2026",
    timeFallback: "5:00 PM onwards",
    venueFallback: "Lakshminagar, Nimgaon Ketki, near Ram Dairy.",
    mapsLabel: "Open in Google Maps ↗",
    dressLabel: "Dress Code",
    attendanceLabel: "Your Attendance",
    choices: {
      Confirmed: "Attending 🎉",
      Maybe: "Maybe 🤔",
      Declined: "Unable to attend 🙏",
    },
    adultsLabel: "Adults",
    kidsLabel: "Kids",
    noteLabel: "Blessings or Note (Optional)",
    notePlaceholder: "Leave a warm message for Aarya and our little one…",
    dietaryLabel: "Meal Preference",
    dietary: {
      Veg: "Veg",
      "Non-Veg": "Non-Veg",
      Jain: "Jain",
      Mixed: "Mixed",
      Unknown: "Decide later",
    },
    submitBtn: "Save RSVP",
    savingBtn: "Saving…",
    footnote: "You can reopen this same link anytime to update your response.",
    selectStatusErr: "Please choose your attendance response.",
    successTitle: "Thank You So Much! 🌸",
    successDesc: "Your RSVP has been saved. Your presence will make our celebration truly special!",
    editAgain: "Update Response",
  },
};

let currentLang = "mr";
let currentToken = null;
let inviteData = null;
let selectedStatus = "";
let confirmedAdults = 2;
let confirmedKids = 0;
let selectedDietary = "Veg";

const $ = (id) => document.getElementById(id);

function showView(viewId) {
  ["view-loading", "view-error", "view-form", "view-success"].forEach((id) => {
    const el = $(id);
    if (el) el.hidden = id !== viewId;
  });
}

function getTokenFromPath() {
  const m = window.location.pathname.match(/^\/rsvp\/([^/]+)$/);
  return m ? decodeURIComponent(m[1]) : null;
}

function getLangFromQuery() {
  const params = new URLSearchParams(window.location.search);
  const q = (params.get("lang") || "").toLowerCase();
  return q === "en" ? "en" : "mr";
}

function setLang(lang) {
  currentLang = lang === "en" ? "en" : "mr";
  document.documentElement.lang = currentLang;
  document.querySelectorAll(".rsvp-lang-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.lang === currentLang);
  });
  const url = new URL(window.location.href);
  url.searchParams.set("lang", currentLang);
  window.history.replaceState({}, "", url.toString());
  applyTranslations();
  if (inviteData) {
    renderForm();
    if (selectedStatus) {
      renderSuccessView();
    }
  }
}

function applyTranslations() {
  const t = I18N[currentLang];
  document.title = t.docTitle;
  $("ui-kicker").textContent = t.kicker;
  $("ui-title").textContent = t.title;
  $("ui-loading").textContent = t.loading;
  $("ui-error-title").textContent = t.errorTitle;
  $("ui-error-desc").textContent = t.errorDesc;
  $("ui-combined-badge").textContent = t.combinedBadge;
  $("ui-attendance-label").textContent = t.attendanceLabel;
  $("ui-adults-label").textContent = t.adultsLabel;
  $("ui-kids-label").textContent = t.kidsLabel;
  $("ui-dietary-label").textContent = t.dietaryLabel;
  $("ui-note-label").textContent = t.noteLabel;
  $("rsvp-note").placeholder = t.notePlaceholder;
  $("ui-submit-btn").textContent = t.submitBtn;
  $("ui-footnote").textContent = t.footnote;
  $("ui-success-title").textContent = t.successTitle;
  $("ui-success-desc").textContent = t.successDesc;
  $("ui-success-sig").textContent =
    currentLang === "en" ? `— ${inviteData?.family_signature || "Raut Family"} ❤️` : "— राऊत परिवार ❤️";
  $("ui-edit-again").textContent = t.editAgain;
  $("ui-footer-sig").textContent = currentLang === "en" ? "Raut Family ❤️" : "राऊत परिवार ❤️";
}

function renderCardHero() {
  if (!inviteData || !inviteData.cards) return;
  const card = inviteData.cards[currentLang] || inviteData.cards.mr;
  const wrap = $("guest-card-wrap");
  const img = $("guest-card-img");
  if (card && card.url) {
    img.src = card.url;
    wrap.hidden = false;
  } else {
    wrap.hidden = true;
  }
}

function hasDevanagari(str) {
  return /[\u0900-\u097F]/.test(str || "");
}

function renderCombinedCeremonies() {
  const t = I18N[currentLang];
  const list = $("ceremonies-list");
  list.innerHTML = "";
  const events = inviteData.events || [];

  events.forEach((ev) => {
    const item = document.createElement("div");
    item.className = "rsvp-ceremony-item";
    let titleText;
    if (currentLang === "mr") {
      titleText = hasDevanagari(ev.title_mr)
        ? ev.title_mr
        : t.eventTitlesFallback[ev.slug] || ev.title_mr || ev.title;
    } else {
      titleText =
        ev.title && !hasDevanagari(ev.title)
          ? ev.title
          : t.eventTitlesFallback[ev.slug] || ev.slug;
    }
    const prefix = ev.slug === "birthday" ? "🎂 " : ev.slug === "naming_ceremony" ? "👶 " : "✨ ";
    item.textContent = titleText.startsWith("🎂") || titleText.startsWith("👶") ? titleText : prefix + titleText;
    list.appendChild(item);
  });

  const primary = events[0] || {};
  const meta = $("combined-meta");
  meta.innerHTML = "";

  const addMetaLine = (icon, text) => {
    if (!text) return;
    const row = document.createElement("div");
    row.className = "rsvp-meta-row";
    row.textContent = `${icon} ${text}`;
    meta.appendChild(row);
  };

  const dateVal =
    currentLang === "mr"
      ? hasDevanagari(primary.date_text) ? primary.date_text : t.dateFallback
      : primary.date_text && !hasDevanagari(primary.date_text) ? primary.date_text : t.dateFallback;
  const timeVal =
    currentLang === "mr"
      ? hasDevanagari(primary.time_text) ? primary.time_text : t.timeFallback
      : primary.time_text && !hasDevanagari(primary.time_text) ? primary.time_text : t.timeFallback;
  const rawVenue = primary.venue_address || primary.venue_name || "";
  const venueVal =
    currentLang === "mr"
      ? hasDevanagari(rawVenue) ? rawVenue : t.venueFallback
      : rawVenue && !hasDevanagari(rawVenue) ? rawVenue : t.venueFallback;

  addMetaLine("📅", dateVal);
  addMetaLine("🕔", timeVal);
  addMetaLine("📍", venueVal);

  if (primary.maps_url) {
    const mapLink = document.createElement("a");
    mapLink.href = primary.maps_url;
    mapLink.target = "_blank";
    mapLink.rel = "noopener noreferrer";
    mapLink.className = "rsvp-map-link";
    mapLink.textContent = `🗺️ ${t.mapsLabel}`;
    meta.appendChild(mapLink);
  }
}

function renderChoices() {
  const t = I18N[currentLang];
  const grid = $("choice-grid");
  grid.innerHTML = "";

  ["Confirmed", "Maybe", "Declined"].forEach((status) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "rsvp-choice-btn" + (selectedStatus === status ? " selected" : "");
    btn.dataset.status = status;
    btn.textContent = t.choices[status];
    btn.addEventListener("click", () => {
      selectedStatus = status;
      grid.querySelectorAll(".rsvp-choice-btn").forEach((b) => {
        b.classList.toggle("selected", b.dataset.status === status);
      });
      $("counts-grid").hidden = status === "Declined";
      $("submit-error").hidden = true;
    });
    grid.appendChild(btn);
  });

  $("counts-grid").hidden = selectedStatus === "Declined";
  $("count-adults").textContent = String(confirmedAdults);
  $("count-kids").textContent = String(confirmedKids);
}

function renderDietary() {
  const t = I18N[currentLang];
  const container = $("dietary-options");
  container.innerHTML = "";
  const opts =
    Array.isArray(inviteData?.dietary_options) && inviteData.dietary_options.length > 0
      ? inviteData.dietary_options
      : ["Veg"];
  if (!opts.includes(selectedDietary)) {
    selectedDietary = inviteData?.default_dietary_pref || opts[0];
  }

  opts.forEach((opt) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "rsvp-diet-pill" + (selectedDietary === opt ? " selected" : "");
    btn.textContent = t.dietary[opt] || opt;
    btn.addEventListener("click", () => {
      selectedDietary = opt;
      container.querySelectorAll(".rsvp-diet-pill").forEach((b) => b.classList.remove("selected"));
      btn.classList.add("selected");
    });
    container.appendChild(btn);
  });
}

function renderSuccessView() {
  const t = I18N[currentLang];
  const summaryEl = $("ui-success-summary");
  if (summaryEl && selectedStatus) {
    const statusLabel = t.choices[selectedStatus] || selectedStatus;
    const mealLabel = t.dietary[selectedDietary] || selectedDietary;
    if (selectedStatus === "Declined") {
      summaryEl.textContent = `${inviteData?.display_name ? `${inviteData.display_name} · ` : ""}${statusLabel}`;
    } else {
      const paxLabel =
        currentLang === "mr"
          ? `${confirmedAdults} प्रौढ, ${confirmedKids} मुले`
          : `${confirmedAdults} Adults, ${confirmedKids} Kids`;
      summaryEl.textContent = `${inviteData?.display_name ? `${inviteData.display_name} · ` : ""}${statusLabel} · ${paxLabel} · ${mealLabel}`;
    }
    summaryEl.hidden = false;
  }
  $("ui-success-sig").textContent =
    currentLang === "en" ? `— ${inviteData?.family_signature || "Raut Family"} ❤️` : "— राऊत परिवार ❤️";
}
function renderForm() {
  const t = I18N[currentLang];
  $("ui-greeting").textContent = t.greeting(inviteData.display_name);
  $("ui-invite-intro").textContent = t.inviteIntro;
  renderCardHero();
  renderCombinedCeremonies();
  renderChoices();
  renderDietary();
  $("rsvp-note").value = inviteData.response?.blessing_or_gift_note || "";

  if (inviteData.rsvp_open === false) {
    $("ui-submit-btn").disabled = true;
    $("submit-error").textContent = t.closedDesc;
    $("submit-error").hidden = false;
  }
}

async function handleRsvpSubmit(e) {
  e.preventDefault();
  const t = I18N[currentLang];
  const errEl = $("submit-error");
  errEl.hidden = true;

  if (!selectedStatus) {
    errEl.textContent = t.selectStatusErr;
    errEl.hidden = false;
    return;
  }

  const btn = $("ui-submit-btn");
  btn.disabled = true;
  btn.textContent = t.savingBtn;

  try {
    const res = await fetch(`/api/rsvp/${encodeURIComponent(currentToken)}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        rsvp_status: selectedStatus,
        confirmed_adults: selectedStatus === "Declined" ? 0 : confirmedAdults,
        confirmed_kids: selectedStatus === "Declined" ? 0 : confirmedKids,
        dietary_pref: selectedDietary,
        blessing_or_gift_note: $("rsvp-note").value.trim(),
        website: $("hp-website").value,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Save failed");
    }
    inviteData.response = {
      ...(inviteData.response || {}),
      rsvp_status: selectedStatus,
      confirmed_adults: selectedStatus === "Declined" ? 0 : confirmedAdults,
      confirmed_kids: selectedStatus === "Declined" ? 0 : confirmedKids,
      dietary_pref: selectedDietary,
      blessing_or_gift_note: $("rsvp-note").value.trim(),
    };
    renderSuccessView();
    showView("view-success");
  } catch (err) {
    errEl.textContent = err.message;
    errEl.hidden = false;
  } finally {
    btn.disabled = false;
    btn.textContent = t.submitBtn;
  }
}

async function loadGuestRsvp(token) {
  showView("view-loading");
  try {
    const res = await fetch(`/api/rsvp/${encodeURIComponent(token)}?lang=${currentLang}`);
    if (!res.ok) {
      showView("view-error");
      return;
    }
    inviteData = await res.json();
    const resp = inviteData.response || {};
    selectedStatus = resp.rsvp_status && resp.rsvp_status !== "Pending" ? resp.rsvp_status : "";
    confirmedAdults = resp.confirmed_adults ?? inviteData.default_adults ?? 2;
    confirmedKids = resp.confirmed_kids ?? inviteData.default_kids ?? 0;
    selectedDietary = resp.dietary_pref || inviteData.default_dietary_pref || "Veg";
    renderForm();
    if (selectedStatus) {
      renderSuccessView();
      showView("view-success");
    } else {
      showView("view-form");
    }
  } catch {
    showView("view-error");
  }
}

function init() {
  currentLang = getLangFromQuery();
  currentToken = getTokenFromPath();

  document.querySelectorAll(".rsvp-lang-btn").forEach((btn) => {
    btn.addEventListener("click", () => setLang(btn.dataset.lang));
  });

  document.querySelectorAll(".rsvp-step-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const which = btn.dataset.step;
      const delta = Number(btn.dataset.delta || 0);
      if (which === "adults") {
        confirmedAdults = Math.max(0, Math.min(50, confirmedAdults + delta));
        $("count-adults").textContent = String(confirmedAdults);
      } else if (which === "kids") {
        confirmedKids = Math.max(0, Math.min(50, confirmedKids + delta));
        $("count-kids").textContent = String(confirmedKids);
      }
    });
  });

  $("rsvp-form").addEventListener("submit", handleRsvpSubmit);
  $("ui-edit-again").addEventListener("click", () => showView("view-form"));

  setLang(currentLang);
  if (currentToken) {
    loadGuestRsvp(currentToken);
  } else {
    showView("view-error");
  }
}

init();
