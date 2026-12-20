const I18N = {
  mr: {
    kicker: "सस्नेह निमंत्रण",
    title: "राऊत परिवार · RSVP",
    loading: "माहिती लोड होत आहे…",
    errorTitle: "लिंक सापडली नाही",
    errorDesc: "ही RSVP लिंक अवैध आहे किंवा बदलली आहे. कृपया तुमचा मोबाईल क्रमांक टाकून तुमचे निमंत्रण शोधा.",
    goLookup: "मोबाईल क्रमांकाने शोधा",
    lookupHeading: "तुमची उपस्थिती कळवा (RSVP)",
    lookupDesc: "तुमचे वैयक्तिक निमंत्रण उघडण्यासाठी कृपया तुमचा नोंदवलेला व्हॉट्सॲप / मोबाईल क्रमांक टाका.",
    lookupPlaceholder: "उदा. 98765 43210",
    lookupBtn: "निमंत्रण शोधा",
    lookupOpen: "उघडा →",
    lookupNotFound: "या मोबाईल क्रमांकासाठी निमंत्रण सापडले नाही. कृपया क्रमांक तपासा किंवा आम्हाला संपर्क साधा.",
    lookupInvalid: "कृपया वैध मोबाईल क्रमांक टाका.",
    greeting: (name) => `नमस्कार ${name} 🙏`,
    inviteIntro: "खालील कार्यक्रमासाठी आपली उपस्थिती व सदस्य संख्या कळवावी, ही नम्र विनंती.",
    eventLabels: {
      birthday: "🎂 वाढदिवस",
      naming_ceremony: "👶 नामकरण सोहळा",
    },
    eventTitlesFallback: {
      birthday: "आर्याचा पाचवा वाढदिवस",
      naming_ceremony: "धाकट्या लेकीचा नामकरण सोहळा",
    },
    mapsLabel: "Google Maps दिशा पहा ↗",
    dressLabel: "पेहराव",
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
    selectStatusErr: "कृपया किमान एका कार्यक्रमासाठी तुमचा प्रतिसाद निवडा.",
    successTitle: "मनःपूर्वक धन्यवाद! 🌸",
    successDesc: "तुमचा RSVP प्रतिसाद यशस्वीरीत्या जतन झाला आहे. तुमची उपस्थिती आमच्यासाठी खूप आनंदाची असेल!",
    editAgain: "माहिती बदला",
  },
  en: {
    kicker: "Warm Invitation",
    title: "Raut Family · RSVP",
    loading: "Loading your invitation…",
    errorTitle: "Invitation Link Not Found",
    errorDesc: "This RSVP link looks invalid. You can look up your invitation using your registered mobile number.",
    goLookup: "Find by Mobile Number",
    lookupHeading: "Confirm Your RSVP",
    lookupDesc: "Enter your registered WhatsApp / mobile number to open your personal invitation.",
    lookupPlaceholder: "e.g. 98765 43210",
    lookupBtn: "Find Invitation",
    lookupOpen: "Open →",
    lookupNotFound: "No invitation was found for this mobile number. Please check the number or reach out to us.",
    lookupInvalid: "Please enter a valid mobile number.",
    greeting: (name) => `Hello ${name} 🙏`,
    inviteIntro: "Kindly confirm your attendance and guest count below. We can't wait to celebrate with you!",
    eventLabels: {
      birthday: "🎂 Birthday",
      naming_ceremony: "👶 Naming Ceremony",
    },
    eventTitlesFallback: {
      birthday: "Aarya's 5th Birthday",
      naming_ceremony: "Younger Daughter's Naming Ceremony",
    },
    mapsLabel: "Open in Google Maps ↗",
    dressLabel: "Dress Code",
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
    selectStatusErr: "Please choose your response for at least one event.",
    successTitle: "Thank You So Much! 🌸",
    successDesc: "Your RSVP has been saved. We look forward to celebrating together!",
    editAgain: "Update Response",
  },
};

const params = new URLSearchParams(window.location.search);
let currentLang = params.get("lang") === "en" ? "en" : "mr";
const pathParts = window.location.pathname.split("/").filter(Boolean);
const token = pathParts.length >= 2 && pathParts[0] === "rsvp" ? decodeURIComponent(pathParts[1]) : "";

let inviteData = null;
const eventState = {};
let selectedDietary = "Unknown";

const $ = (id) => document.getElementById(id);

