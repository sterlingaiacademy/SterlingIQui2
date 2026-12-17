"""Phone numbers: country codes offered, validation, and E.164 formatting (+919876543210)."""

from __future__ import annotations

import os
import re

# Country code -> (name, flag, national-number regex)
COUNTRIES: dict[str, tuple[str, str, str]] = {
    "91": ("India", "🇮🇳", r"[6-9]\d{9}"),
    "971": ("UAE", "🇦🇪", r"5\d{8}"),
    "966": ("Saudi Arabia", "🇸🇦", r"5\d{8}"),
    "974": ("Qatar", "🇶🇦", r"[3-7]\d{7}"),
    "968": ("Oman", "🇴🇲", r"[79]\d{7}"),
    "965": ("Kuwait", "🇰🇼", r"[569]\d{7}"),
    "973": ("Bahrain", "🇧🇭", r"3\d{7}"),
    "977": ("Nepal", "🇳🇵", r"9[78]\d{8}"),
    "880": ("Bangladesh", "🇧🇩", r"1[3-9]\d{8}"),
    "94": ("Sri Lanka", "🇱🇰", r"7\d{8}"),
    "65": ("Singapore", "🇸🇬", r"[89]\d{7}"),
    "60": ("Malaysia", "🇲🇾", r"1\d{8,9}"),
    "44": ("United Kingdom", "🇬🇧", r"7\d{9}"),
    "1": ("USA / Canada", "🇺🇸", r"[2-9]\d{9}"),
    "61": ("Australia", "🇦🇺", r"4\d{8}"),
}


def allowed_codes() -> list[str]:
    """Countries SMS codes may be sent to (limits SMS-fraud cost). Env: SMS_ALLOWED_COUNTRY_CODES=91,971"""
    raw = os.getenv("SMS_ALLOWED_COUNTRY_CODES", "91")
    codes = [c.strip().lstrip("+") for c in raw.split(",") if c.strip().lstrip("+") in COUNTRIES]
    return codes or ["91"]


def country_options() -> list[dict]:
    return [{"code": c, "name": COUNTRIES[c][0], "flag": COUNTRIES[c][1]} for c in allowed_codes()]


def normalise(country_code: str, number: str) -> tuple[str | None, str | None]:
    """Return (e164, None) or (None, plain-language problem)."""
    cc = (country_code or "").strip().lstrip("+")
    if cc not in allowed_codes():
        return None, "Please choose your country from the list."
    digits = re.sub(r"\D", "", number or "")
    # People often type the country code or a leading 0 as well.
    if digits.startswith(cc) and len(digits) > len(cc) + 6 and not re.fullmatch(COUNTRIES[cc][2], digits):
        digits = digits[len(cc):]
    digits = digits.lstrip("0")
    if not digits:
        return None, "Please enter your mobile number."
    if not re.fullmatch(COUNTRIES[cc][2], digits):
        example = "98765 43210" if cc == "91" else "your mobile number without the country code"
        return None, f"That doesn't look like a {COUNTRIES[cc][0]} mobile number. Enter it like {example}."
    return f"+{cc}{digits}", None


def split(e164: str) -> tuple[str, str]:
    for cc in sorted(COUNTRIES, key=len, reverse=True):
        if (e164 or "").startswith("+" + cc):
            return cc, e164[len(cc) + 1:]
    return "", (e164 or "").lstrip("+")


def pretty(e164: str) -> str:
    cc, rest = split(e164)
    if cc == "91" and len(rest) == 10:
        rest = f"{rest[:5]} {rest[5:]}"
    return f"+{cc} {rest}" if cc else e164


def masked(e164: str) -> str:
    cc, rest = split(e164)
    return f"+{cc} {'•' * max(len(rest) - 4, 0)}{rest[-4:]}"
