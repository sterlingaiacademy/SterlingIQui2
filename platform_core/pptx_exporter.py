"""
Generate a clean, classroom-ready PowerPoint (.pptx) presentation
from any Faculty Platform output.
"""

import io
import re
from typing import Any, Dict, List, Optional, Tuple
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt


NAVY = RGBColor(30, 58, 95)
GOLD = RGBColor(184, 137, 51)
INK = RGBColor(24, 24, 27)
MUTED = RGBColor(100, 100, 110)
CREAM = RGBColor(250, 249, 246)
WHITE = RGBColor(255, 255, 255)


# ---------------------------------------------------------------- export style (theme, logo, footer)
# `style` = {"theme": key, "logo_png": bytes|None, "footer_text": str, "college": str, "color": "#hex"}
# from app._pptx_style(). Shared with ppt_builder_service.

def _mix(c: RGBColor, other: RGBColor, t: float) -> RGBColor:
    """Blend c towards other by t (0..1)."""
    return RGBColor(*(int(round(a + (b - a) * t)) for a, b in zip(c, other)))


def style_palette(style: Optional[Dict[str, Any]]) -> Optional[Dict[str, RGBColor]]:
    """Slide colours for a theme (saas.branding.slide_theme), or None to keep the built-in look."""
    if not style:
        return None
    from saas.branding import slide_theme

    t = slide_theme(style.get("theme"), style.get("color") or "#1F4E9A")
    title_bg = RGBColor.from_string(t["title_bg"].upper())
    accent = RGBColor.from_string(t["accent"].upper())
    white = RGBColor(255, 255, 255)
    black = RGBColor(0, 0, 0)
    return {
        "title_bg": title_bg,
        "title_bg_dark": _mix(title_bg, black, 0.28),
        "title_bg_light": _mix(title_bg, white, 0.9),
        "accent": accent,
        "accent_on_dark": _mix(accent, white, 0.45),
        "accent_dark": _mix(accent, black, 0.3),
        "accent_light": _mix(accent, white, 0.92),
        "bg": _mix(title_bg, white, 0.965),
        "border": _mix(title_bg, white, 0.8),
        "ink": RGBColor.from_string(t["ink"].upper()),
        "muted": RGBColor.from_string(t["muted"].upper()),
    }


def _logo_size(png: bytes, max_w: float, max_h: float) -> Optional[Tuple[float, float]]:
    try:
        from PIL import Image
        with Image.open(io.BytesIO(png)) as img:
            w, h = img.size
    except Exception:
        return None
    if not w or not h:
        return None
    scale = min(max_w / w, max_h / h)
    return w * scale, h * scale


def add_logo(slide, png: Optional[bytes], left: float, top: float, max_w: float, max_h: float,
             align: str = "left", plate: bool = False) -> float:
    """Place the logo (inches), fitted inside max_w x max_h. With plate=True it sits on a white
    rounded card so any logo reads on a dark background. Returns the left edge used (or `left`)."""
    size = _logo_size(png, max_w, max_h) if png else None
    if not size:
        return left
    w, h = size
    x = left + (max_w - w) if align == "right" else left
    if plate:
        pad = 0.14
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x - pad), Inches(top - pad),
                                      Inches(w + 2 * pad), Inches(h + 2 * pad))
        card.adjustments[0] = 0.12
        card.fill.solid()
        card.fill.fore_color.rgb = RGBColor(255, 255, 255)
        card.line.fill.background()
        card.shadow.inherit = False
    slide.shapes.add_picture(io.BytesIO(png), Inches(x), Inches(top), Inches(w), Inches(h))
    return x


def footer_label(style: Optional[Dict[str, Any]], default: str) -> str:
    if not style:
        return default
    return (style.get("footer_text") or "").strip() or (style.get("college") or "").strip() or default


def _strip_md(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"\1", text).replace("`", "").strip()


def _split_into_sections(content: str) -> List[Tuple[str, List[str]]]:
    """Split Markdown output into (slide_title, bullet_lines) sections."""
    sections: List[Tuple[str, List[str]]] = []
    cur_title = "Overview"
    cur_lines: List[str] = []

    heading_re = re.compile(r"^(?:#{1,3}\s+(.+)|(?:\d+\.\s+)?\*\*([^*]+)\*\*:?\s*(.*))$")

    for raw in content.splitlines():
        line = raw.strip()
        if not line:
            continue
        if re.match(r"^\|[\s:\-\|]+\|$", line):
            continue

        m = heading_re.match(line)
        if m and (line.startswith("#") or len(line) < 95):
            if cur_lines:
                sections.append((cur_title, cur_lines))
                cur_lines = []
            cur_title = _strip_md(m.group(1) or m.group(2) or "Section")
            trailing = _strip_md(m.group(3) or "")
            if trailing:
                cur_lines.append(trailing)
            continue

        if line.startswith("|") and line.endswith("|"):
            cells = [_strip_md(c) for c in line[1:-1].split("|")]
            cur_lines.append(" | ".join(c for c in cells if c))
        else:
            clean = _strip_md(re.sub(r"^[-*•]\s+", "", line))
            if clean:
                cur_lines.append(clean)

    if cur_lines:
        sections.append((cur_title, cur_lines))

    return sections or [("Class Presentation", [_strip_md(content)])]