function showOnly(viewId) {
  ["view-loading", "view-error", "view-lookup", "view-form", "view-success"].forEach((id) => {
    $(id).hidden = id !== viewId;
  });
}

function escapeHtml(s) {
  return String(s || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatDate(iso, lang) {
  if (!iso) return "";
  const dt = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(dt.getTime())) return iso;
  try {
    return new Intl.DateTimeFormat(lang === "mr" ? "mr-IN" : "en-IN", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    }).format(dt);
  } catch {
    return iso;
  }
}

function formatTime(t, lang) {
  if (!t) return "";
  const [hStr, mStr] = t.split(":");
  const h = Number(hStr);
  const m = Number(mStr || 0);
  if (Number.isNaN(h)) return t;
  const suffix = h >= 12 ? (lang === "mr" ? "सायं./रात्री" : "PM") : (lang === "mr" ? "सकाळी" : "AM");
  const h12 = h % 12 || 12;
  const mm = String(m).padStart(2, "0");
  return lang === "mr" ? `${suffix} ${h12}:${mm} वाजता` : `${h12}:${mm} ${suffix}`;
}

function applyLangChrome() {
  const t = I18N[currentLang];
  document.documentElement.lang = currentLang;
  $("ui-kicker").textContent = t.kicker;
  $("ui-title").textContent = t.title;
  $("ui-loading").textContent = t.loading;
  $("ui-error-title").textContent = t.errorTitle;
  $("ui-error-desc").textContent = t.errorDesc;
  $("btn-go-lookup").textContent = t.goLookup;
  $("ui-lookup-heading").textContent = t.lookupHeading;
  $("ui-lookup-desc").textContent = t.lookupDesc;
  $("lookup-mobile").placeholder = t.lookupPlaceholder;
  $("ui-lookup-btn").textContent = t.lookupBtn;
  $("ui-invite-intro").textContent = t.inviteIntro;
  $("ui-dietary-label").textContent = t.dietaryLabel;
  $("ui-submit-btn").textContent = t.submitBtn;
  $("ui-footnote").textContent = t.footnote;
  $("ui-success-title").textContent = t.successTitle;
  $("ui-success-desc").textContent = t.successDesc;
  $("ui-edit-again").textContent = t.editAgain;

  const sig = (inviteData && inviteData.family_signature) || (currentLang === "mr" ? "राऊत परिवार" : "Raut Family");
  const displaySig = currentLang === "en" && /राऊत/.test(sig) ? "Raut Family" : sig;
  $("ui-footer-sig").textContent = `${displaySig} ❤️`;
  $("ui-success-sig").textContent = `— ${displaySig} ❤️`;

  document.querySelectorAll(".rsvp-lang-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.lang === currentLang);
  });

  if (inviteData) {
    $("ui-greeting").textContent = t.greeting(inviteData.display_name);
    const card = inviteData.cards && inviteData.cards[currentLang];
    if (card && card.exists && card.url) {
      $("guest-card-img").src = card.url;
      $("guest-card-wrap").hidden = false;
    } else {
      $("guest-card-wrap").hidden = true;
    }
    renderEvents();
    renderDietary();
  }

  const nextUrl = new URL(window.location.href);
  nextUrl.searchParams.set("lang", currentLang);
  window.history.replaceState({}, "", nextUrl.toString());
}

