"""College letterhead (logo, name line, brand colour) and each teacher's export preferences.

One contract for every exporter (PDF in the browser, Word and PowerPoint on the server):

    from saas.branding import export_branding
    b = export_branding()          # for the logged-in user
    b["college"], b["letterhead_line"], b["color"]      # strings; color is "#RRGGBB"
    b["logo_png"]                  # bytes or None (only when the teacher keeps "use logo" on)
    b["page_size"]                 # "A4" | "Letter"
    b["slide_theme"]               # key of SLIDE_THEMES
    b["footer_text"], b["watermark"]   # strings, may be ""
    b["show_page_numbers"]         # bool

Storage (no extra tables):
    Institution.settings["branding"] = {"letterhead_line", "color", "logo_b64", "logo_v"}
    User.preferences["export"]       = {"page_size", "slide_theme", "footer_text", "watermark",
                                        "use_logo", "show_page_numbers"}
"""

from __future__ import annotations

import base64
import io
import re
from typing import Any

from flask import Blueprint, Response, abort
from flask_login import current_user, login_required

PAGE_SIZES = ("A4", "Letter")
WATERMARKS = ("", "DRAFT", "CONFIDENTIAL", "SAMPLE", "FOR INTERNAL USE")

# Slide themes for PowerPoint exports. "college" uses the college brand colour as the accent.
SLIDE_THEMES: dict[str, dict[str, str]] = {
    "classic": {"label": "Classic navy", "bg": "FFFFFF", "title_bg": "1F3A68", "accent": "3056D3", "ink": "111827", "muted": "5B6474"},
    "emerald": {"label": "Emerald", "bg": "FFFFFF", "title_bg": "0B4F3F", "accent": "0E8A73", "ink": "111827", "muted": "5B6474"},
    "maroon": {"label": "Maroon", "bg": "FFFFFF", "title_bg": "5B1A2A", "accent": "A3324B", "ink": "111827", "muted": "5B6474"},
    "charcoal": {"label": "Charcoal", "bg": "FFFFFF", "title_bg": "1F2328", "accent": "4B5563", "ink": "111827", "muted": "5B6474"},
    "violet": {"label": "Violet", "bg": "FFFFFF", "title_bg": "33236B", "accent": "6B4FD8", "ink": "111827", "muted": "5B6474"},
    "college": {"label": "College colour", "bg": "FFFFFF", "title_bg": "", "accent": "", "ink": "111827", "muted": "5B6474"},
}

DEFAULT_COLOR = "#1F4E9A"
LOGO_MAX_PX = 600
LOGO_MAX_UPLOAD = 2 * 1024 * 1024
HEX_RE = re.compile(r"^#?[0-9a-fA-F]{6}$")

bp = Blueprint("branding", __name__)


def clean_color(value: str | None, default: str = DEFAULT_COLOR) -> str:
    value = (value or "").strip()
    if not HEX_RE.match(value):
        return default
    return "#" + value.lstrip("#").upper()


def _darken(hex_color: str, factor: float = 0.55) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "{:02X}{:02X}{:02X}".format(int(r * factor), int(g * factor), int(b * factor))


def slide_theme(key: str | None, college_color: str = DEFAULT_COLOR) -> dict[str, str]:
    """Colours (hex without '#') for a slide theme; "college" is built from the brand colour."""
    theme = dict(SLIDE_THEMES.get(key or "", SLIDE_THEMES["classic"]))
    if key == "college":
        c = clean_color(college_color).lstrip("#")
        theme["accent"] = c
        theme["title_bg"] = _darken("#" + c)
    return theme


# ---------------------------------------------------------------- college letterhead

def college_branding(inst) -> dict[str, Any]:
    settings = (getattr(inst, "settings", None) or {}) if inst else {}
    b = settings.get("branding") or {}
    return {
        "college": inst.name if inst else "STERLING IQ",
        "letterhead_line": str(b.get("letterhead_line") or "")[:200],
        "color": clean_color(b.get("color")),
        "has_logo": bool(b.get("logo_b64")),
        "logo_v": int(b.get("logo_v") or 0),
    }


def logo_png_bytes(inst) -> bytes | None:
    settings = (getattr(inst, "settings", None) or {}) if inst else {}
    raw = (settings.get("branding") or {}).get("logo_b64")
    if not raw:
        return None
    try:
        return base64.b64decode(raw)
    except (ValueError, TypeError):
        return None