def _set_slide_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def build_pptx_bytes(
    content: str,
    title: str = "Faculty Teaching Deck",
    subtitle: str = "STERLING IQ",
    style: Optional[Dict[str, Any]] = None,
) -> bytes:
    """Create a 16:9 .pptx byte stream ready for classroom projection.
    `style` (see style_palette) sets the theme colours, logo and footer; None keeps the classic look."""
    pal = style_palette(style)
    title_bg = pal["title_bg"] if pal else NAVY
    accent_on_dark = pal["accent_on_dark"] if pal else GOLD
    page_bg = pal["bg"] if pal else CREAM
    ink = pal["ink"] if pal else INK
    muted = pal["muted"] if pal else MUTED
    logo = (style or {}).get("logo_png")
    footer = footer_label(style, "STERLING IQ · Faculty Teaching Platform")

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    # 1. Title Slide
    title_slide = prs.slides.add_slide(blank_layout)
    _set_slide_bg(title_slide, title_bg)
    add_logo(title_slide, logo, 0.9, 0.7, 2.6, 0.85, plate=True)

    accent_bar = title_slide.shapes.add_shape(1, Inches(0.9), Inches(2.1), Inches(1.4), Inches(0.08))
    accent_bar.fill.solid()
    accent_bar.fill.fore_color.rgb = accent_on_dark
    accent_bar.line.fill.background()

    tb = title_slide.shapes.add_textbox(Inches(0.9), Inches(2.35), Inches(11.5), Inches(2.2))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(38)
    p.font.bold = True
    p.font.color.rgb = WHITE

    sub_box = title_slide.shapes.add_textbox(Inches(0.9), Inches(4.5), Inches(11.5), Inches(1.0))
    stf = sub_box.text_frame
    stf.word_wrap = True
    sp = stf.paragraphs[0]
    sp.text = subtitle
    sp.font.size = Pt(18)
    sp.font.color.rgb = RGBColor(225, 220, 210)

    college = (style or {}).get("college") or ""
    if style and college:
        cb = title_slide.shapes.add_textbox(Inches(0.9), Inches(6.5), Inches(11.5), Inches(0.5))
        cp = cb.text_frame.paragraphs[0]
        cp.text = college
        cp.font.size = Pt(14)
        cp.font.color.rgb = RGBColor(225, 220, 210)

    # 2. Content Slides (max ~7 bullets per slide for clean projection)
    sections = _split_into_sections(content)
    max_bullets = 7

    for sec_title, bullets in sections:
        chunks = [bullets[i:i + max_bullets] for i in range(0, len(bullets), max_bullets)]
        for c_idx, chunk in enumerate(chunks):
            slide = prs.slides.add_slide(blank_layout)
            _set_slide_bg(slide, page_bg)

            # Top header bar
            header = slide.shapes.add_shape(1, Inches(0), Inches(0), Inches(13.333), Inches(1.05))
            header.fill.solid()
            header.fill.fore_color.rgb = title_bg
            header.line.fill.background()
            if pal:
                rule = slide.shapes.add_shape(1, Inches(0), Inches(1.05), Inches(13.333), Inches(0.05))
                rule.fill.solid()
                rule.fill.fore_color.rgb = pal["accent"]
                rule.line.fill.background()

            htb = slide.shapes.add_textbox(Inches(0.7), Inches(0.22), Inches(11.8), Inches(0.7))
            htf = htb.text_frame
            htf.word_wrap = True
            hp = htf.paragraphs[0]
            hp.text = f"{sec_title} (cont.)" if c_idx > 0 else sec_title
            hp.font.size = Pt(24)
            hp.font.bold = True
            hp.font.color.rgb = WHITE

            # Body bullets
            btb = slide.shapes.add_textbox(Inches(0.8), Inches(1.35), Inches(11.7), Inches(5.6))
            btf = btb.text_frame
            btf.word_wrap = True
            for b_idx, line in enumerate(chunk):
                bp = btf.paragraphs[0] if b_idx == 0 else btf.add_paragraph()
                bp.text = f"•  {line}"
                bp.font.size = Pt(16.5)
                bp.font.color.rgb = ink
                bp.space_after = Pt(10)

            # Footer (logo small in the bottom-right corner)
            footer_w = 11.7
            if logo:
                footer_w = max(4.0, add_logo(slide, logo, 10.9, 7.0, 1.6, 0.34, align="right") - 1.0)
            ftb = slide.shapes.add_textbox(Inches(0.8), Inches(7.05), Inches(footer_w), Inches(0.3))
            fp = ftb.text_frame.paragraphs[0]
            fp.text = footer
            fp.font.size = Pt(10.5)
            fp.font.color.rgb = muted

    buf = io.BytesIO()
    prs.save(buf)
    buf.seek(0)
    return buf.getvalue()