function renderEvents() {
  const t = I18N[currentLang];
  const container = $("events-container");
  container.innerHTML = "";

  for (const ev of inviteData.events || []) {
    const st = eventState[ev.slug];
    const card = document.createElement("section");
    card.className = "rsvp-card";

    const titleText = currentLang === "en" && /[\u0900-\u097F]/.test(ev.title)
      ? t.eventTitlesFallback[ev.slug] || ev.title
      : ev.title;
    const dateStr = formatDate(ev.event_date, currentLang);
    const timeStr = formatTime(ev.start_time, currentLang);
    const venueParts = [ev.venue_name, ev.venue_address].filter(Boolean).join(", ");

    card.innerHTML = `
      <div class="event-card-head">
        <div>
          <span class="event-badge ${escapeHtml(ev.slug)}">${escapeHtml(t.eventLabels[ev.slug] || ev.slug)}</span>
          <h3 class="event-title">${escapeHtml(titleText)}</h3>
        </div>
      </div>
      <div class="event-meta">
        ${dateStr ? `<div>📅 ${escapeHtml(dateStr)}</div>` : ""}
        ${timeStr ? `<div>🕔 ${escapeHtml(timeStr)}</div>` : ""}
        ${venueParts ? `<div>📍 ${escapeHtml(venueParts)}</div>` : ""}
        ${ev.dress_code ? `<div>👗 ${escapeHtml(t.dressLabel)}: ${escapeHtml(ev.dress_code)}</div>` : ""}
        ${ev.maps_url ? `<div><a href="${escapeHtml(ev.maps_url)}" target="_blank" rel="noopener">${escapeHtml(t.mapsLabel)}</a></div>` : ""}
      </div>
      <div class="rsvp-status-grid" role="group">
        ${["Confirmed", "Maybe", "Declined"]
          .map(
            (status) => `
          <button type="button" class="rsvp-choice${st.rsvp_status === status ? " selected" : ""}" data-slug="${escapeHtml(ev.slug)}" data-status="${status}">
            ${escapeHtml(t.choices[status])}
          </button>`
          )
          .join("")}
      </div>
      <div class="rsvp-counts" ${st.rsvp_status === "Declined" ? "hidden" : ""}>
        <div class="stepper-box">
          <span class="stepper-label">${escapeHtml(t.adultsLabel)}</span>
          <div class="stepper">
            <button type="button" data-step="-1" data-field="confirmed_adults" data-slug="${escapeHtml(ev.slug)}">−</button>
            <span class="stepper-val">${st.confirmed_adults}</span>
            <button type="button" data-step="1" data-field="confirmed_adults" data-slug="${escapeHtml(ev.slug)}">+</button>
          </div>
        </div>
        <div class="stepper-box">
          <span class="stepper-label">${escapeHtml(t.kidsLabel)}</span>
          <div class="stepper">
            <button type="button" data-step="-1" data-field="confirmed_kids" data-slug="${escapeHtml(ev.slug)}">−</button>
            <span class="stepper-val">${st.confirmed_kids}</span>
            <button type="button" data-step="1" data-field="confirmed_kids" data-slug="${escapeHtml(ev.slug)}">+</button>
          </div>
        </div>
      </div>
      <div class="note-wrap">
        <label for="note-${escapeHtml(ev.slug)}">${escapeHtml(t.noteLabel)}</label>
        <textarea id="note-${escapeHtml(ev.slug)}" rows="2" maxlength="500" data-note-slug="${escapeHtml(ev.slug)}" placeholder="${escapeHtml(t.notePlaceholder)}">${escapeHtml(st.blessing_or_gift_note)}</textarea>
      </div>
    `;
    container.appendChild(card);
  }

  container.querySelectorAll(".rsvp-choice").forEach((btn) => {
    btn.addEventListener("click", () => {
      eventState[btn.dataset.slug].rsvp_status = btn.dataset.status;
      renderEvents();
    });
  });

  container.querySelectorAll(".stepper button").forEach((btn) => {
    btn.addEventListener("click", () => {
      const slug = btn.dataset.slug;
      const field = btn.dataset.field;
      const delta = Number(btn.dataset.step);
      eventState[slug][field] = Math.max(0, Math.min(50, (eventState[slug][field] || 0) + delta));
      renderEvents();
    });
  });

  container.querySelectorAll("textarea[data-note-slug]").forEach((ta) => {
    ta.addEventListener("input", () => {
      eventState[ta.dataset.noteSlug].blessing_or_gift_note = ta.value;
    });
  });
}

function renderDietary() {
  const t = I18N[currentLang];
  const wrap = $("dietary-options");
  wrap.innerHTML = "";
  const options =
    Array.isArray(inviteData?.dietary_options) && inviteData.dietary_options.length
      ? inviteData.dietary_options
      : ["Veg"];
  if (!options.includes(selectedDietary)) {
    selectedDietary = inviteData?.default_dietary_pref || options[0];
  }
  for (const opt of options) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `diet-pill${selectedDietary === opt ? " selected" : ""}`;
    btn.textContent = t.dietary[opt] || opt;
    btn.addEventListener("click", () => {
      selectedDietary = opt;
      renderDietary();
    });
    wrap.appendChild(btn);
  }
}

async function loadLookupCard() {
  try {
    const res = await fetch("/api/card-image/info");
    if (!res.ok) return;
    const info = await res.json();
    const card = info[currentLang] || info;
    if (card && card.exists && card.url) {
      $("lookup-card-img").src = card.url;
      $("lookup-card-wrap").hidden = false;
    } else {
      $("lookup-card-wrap").hidden = true;
    }
  } catch {
    // Non-critical preview
  }
}