def normalise_logo(file_bytes: bytes) -> bytes:
    """Validate an uploaded image and return a PNG at most LOGO_MAX_PX on its longest side.
    Raises ValueError with a teacher-friendly message."""
    if not file_bytes:
        raise ValueError("Please choose an image file.")
    if len(file_bytes) > LOGO_MAX_UPLOAD:
        raise ValueError("That image is larger than 2 MB. Please use a smaller logo.")
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(file_bytes))
        img.load()
    except Exception:
        raise ValueError("That file isn't an image we can read. Please use PNG or JPG.")
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGBA")
    img.thumbnail((LOGO_MAX_PX, LOGO_MAX_PX))
    out = io.BytesIO()
    img.save(out, format="PNG", optimize=True)
    return out.getvalue()


def set_college_branding(inst, *, letterhead_line: str | None = None, color: str | None = None,
                         logo_png: bytes | None = None, remove_logo: bool = False) -> None:
    """Update the college letterhead in place (caller commits)."""
    settings = dict(inst.settings or {})
    b = dict(settings.get("branding") or {})
    if letterhead_line is not None:
        b["letterhead_line"] = " ".join(letterhead_line.split())[:200]
    if color is not None:
        b["color"] = clean_color(color)
    if remove_logo:
        b.pop("logo_b64", None)
        b["logo_v"] = int(b.get("logo_v") or 0) + 1
    elif logo_png is not None:
        b["logo_b64"] = base64.b64encode(logo_png).decode("ascii")
        b["logo_v"] = int(b.get("logo_v") or 0) + 1
    settings["branding"] = b
    inst.settings = settings


# ---------------------------------------------------------------- teacher export preferences

def export_prefs(user) -> dict[str, Any]:
    p = ((getattr(user, "preferences", None) or {}).get("export") or {}) if user else {}
    page = p.get("page_size") if p.get("page_size") in PAGE_SIZES else "A4"
    theme = p.get("slide_theme") if p.get("slide_theme") in SLIDE_THEMES else "classic"
    wm = str(p.get("watermark") or "")[:40]
    return {
        "page_size": page,
        "slide_theme": theme,
        "footer_text": str(p.get("footer_text") or "")[:120],
        "watermark": wm,
        "use_logo": p.get("use_logo", True) is not False,
        "show_page_numbers": p.get("show_page_numbers", True) is not False,
    }


def set_export_prefs(user, form) -> None:
    """Save export preferences from a submitted form (caller commits)."""
    prefs = dict(user.preferences or {})
    wm = (form.get("watermark") or "").strip()
    if wm == "custom":
        wm = " ".join((form.get("watermark_custom") or "").split()).upper()[:40]
    prefs["export"] = {
        "page_size": form.get("page_size") if form.get("page_size") in PAGE_SIZES else "A4",
        "slide_theme": form.get("slide_theme") if form.get("slide_theme") in SLIDE_THEMES else "classic",
        "footer_text": " ".join((form.get("footer_text") or "").split())[:120],
        "watermark": wm,
        "use_logo": form.get("use_logo") == "on",
        "show_page_numbers": form.get("show_page_numbers") == "on",
    }
    user.preferences = prefs


def export_branding(user=None) -> dict[str, Any]:
    """Everything an exporter needs, for `user` (default: the logged-in user)."""
    if user is None:
        user = current_user if current_user and current_user.is_authenticated else None
    inst = getattr(user, "institution", None) if user else None
    out = college_branding(inst)
    out.update(export_prefs(user))
    out["logo_png"] = logo_png_bytes(inst) if out["use_logo"] else None
    return out


def branding_payload(user) -> dict[str, Any]:
    """The browser's view (no image bytes; the logo is fetched from /branding/logo.png)."""
    inst = getattr(user, "institution", None)
    b = college_branding(inst)
    prefs = export_prefs(user)
    return {
        "college": b["college"],
        "letterheadLine": b["letterhead_line"],
        "color": b["color"],
        "logoUrl": f"/branding/logo.png?v={b['logo_v']}" if b["has_logo"] else "",
        "pageSize": prefs["page_size"],
        "slideTheme": prefs["slide_theme"],
        "footerText": prefs["footer_text"],
        "watermark": prefs["watermark"],
        "useLogo": prefs["use_logo"],
        "showPageNumbers": prefs["show_page_numbers"],
        # Resolved slide-theme colours for the "Design" picker on slide pages.
        "slideThemes": {
            k: {"label": v["label"], "titleBg": "#" + t["title_bg"], "accent": "#" + t["accent"]}
            for k, v in SLIDE_THEMES.items() for t in [slide_theme(k, b["color"])]
        },
    }


@bp.route("/branding/logo.png")
@login_required
def logo():
    png = logo_png_bytes(current_user.institution)
    if not png:
        abort(404)
    resp = Response(png, mimetype="image/png")
    resp.headers["Cache-Control"] = "private, max-age=86400"
    return resp
