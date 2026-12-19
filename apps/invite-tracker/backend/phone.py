"""Phone number normalization and validation for WhatsApp invites."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class PhoneResult:
    raw: str
    valid: bool
    e164: Optional[str] = None
    digits: Optional[str] = None
    display: Optional[str] = None
    error: Optional[str] = None


def _format_display(digits: str) -> str:
    if len(digits) == 12 and digits.startswith("91"):
        return f"+91 {digits[2:7]} {digits[7:]}"
    if len(digits) == 11 and digits.startswith("1"):
        return f"+1 ({digits[1:4]}) {digits[4:7]}-{digits[7:]}"
    return f"+{digits}"


def normalize_phone(raw: Optional[str], default_country_code: str = "91") -> PhoneResult:
    """Normalize a mobile number to E.164 format suitable for WhatsApp (wa.me & Cloud API)."""
    raw_str = (raw or "").strip()
    cc = re.sub(r"\D", "", default_country_code or "91") or "91"

    if not raw_str:
        return PhoneResult(raw=raw_str, valid=False, error="Mobile number is empty")

    has_plus = raw_str.startswith("+")
    digits_only = re.sub(r"\D", "", raw_str)

    if not digits_only:
        return PhoneResult(raw=raw_str, valid=False, error="No digits found in mobile number")

    # Convert international 00 prefix to explicit international digits
    if digits_only.startswith("00") and not has_plus:
        digits_only = digits_only[2:]
        has_plus = True

    if has_plus:
        normalized = digits_only
    elif len(digits_only) == 10:
        # Standard local 10-digit mobile number -> prepend default country code
        normalized = f"{cc}{digits_only}"
    elif len(digits_only) == 11 and digits_only.startswith("0"):
        # Local number with trunk prefix 0 (e.g., 09876543210)
        normalized = f"{cc}{digits_only[1:]}"
    elif len(digits_only) == len(cc) + 10 and digits_only.startswith(cc):
        # Already includes default country code without '+'
        normalized = digits_only
    elif 11 <= len(digits_only) <= 15:
        normalized = digits_only
    else:
        return PhoneResult(
            raw=raw_str,
            valid=False,
            error=f"Expected 10 digits or full international number (got {len(digits_only)} digits)",
        )

    if not (8 <= len(normalized) <= 15):
        return PhoneResult(
            raw=raw_str,
            valid=False,
            error=f"International number must be 8–15 digits (got {len(normalized)})",
        )

    # Extra sanity check for Indian mobile numbers (+91)
    if normalized.startswith("91") and len(normalized) == 12 and normalized[2] not in "6789":
        return PhoneResult(
            raw=raw_str,
            valid=False,
            error="Indian mobile numbers normally start with 6, 7, 8, or 9",
        )

    return PhoneResult(
        raw=raw_str,
        valid=True,
        e164=f"+{normalized}",
        digits=normalized,
        display=_format_display(normalized),
    )