async function init() {
  applyLangChrome();

  document.querySelectorAll(".rsvp-lang-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentLang = btn.dataset.lang;
      applyLangChrome();
      if (!token) loadLookupCard();
    });
  });

  $("btn-go-lookup").addEventListener("click", () => {
    window.location.href = `/rsvp?lang=${currentLang}`;
  });

  $("ui-edit-again").addEventListener("click", () => {
    showOnly("view-form");
  });

  $("lookup-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const t = I18N[currentLang];
    const errEl = $("lookup-error");
    const matchesEl = $("lookup-matches");
    errEl.hidden = true;
    matchesEl.hidden = true;
    matchesEl.innerHTML = "";

    try {
      const res = await fetch("/api/rsvp/lookup", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mobile: $("lookup-mobile").value.trim() }),
      });
      if (res.status === 400) {
        errEl.textContent = t.lookupInvalid;
        errEl.hidden = false;
        return;
      }
      if (!res.ok) {
        errEl.textContent = t.lookupNotFound;
        errEl.hidden = false;
        return;
      }
      const data = await res.json();
      const matches = data.matches || [];
      if (matches.length === 1) {
        const target = currentLang === "en" ? matches[0].rsvp_url_en : matches[0].rsvp_url_mr;
        window.location.href = target;
        return;
      }
      for (const m of matches) {
        const a = document.createElement("a");
        a.className = "match-link";
        a.href = currentLang === "en" ? m.rsvp_url_en : m.rsvp_url_mr;
        a.innerHTML = `<span>${escapeHtml(m.display_name)}</span><span>${escapeHtml(t.lookupOpen)}</span>`;
        matchesEl.appendChild(a);
      }
      matchesEl.hidden = false;
    } catch {
      errEl.textContent = t.lookupNotFound;
      errEl.hidden = false;
    }
  });

  $("rsvp-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const t = I18N[currentLang];
    const errEl = $("submit-error");
    errEl.hidden = true;

    const responses = (inviteData.events || [])
      .map((ev) => ({ slug: ev.slug, ...eventState[ev.slug] }))
      .filter((r) => ["Confirmed", "Maybe", "Declined"].includes(r.rsvp_status))
      .map((r) => ({
        event_slug: r.slug,
        rsvp_status: r.rsvp_status,
        confirmed_adults: r.rsvp_status === "Declined" ? 0 : r.confirmed_adults,
        confirmed_kids: r.rsvp_status === "Declined" ? 0 : r.confirmed_kids,
        blessing_or_gift_note: r.blessing_or_gift_note,
      }));

    if (!responses.length) {
      errEl.textContent = t.selectStatusErr;
      errEl.hidden = false;
      return;
    }

    const submitBtn = $("ui-submit-btn");
    submitBtn.disabled = true;
    submitBtn.textContent = t.savingBtn;

    try {
      const res = await fetch(`/api/rsvp/${encodeURIComponent(token)}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dietary_pref: selectedDietary,
          responses,
        }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        errEl.textContent = body.detail || "Could not save RSVP. Please try again.";
        errEl.hidden = false;
        return;
      }
      showOnly("view-success");
    } catch {
      errEl.textContent = "Network error. Please try again.";
      errEl.hidden = false;
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = t.submitBtn;
    }
  });

  if (!token) {
    showOnly("view-lookup");
    loadLookupCard();
    return;
  }

  try {
    const res = await fetch(`/api/rsvp/${encodeURIComponent(token)}?lang=${currentLang}`);
    if (!res.ok) {
      showOnly("view-error");
      return;
    }
    inviteData = await res.json();
    selectedDietary = inviteData.dietary_pref || inviteData.default_dietary_pref || "Veg";
    for (const ev of inviteData.events || []) {
      eventState[ev.slug] = {
        rsvp_status: ev.rsvp_status || "Pending",
        confirmed_adults: ev.confirmed_adults ?? inviteData.default_adults ?? 2,
        confirmed_kids: ev.confirmed_kids ?? inviteData.default_kids ?? 0,
        blessing_or_gift_note: ev.blessing_or_gift_note || "",
      };
    }
    applyLangChrome();
    showOnly("view-form");
  } catch {
    showOnly("view-error");
  }
}

init();
