"""Message template rendering for single and combined event WhatsApp invites."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Mapping, Optional


# Common English & Marathi title abbreviations that should end with "."
_ENGLISH_TITLE_ABBREVS = {
    "mr", "mrs", "ms", "dr", "prof", "er", "adv", "hon",
    "shri", "smt", "kum", "capt", "col", "brig", "maj", "lt", "gen",
    "rev", "fr", "sr", "jr", "st", "eng",
}
_MARATHI_TITLE_ABBREVS = {"श्री", "सौ", "कु", "डॉ", "प्रा", "चि", "चिं", "स्व", "आ", "मा"}


def format_salutation(raw: Optional[str]) -> str:
    """Ensure abbreviated salutations end with '.' across single and compound titles.

    Examples:
      "Mr" -> "Mr."
      "Mrs." -> "Mrs."
      "Mr & Mrs" -> "Mr. & Mrs."
      "श्री व सौ" -> "श्री. व सौ."
      "Uncle" -> "Uncle"
    """
    text = re.sub(r"\s+", " ", (raw or "").strip())
    if not text:
        return ""

    # Collapse accidental repeated periods like "Mr.."
    text = re.sub(r"\.{2,}", ".", text)

    def _fix_token(match: re.Match[str]) -> str:
        tok = match.group(0)
        if tok.endswith("."):
            return tok
        lower = tok.lower()
        if lower in _ENGLISH_TITLE_ABBREVS or tok in _MARATHI_TITLE_ABBREVS:
            return f"{tok}."
        return tok

    # Match word tokens (English letters or Devanagari) optionally followed by '.'
    return re.sub(r"[\w\u0900-\u097F]+\.?", _fix_token, text)


def format_display_date(iso_date: str) -> str:
    raw = (iso_date or "").strip()
    if not raw:
        return "Date to be announced"
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            dt = datetime.strptime(raw, fmt)
            return dt.strftime("%a, %d %b %Y")
        except ValueError:
            continue
    return raw


def _format_single_time(t: str) -> str:
    raw = (t or "").strip()
    if not raw:
        return ""
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            dt = datetime.strptime(raw, fmt)
            return dt.strftime("%I:%M %p").lstrip("0")
        except ValueError:
            continue
    return raw


def format_time_range(start_time: str, end_time: str) -> str:
    s = _format_single_time(start_time)
    e = _format_single_time(end_time)
    if s and e:
        return f"{s} – {e}"
    return s or e or "Time to be announced"


def _event_block(event: Mapping[str, Any], emoji: str = "✨") -> str:
    lines = [
        f"{emoji} *{event.get('title', 'Celebration')}*",
        f"📅 {format_display_date(event.get('event_date', ''))}",
        f"⏰ {format_time_range(event.get('start_time', ''), event.get('end_time', ''))}",
    ]
    venue = (event.get("venue_name") or "").strip()
    address = (event.get("venue_address") or "").strip()
    if venue:
        lines.append(f"📍 {venue}" + (f", {address}" if address else ""))
    elif address:
        lines.append(f"📍 {address}")
    else:
        lines.append("📍 Venue to be announced")

    maps_url = (event.get("maps_url") or "").strip()
    if maps_url:
        lines.append(f"🗺️ Map: {maps_url}")

    dress_code = (event.get("dress_code") or "").strip()
    if dress_code:
        lines.append(f"👗 Dress Code: {dress_code}")
    return "\n".join(lines)


def render_message(
    template_body: str,
    guest: Mapping[str, Any],
    events_by_slug: Mapping[str, Mapping[str, Any]],
    scope: str,
    family_signature: str = "Our Family",
    rsvp_url: str = "",
) -> str:
    """Render a WhatsApp invitation message with graceful handling of optional fields."""
    salutation = format_salutation(guest.get("salutation"))
    full_name = (guest.get("full_name") or "Friend").strip()
    greeting = f"{salutation} {full_name}".strip() if salutation else full_name

    birthday = events_by_slug.get("birthday") or {}
    naming = events_by_slug.get("naming_ceremony") or {}

    if scope == "birthday":
        primary = birthday or naming
        events_block = _event_block(primary, "🎂") if primary else ""
    elif scope == "naming_ceremony":
        primary = naming or birthday
        events_block = _event_block(primary, "🌸") if primary else ""
    else:
        blocks = []
        if naming:
            blocks.append(_event_block(naming, "🌸"))
        if birthday:
            blocks.append(_event_block(birthday, "🎂"))
        primary = naming or birthday
        events_block = "\n\n".join(blocks)

    e_invite_urls = []
    if scope in ("both", "reminder", "thank_you"):
        for ev in (naming, birthday):
            u = (ev.get("e_invite_url") or "").strip()
            if u and u not in e_invite_urls:
                e_invite_urls.append(u)
    else:
        u = (primary.get("e_invite_url") or "").strip()
        if u:
            e_invite_urls.append(u)

    is_marathi = bool(re.search(r"[\u0900-\u097F]", template_body or ""))

    def _localize_card_url(url: str) -> str:
        if "lang=" not in url:
            return url
        if is_marathi:
            return re.sub(r"([?&]lang=)(?:en|mr)\b", r"\1mr", url)
        return re.sub(r"([?&]lang=)(?:en|mr)\b", r"\1en", url)

    e_invite_urls = [_localize_card_url(u) for u in e_invite_urls]

    if len(e_invite_urls) == 1:
        label = "निमंत्रण पत्रिका" if is_marathi else "E-Invite Card"
        e_invite_line = f"💌 {label}:\n{e_invite_urls[0]}\n"
    elif len(e_invite_urls) > 1:
        label = "निमंत्रण पत्रिका" if is_marathi else "E-Invite Cards"
        e_invite_line = f"💌 {label}:\n" + "\n".join(e_invite_urls) + "\n"
    else:
        e_invite_line = ""

    raw_rsvp_url = (rsvp_url or "").strip()
    if raw_rsvp_url:
        target_lang = "mr" if is_marathi else "en"
        if "lang=" in raw_rsvp_url:
            localized_rsvp_url = re.sub(r"([?&]lang=)(?:en|mr)\b", rf"\1{target_lang}", raw_rsvp_url)
        else:
            sep = "&" if "?" in raw_rsvp_url else "?"
            localized_rsvp_url = f"{raw_rsvp_url}{sep}lang={target_lang}"
        rsvp_label = "कृपया तुमची उपस्थिती कळवा (RSVP)" if is_marathi else "Kindly confirm your RSVP"
        rsvp_line = f"✅ {rsvp_label}:\n{localized_rsvp_url}\n"
    else:
        localized_rsvp_url = ""
        rsvp_line = ""

    honoree = (
        (primary.get("honoree_name") or "").strip()
        or (birthday.get("honoree_name") or "").strip()
        or (naming.get("honoree_name") or "").strip()
        or "Our Little Princess"
    )
    address = (primary.get("venue_address") or "").strip()
    maps_url = (primary.get("maps_url") or "").strip()
    dress_code = (primary.get("dress_code") or "").strip()
    dress_label = "पेहराव" if is_marathi else "Dress Code"

    replacements = {
        "salutation": salutation,
        "name": full_name,
        "greeting": greeting,
        "honoree_name": honoree,
        "event_title": primary.get("title", "Celebration"),
        "date": format_display_date(primary.get("event_date", "")),
        "time": format_time_range(primary.get("start_time", ""), primary.get("end_time", "")),
        "venue": (primary.get("venue_name") or "").strip() or "Venue to be announced",
        "address": address,
        "address_line": f"   {address}\n" if address else "",
        "maps_url": maps_url,
        "maps_line": f"🗺️ {maps_url}\n" if maps_url else "",
        "dress_code": dress_code,
        "dress_code_line": f"👗 *{dress_label}:* {dress_code}\n" if dress_code else "",
        "e_invite_url": e_invite_urls[0] if e_invite_urls else "",
        "e_invite_line": e_invite_line,
        "rsvp_url": localized_rsvp_url,
        "rsvp_line": rsvp_line,
        "events_block": events_block,
        "family_signature": (family_signature or "Our Family").strip(),
        "birthday_title": birthday.get("title", "Daughter's Birthday"),
        "birthday_date": format_display_date(birthday.get("event_date", "")),
        "birthday_time": format_time_range(birthday.get("start_time", ""), birthday.get("end_time", "")),
        "birthday_venue": (birthday.get("venue_name") or "").strip() or "TBA",
        "birthday_maps_url": (birthday.get("maps_url") or "").strip(),
        "naming_title": naming.get("title", "Naming Ceremony"),
        "naming_date": format_display_date(naming.get("event_date", "")),
        "naming_time": format_time_range(naming.get("start_time", ""), naming.get("end_time", "")),
        "naming_venue": (naming.get("venue_name") or "").strip() or "TBA",
        "naming_maps_url": (naming.get("maps_url") or "").strip(),
    }

    def _sub(match: re.Match[str]) -> str:
        key = match.group(1).strip()
        return str(replacements[key]) if key in replacements else match.group(0)

    rendered = re.sub(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", _sub, template_body)
    if rsvp_line and scope != "thank_you" and localized_rsvp_url and localized_rsvp_url not in rendered:
        rendered = f"{rendered.rstrip()}\n\n{rsvp_line.strip()}"
    # Collapse 3+ consecutive blank lines into max 2
    rendered = re.sub(r"\n{3,}", "\n\n", rendered).strip()
    return rendered


def pick_default_scope_for_guest(invited_birthday: bool, invited_naming: bool, preference: str = "combined") -> str:
    if invited_birthday and invited_naming:
        return "both" if preference == "combined" else "naming_ceremony"
    if invited_birthday:
        return "birthday"
    if invited_naming:
        return "naming_ceremony"
    return "both"
