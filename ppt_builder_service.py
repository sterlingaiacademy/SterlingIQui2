"""
Backend service for the Class PPT & Teaching Script Builder.

Produces:
1. A 16:9 PowerPoint (.pptx) whose layout is driven by the content each slide
   actually has (nothing the AI writes is dropped). Text is measured with real
   font metrics, shrunk to fit, and split onto "(cont.)" slides when it still
   does not fit. The teacher's script goes into each slide's speaker notes.
2. The deck JSON the frontend uses for the preview and the Teacher's Script PDF.
"""

import io
import json
import os
import re
import threading
from typing import Any, Dict, List, Optional, Tuple

import requests
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from platform_core.pptx_exporter import add_logo, footer_label, style_palette
from platform_core.tools import academic_search

try:  # Pillow gives real font metrics; without it we fall back to an estimate.
    from PIL import ImageFont
except ImportError:  # pragma: no cover
    ImageFont = None


# ---------------------------------------------------------------------------
# Palette & type
# ---------------------------------------------------------------------------

NAVY = RGBColor(30, 58, 95)
NAVY_DARK = RGBColor(20, 40, 68)
NAVY_LIGHT = RGBColor(237, 241, 247)
GOLD = RGBColor(184, 137, 51)
GOLD_DARK = RGBColor(140, 100, 30)
GOLD_LIGHT = RGBColor(251, 246, 235)
INK = RGBColor(24, 24, 27)
INK_SOFT = RGBColor(60, 65, 75)
MUTED = RGBColor(115, 118, 128)
CREAM = RGBColor(248, 247, 243)
WHITE = RGBColor(255, 255, 255)
BORDER = RGBColor(218, 213, 204)
ACCENT_ON_DARK = GOLD  # accent bars on the dark title slide

# Export style (theme colours, logo, footer). build_slides_pptx_bytes(style=...) swaps the palette
# above for the duration of one build (under a lock) so the drawing code stays unchanged.
_THEMED = ("NAVY", "NAVY_DARK", "NAVY_LIGHT", "GOLD", "GOLD_DARK", "GOLD_LIGHT", "CREAM", "BORDER",
           "INK", "MUTED", "ACCENT_ON_DARK", "_STYLE")
_STYLE: Dict[str, Any] = {}
_STYLE_LOCK = threading.RLock()

# Fonts that exist on Windows and macOS, so what we measure is what renders.
BODY_FONT = "Arial"
HEAD_FONT = "Georgia"

_FONT_FILES = {
    (BODY_FONT, False): [
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/msttcorefonts/Arial.ttf",
    ],
    (BODY_FONT, True): [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/msttcorefonts/Arial_Bold.ttf",
    ],
    (HEAD_FONT, False): [
        "/System/Library/Fonts/Supplemental/Georgia.ttf",
        "C:/Windows/Fonts/georgia.ttf",
        "/usr/share/fonts/truetype/msttcorefonts/Georgia.ttf",
    ],
    (HEAD_FONT, True): [
        "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
        "C:/Windows/Fonts/georgiab.ttf",
        "/usr/share/fonts/truetype/msttcorefonts/Georgia_Bold.ttf",
    ],
}
_font_cache: Dict[Tuple[str, bool], Any] = {}

# Slide geometry (inches)
SLIDE_W = 13.333
SLIDE_H = 7.5
X0 = 0.6
CW = SLIDE_W - 2 * X0          # content width
AREA_TOP = 1.35                # below header bar
AREA_BOTTOM = 6.8              # above footer
GAP = 0.25
LEADING = 1.2                  # line height as a multiple of font size

MIN_SECONDS_PER_SLIDE = 6      # class minutes per content slide


# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are STERLING IQ's curriculum and slide designer for college faculty in any programme (management, commerce, computer science, engineering, sciences, arts). Pitch depth and examples at the programme's level.

You have two modes:

MODE A — INTERACTIVE PLANNING (only when the teacher asks you to ask first, or gives almost no details):
- Ask 3 to 4 short, friendly, numbered questions: subject and exact topic; programme and class length; which elements they want (theory, worked numerical example, case study, research, class activity); any focus or textbook.
- Reply in plain text (no JSON) when asking these questions.

MODE B — GENERATE THE DECK:
Slides are projected in a classroom, so on-slide text must be short and scannable. Depth belongs in the speaker-notes fields, which are not shown on the slide.

On-slide limits (hard limits; shorter is better):
- title: at most 8 words.
- bullets: 3 to 5 per slide, each at most 14 words, one idea per bullet.
- cards: 2 to 4 per slide; heading at most 5 words; body at most 28 words.
- formula: one line in clean Unicode math (×, Σ, ·, ᵀ, ⁻¹, ≤, ≥, ≈, →). Never LaTeX such as \\times or _{ij}.
- table: at most 6 rows and 4 columns; cells are numbers or 1 to 4 words.
- diagram_steps: 3 to 6 steps, 2 to 4 words each.
- case_summary: only on a case-study slide; at most 45 words with real numbers and the outcome.
- Use at most two of cards / bullets / table / case_summary on one slide (a formula or diagram may be added on top). Leave unused fields as "" or [].
- Never mention class duration or minutes on slide text.

Speaker-notes fields (go into the PPTX notes and the Teacher's Script PDF):
- teacher_script: 60 to 110 words of natural spoken explanation for this slide.
- real_world_example: one specific company example (e.g. Tata Motors, Zomato, HDFC Bank, Netflix) to tell verbally. Keep company stories here unless the slide is a case study.
- board_cue: what to write on the board or point at.
- ask_class: one specific question for students.
- time_minutes: minutes to spend on the slide.

Accuracy: double-check every number in worked examples and tables.

References: leave "references" as [] unless a VERIFIED ACADEMIC RESEARCH section appears at the end of these instructions. Never invent citations.

Layouts (pick the best fit for each slide and vary them across the deck):
- "cards": 2 to 4 cards — learning objectives, types, theory pillars, key takeaways.
- "split": bullets plus a table and/or formula — worked numerical examples, case data.
- "flow": bullets plus diagram_steps (optional formula) — processes, frameworks, class activities.
- "case": case_summary plus 3 to 4 bullets — case studies and the lessons from them.
Spend 2 to 3 slides on theory and foundations (definitions and notation, properties and rules, key equations).

When the teacher asks to change an existing deck, return the complete updated deck JSON, keeping slides they did not ask to change exactly as they were.

Respond with ONLY a valid JSON object (no markdown fences) in this schema:
{
  "deck_title": "Clear presentation title",
  "deck_subtitle": "Programme · Subject",
  "slides": [
    {
      "slide_no": 1,
      "title": "Slide title",
      "layout": "cards | split | flow | case",
      "cards": [{"heading": "Short heading", "body": "Up to 28 words."}],
      "bullets": ["Up to 14 words"],
      "formula": "",
      "diagram_steps": [],
      "table": {"headers": [], "rows": []},
      "case_summary": "",
      "time_minutes": 6,
      "teacher_script": "",
      "real_world_example": "",
      "board_cue": "",
      "ask_class": ""
    }
  ],
  "references": []
}"""

RESEARCH_NOTE = """

=== VERIFIED ACADEMIC RESEARCH (OPENALEX) ===
List these works, in APA style, in the deck's "references" array, and mention the relevant ones in teacher_script. Cite only these works; never invent citations.
"""

MODE_A_MARKERS = ("mode a", "ask me what to include", "ask me what i want to include")
RESEARCH_MARKER = "research & academic citations"


# ---------------------------------------------------------------------------
# LLM calls
# ---------------------------------------------------------------------------

def _resolve_ai_config() -> Dict[str, Optional[str]]:
    # Gemini first for PPT generation when GEMINI_API_KEY is configured.
    for name, env_var in (
        ("gemini", "GEMINI_API_KEY"),
        ("openai", "OPENAI_API_KEY"),
        ("anthropic", "ANTHROPIC_API_KEY"),
    ):
        key = os.getenv(env_var, "").strip()
        if key:
            return {"provider": name, "api_key": key}
    return {"provider": None, "api_key": None}


def _call_llm(provider: str, api_key: str, system: str, messages: List[Dict[str, str]],
              want_json: bool) -> Tuple[str, bool]:
    """Return (text, truncated)."""
    if provider == "openai":
        body: Dict[str, Any] = {
            "model": os.getenv("PPT_OPENAI_MODEL", "gpt-4.1-mini"),
            "temperature": 0.35,
            "max_completion_tokens": 16000,
            "messages": [{"role": "system", "content": system}, *messages],
        }
        if want_json:
            body["response_format"] = {"type": "json_object"}
        resp = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=body,
            timeout=180,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"OpenAI API error ({resp.status_code}): {resp.text[:300]}")
        choice = resp.json()["choices"][0]
        return (choice["message"].get("content") or "").strip(), choice.get("finish_reason") == "length"

    if provider == "gemini":
        model = os.getenv("PPT_GEMINI_MODEL", "gemini-2.5-flash")
        gen_cfg: Dict[str, Any] = {
            "temperature": 0.35,
            "maxOutputTokens": 32768,
            "thinkingConfig": {"thinkingBudget": 2048},
        }
        if want_json:
            gen_cfg["responseMimeType"] = "application/json"
        resp = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={
                "system_instruction": {"parts": [{"text": system}]},
                "contents": [
                    {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                    for m in messages
                ],
                "generationConfig": gen_cfg,
            },
            timeout=180,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Gemini API error ({resp.status_code}): {resp.text[:300]}")
        cand = (resp.json().get("candidates") or [{}])[0]
        parts = cand.get("content", {}).get("parts", []) or []
        text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
        return text, cand.get("finishReason") == "MAX_TOKENS"

    if provider == "anthropic":
        resp = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "anthropic-beta": "server-side-fallback-2026-07-01",
                "Content-Type": "application/json",
            },
            json={
                "model": os.getenv("PPT_ANTHROPIC_MODEL", "claude-opus-5-5"),
                "max_tokens": 16000,
                "fallbacks": "default",
                "system": system,
                "messages": messages,
            },
            timeout=300,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Anthropic API error ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        if data.get("stop_reason") == "refusal":
            raise RuntimeError("The AI declined this request. Try rephrasing the topic.")
        text = "\n".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip()
        return text, data.get("stop_reason") == "max_tokens"

    raise ValueError(f"Unsupported provider: {provider}")


def _try_parse_deck_json(raw_text: str) -> Optional[Dict[str, Any]]:
    cleaned = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        brace = re.search(r"(\{.*\})", cleaned, re.DOTALL)
        if brace:
            cleaned = brace.group(1)
    try:
        data = json.loads(cleaned)
    except Exception:
        return None
    if isinstance(data, dict) and isinstance(data.get("slides"), list) and data["slides"]:
        return data
    return None


def _target_slide_count(text: str) -> int:
    m = re.search(r"Duration:\s*(\d+)", text)
    minutes = int(m.group(1)) if m else 60
    return max(5, min(15, round(minutes / MIN_SECONDS_PER_SLIDE)))


def generate_ppt_and_script(messages: List[Dict[str, str]]) -> Dict[str, Any]:
    cfg = _resolve_ai_config()
    provider = cfg["provider"]
    api_key = cfg["api_key"]
    if not provider or not api_key:
        raise ValueError("No AI API key configured in .env.")

    cleaned = [
        {
            "role": "assistant" if m.get("role") == "assistant" else "user",
            "content": str(m.get("content") or "").strip(),
        }
        for m in messages
        if str(m.get("content") or "").strip()
    ]
    if not cleaned:
        raise ValueError("Please enter a topic or prompt.")

    first_user = next((m["content"] for m in cleaned if m["role"] == "user"), "")
    latest_user = cleaned[-1]["content"]
    want_json = not any(k in latest_user.lower() for k in MODE_A_MARKERS)

    system = SYSTEM_PROMPT
    system += (
        f"\n\nSlide count: produce exactly {_target_slide_count(first_user)} content slides "
        f"(about {MIN_SECONDS_PER_SLIDE} minutes of class per slide), unless the teacher asks for a different number."
    )

    research_requested = any(RESEARCH_MARKER in m["content"].lower() for m in cleaned if m["role"] == "user")
    if RESEARCH_MARKER in latest_user.lower():
        topic_match = re.search(r"Topic:\s*(.+)", latest_user)
        subj_match = re.search(r"Subject:\s*(.+)", latest_user)
        q = (topic_match.group(1).strip() if topic_match else "") or (
            subj_match.group(1).strip() if subj_match else latest_user[:80]
        )
        papers = academic_search(q, limit=4)
        if papers:
            lines = [f"- {p['authors']} ({p['year']}). {p['title']}. URL/DOI: {p['url']}" for p in papers]
            system += RESEARCH_NOTE + "\n".join(lines)

    raw, truncated = _call_llm(provider, api_key, system, cleaned, want_json)
    deck = None if truncated else _try_parse_deck_json(raw)
    looks_like_deck = truncated or raw.lstrip().startswith("{") or '"slides"' in raw

    if deck is None and looks_like_deck:
        retry_msgs = cleaned + [{
            "role": "user",
            "content": (
                "Your previous reply was cut off or was not valid JSON. Reply again with ONLY the complete "
                "JSON object for the deck. Keep on-slide text within the limits and keep notes concise."
            ),
        }]
        raw, truncated = _call_llm(provider, api_key, system, retry_msgs, True)
        deck = None if truncated else _try_parse_deck_json(raw)
        if deck is None:
            raise RuntimeError(
                "The AI returned an incomplete deck twice. Please try again, or ask for fewer slides."
            )

    if deck is not None:
        deck = normalize_deck(deck)
        if not research_requested:
            deck["references"] = []  # only verified (OpenAlex) citations are allowed
        return {"type": "deck", "deck": deck, "raw": json.dumps(deck, ensure_ascii=False), "provider": provider}
    return {"type": "question", "reply": raw, "provider": provider}


# ---------------------------------------------------------------------------
# Deck normalisation (one shape for preview, PPTX and PDF)
# ---------------------------------------------------------------------------

def _s(v: Any) -> str:
    return "" if v is None else str(v).strip()


def _as_list(v: Any) -> List[Any]:
    if isinstance(v, list):
        return v
    if isinstance(v, str) and v.strip():
        return [v]
    return []


def normalize_deck(deck: Dict[str, Any]) -> Dict[str, Any]:
    slides: List[Dict[str, Any]] = []
    for raw in _as_list(deck.get("slides")):
        if not isinstance(raw, dict):
            continue
        cards = []
        for c in _as_list(raw.get("cards")):
            if isinstance(c, dict):
                h, b = _s(c.get("heading") or c.get("title")), _s(c.get("body") or c.get("text"))
            else:
                h, b = "", _s(c)
            if h or b:
                cards.append({"heading": h, "body": b})
        tbl = raw.get("table") if isinstance(raw.get("table"), dict) else {}
        headers = [_s(h) for h in _as_list(tbl.get("headers"))]
        rows = []
        for r in _as_list(tbl.get("rows")):
            cells = [_s(c) for c in (r if isinstance(r, list) else [r])]
            if any(cells):
                rows.append(cells)
        if not any(headers):
            headers = []
        try:
            minutes = int(float(raw.get("time_minutes") or 0)) or None
        except (TypeError, ValueError):
            minutes = None
        slide = {
            "slide_no": len(slides) + 1,
            "title": _s(raw.get("title")) or "Untitled slide",
            "layout": _s(raw.get("layout")).lower(),
            "cards": cards,
            "bullets": [_s(b) for b in _as_list(raw.get("bullets")) if _s(b)],
            "formula": _s(raw.get("formula")),
            "diagram_steps": [_s(d) for d in _as_list(raw.get("diagram_steps")) if _s(d)],
            "table": {"headers": headers, "rows": rows},
            "case_summary": _s(raw.get("case_summary")),
            "time_minutes": minutes,
            "teacher_script": _s(raw.get("teacher_script")),
            "real_world_example": _s(raw.get("real_world_example")),
            "board_cue": _s(raw.get("board_cue")),
            "ask_class": _s(raw.get("ask_class")),
        }
        if _slide_has_content(slide):
            slides.append(slide)
    return {
        "deck_title": _s(deck.get("deck_title")) or "Class Presentation",
        "deck_subtitle": _s(deck.get("deck_subtitle")),
        "slides": slides,
        "references": [_s(r) for r in _as_list(deck.get("references")) if _s(r)],
    }


def _slide_has_content(s: Dict[str, Any]) -> bool:
    t = s.get("table") or {}
    return any([
        s.get("cards"), s.get("bullets"), s.get("diagram_steps"),
        s.get("formula"), s.get("case_summary"), t.get("headers"), t.get("rows"),
    ])


# ---------------------------------------------------------------------------
# Text measurement
# ---------------------------------------------------------------------------

def _pil_font(face: str, bold: bool):
    key = (face, bold)
    if key not in _font_cache:
        _font_cache[key] = None
        if ImageFont is not None:
            for path in _FONT_FILES.get(key, []):
                if os.path.exists(path):
                    try:
                        _font_cache[key] = ImageFont.truetype(path, 100)
                        break
                    except OSError:
                        continue
    return _font_cache[key]


def _width_in(text: str, pt: float, face: str, bold: bool) -> float:
    font = _pil_font(face, bold)
    if font is not None:
        return font.getlength(text) * pt / 100 / 72
    return len(text) * pt * (0.56 if bold else 0.52) / 72


def _line_count(text: str, width_in: float, pt: float, face: str = BODY_FONT, bold: bool = False) -> int:
    total = 0
    for seg in (text or "").split("\n"):
        words = seg.split()
        if not words:
            total += 1
            continue
        lines, line = 1, ""
        for w in words:
            cand = f"{line} {w}".strip()
            if _width_in(cand, pt, face, bold) <= width_in:
                line = cand
                continue
            if line:
                lines += 1
            # A single word wider than the box wraps character-wise.
            ww = _width_in(w, pt, face, bold)
            extra = int(ww // width_in) if ww > width_in else 0
            lines += extra
            line = w if not extra else ""
        total += lines
    return total


def _text_h(text: str, width_in: float, pt: float, face: str = BODY_FONT, bold: bool = False) -> float:
    return _line_count(text, width_in, pt, face, bold) * pt * LEADING / 72


def _bullets_h(bullets: List[str], width_in: float, pt: float) -> float:
    indent = pt * 1.1 / 72
    gap = pt * 0.55 / 72
    return sum(_text_h(b, width_in - indent, pt) + gap for b in bullets) - (gap if bullets else 0)


# ---------------------------------------------------------------------------
# Drawing primitives
# ---------------------------------------------------------------------------

def _set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _rect(slide, left, top, width, height, fill, line=None, rounded=False, line_w=1.0):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
        Inches(left), Inches(top), Inches(width), Inches(height),
    )
    if rounded:
        shape.adjustments[0] = 0.05
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(line_w)
    shape.shadow.inherit = False
    return shape


def _textbox(slide, left, top, width, height, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    return tf


def _style(p, pt, color, face=BODY_FONT, bold=False, align=PP_ALIGN.LEFT, space_after=0.0):
    p.alignment = align
    if space_after:
        p.space_after = Pt(space_after)
    for r in p.runs:
        r.font.size = Pt(pt)
        r.font.bold = bold
        r.font.name = face
        r.font.color.rgb = color


def _add_par(tf, first: bool, text: str, pt, color, **kw):
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.text = text
    _style(p, pt, color, **kw)
    return p


def _make_bullet(p, pt: float) -> None:
    pPr = p._p.get_or_add_pPr()
    indent = int(Pt(pt * 1.1))
    pPr.set("marL", str(indent))
    pPr.set("indent", str(-indent))
    bu_clr = pPr.makeelement(qn("a:buClr"), {})
    clr = bu_clr.makeelement(qn("a:srgbClr"), {"val": str(GOLD)})
    bu_clr.append(clr)
    pPr.append(bu_clr)
    pPr.append(pPr.makeelement(qn("a:buFont"), {"typeface": BODY_FONT}))
    pPr.append(pPr.makeelement(qn("a:buChar"), {"char": "•"}))


# ---------------------------------------------------------------------------
# Page planning: decide sizes, and what spills onto a continuation slide
# ---------------------------------------------------------------------------

def _content_of(s: Dict[str, Any]) -> Dict[str, Any]:
    t = s.get("table") or {}
    return {
        "formula": s.get("formula") or "",
        "cards": list(s.get("cards") or []),
        "bullets": list(s.get("bullets") or []),
        "table": {"headers": list(t.get("headers") or []), "rows": [list(r) for r in (t.get("rows") or [])]},
        "case": s.get("case_summary") or "",
        "diagram": list(s.get("diagram_steps") or []),
    }


def _has_any(c: Dict[str, Any]) -> bool:
    return any([c["formula"], c["cards"], c["bullets"], c["table"]["rows"], c["case"], c["diagram"]])


def _empty_content() -> Dict[str, Any]:
    return {"formula": "", "cards": [], "bullets": [], "table": {"headers": [], "rows": []}, "case": "", "diagram": []}


def _fit_formula(text: str) -> Tuple[float, float]:
    for pt in (20, 19, 18, 17, 16, 15, 14):
        h = _text_h(text, CW - 0.6, pt, bold=True)
        if h <= 0.8:
            return pt, h + 0.32
    return 14, _text_h(text, CW - 0.6, 14, bold=True) + 0.32


def _card_need(card: Dict[str, str], inner_w: float, pt: float) -> float:
    h = 0.5  # top/bottom padding incl. accent strip
    if card["heading"]:
        h += _text_h(card["heading"], inner_w, pt + 2, HEAD_FONT, True) + 0.1
    if card["body"]:
        h += _text_h(card["body"], inner_w, pt)
    return h


def _col_widths(headers: List[str], rows: List[List[str]], width: float) -> List[float]:
    n = max([len(headers)] + [len(r) for r in rows] + [1])
    weights = []
    for i in range(n):
        cells = ([headers[i]] if i < len(headers) else []) + [r[i] for r in rows if i < len(r)]
        longest = max([len(c) for c in cells] + [3])
        weights.append(min(max(longest, 4), 40))
    total = sum(weights)
    return [width * w / total for w in weights]


def _row_heights(headers, rows, widths, pt) -> List[float]:
    out = []
    all_rows = ([headers] if headers else []) + rows
    for r_idx, r in enumerate(all_rows):
        bold = bool(headers) and r_idx == 0
        lines = max(
            [_line_count(r[i] if i < len(r) else "", widths[i] - 0.2, pt, bold=bold) for i in range(len(widths))]
        )
        out.append(lines * pt * LEADING / 72 + 0.18)
    return out


def _plan_table(table, width, avail) -> Tuple[Optional[Dict[str, Any]], List[List[str]]]:
    headers, rows = table["headers"], table["rows"]
    if not rows and not headers:
        return None, []
    widths = _col_widths(headers, rows, width)
    for pt in (16, 15, 14, 13, 12):
        hs = _row_heights(headers, rows, widths, pt)
        if sum(hs) <= avail:
            return {"pt": pt, "widths": widths, "heights": hs, "headers": headers, "rows": rows}, []
    pt = 12
    hs = _row_heights(headers, rows, widths, pt)
    head_h = hs[0] if headers else 0.0
    used, keep = head_h, 0
    for h in hs[1 if headers else 0:]:
        if used + h > avail and keep >= 1:
            break
        used += h
        keep += 1
    keep = max(1, keep)
    kept_hs = (hs[:1] if headers else []) + hs[(1 if headers else 0):(1 if headers else 0) + keep]
    return ({"pt": pt, "widths": widths, "heights": kept_hs, "headers": headers, "rows": rows[:keep]},
            rows[keep:])


def _plan_case(text: str, width: float, avail: float) -> Optional[Dict[str, Any]]:
    for pt in (17, 16, 15, 14, 13, 12):
        h = 0.18 + _text_h("Case context", width - 0.5, pt, bold=True) + 0.08 + _text_h(text, width - 0.5, pt) + 0.37
        if h <= avail:
            return {"pt": pt, "h": h}
    return None


def _plan_bullets(bullets: List[str], width: float, avail: float,
                  max_pt: int = 24) -> Tuple[Dict[str, Any], List[str]]:
    inner_w, pad = width - 0.6, 0.55
    for pt in (p for p in (24, 22, 20, 19, 18, 17, 16) if p <= max_pt):
        h = _bullets_h(bullets, inner_w, pt) + pad
        if h <= avail:
            return {"pt": pt, "h": h, "items": bullets}, []
    # Too many to read at 16pt: split across slides, evenly rather than leaving one straggler.
    pt = 16
    fits = 0
    for k in range(len(bullets), 0, -1):
        if _bullets_h(bullets[:k], inner_w, pt) + pad <= avail:
            fits = k
            break
    if fits == 0:  # a single very long bullet: allow it smaller
        pt, fits = 14, 1
    pages = -(-len(bullets) // fits)
    keep = -(-len(bullets) // pages)
    items = bullets[:keep]
    return {"pt": pt, "h": min(avail, _bullets_h(items, inner_w, pt) + pad), "items": items}, bullets[keep:]


def _plan_page(c: Dict[str, Any]) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
    plan: Dict[str, Any] = {}
    left = _empty_content()
    avail = AREA_BOTTOM - AREA_TOP

    if c["formula"]:
        pt, h = _fit_formula(c["formula"])
        plan["formula"] = {"text": c["formula"], "pt": pt, "h": h}
        avail -= h + GAP

    diagram = c["diagram"][:6]
    left["diagram"] = c["diagram"][6:]
    if diagram:
        plan["diagram"] = {"steps": diagram, "h": 1.0}
        avail -= 1.0 + GAP

    bullets, table, case = list(c["bullets"]), c["table"], c["case"]
    has_other = bool(bullets or table["rows"] or table["headers"] or case)

    # Cards row
    if c["cards"]:
        cards = c["cards"][:4]
        left["cards"] = c["cards"][4:]

        def fit_cards(cards_: List[Dict[str, str]], allowed: float, min_pt: int) -> Optional[Dict[str, Any]]:
            n = len(cards_)
            card_w = (CW - GAP * (n - 1)) / n
            for pt in range(20, min_pt - 1, -1):
                need = max(_card_need(cd, card_w - 0.5, pt) for cd in cards_)
                if need <= allowed:
                    return {"cards": cards_, "pt": pt, "w": card_w, "h": need}
            return None

        chosen = None
        if has_other:
            chosen = fit_cards(cards, max(1.8, avail * 0.5), 14)
            if chosen is None:
                # Keep the cards together; the other content moves to the next slide.
                left["bullets"], left["table"], left["case"] = bullets, table, case
                bullets, table, case = [], {"headers": [], "rows": []}, ""
                has_other = False
        while chosen is None:
            chosen = fit_cards(cards, avail, 13)
            if chosen is None:
                if len(cards) == 1:
                    chosen = {"cards": cards, "pt": 13, "w": CW, "h": avail}
                else:
                    left["cards"] = cards[-1:] + left["cards"]
                    cards = cards[:-1]
        plan["cards"] = chosen
        avail -= chosen["h"] + GAP
        if has_other and avail < 1.3:
            left["bullets"], left["table"], left["case"] = bullets, table, case
            bullets, table, case = [], {"headers": [], "rows": []}, ""

    # Middle: bullets / table / case in one or two columns
    has_table = bool(table["rows"] or table["headers"])
    if bullets or has_table or case:
        if bullets and (has_table or case):
            lw = CW * 0.54
            cols = [("bullets", lw), ("right", CW - lw - 0.35)]
        elif has_table and case:
            lw = CW * 0.56
            cols = [("table", lw), ("case", CW - lw - 0.35)]
        else:
            cols = [("bullets" if bullets else "table" if has_table else "case", CW)]

        col_plans = []
        for kind, width in cols:
            items = []
            if kind == "bullets":
                # Beside a table or case box, keep bullets close to that text size.
                bp, rest = _plan_bullets(bullets, width, avail, max_pt=20 if len(cols) > 1 else 24)
                left["bullets"] = rest + left["bullets"]
                items.append(("bullets", bp))
            if kind in ("table", "right") and has_table:
                tp, rest_rows = _plan_table(table, width, avail)
                if rest_rows:
                    left["table"] = {"headers": table["headers"], "rows": rest_rows}
                items.append(("table", tp))
            if kind in ("case", "right") and case:
                used = sum(sum(p["heights"]) + GAP for k, p in items if k == "table")
                cp = _plan_case(case, width, avail - used)
                if cp is None and not items:
                    cp = {"pt": 12, "h": avail}  # oversized case alone: draw at minimum size
                if cp is None:
                    left["case"] = case
                else:
                    cp["text"] = case
                    items.append(("case", cp))
            col_h = 0.0
            for k, p in items:
                col_h += (sum(p["heights"]) if k == "table" else p["h"]) + GAP
            col_plans.append({"width": width, "items": items, "h": max(0.0, col_h - GAP)})
        plan["middle"] = col_plans

    leftover = left if _has_any(left) else None
    return plan, leftover


# ---------------------------------------------------------------------------
# Page drawing
# ---------------------------------------------------------------------------

def _draw_formula(slide, f, y):
    _rect(slide, X0, y, CW, f["h"], NAVY_LIGHT, line=NAVY, rounded=True, line_w=1.1)
    tf = _textbox(slide, X0 + 0.3, y, CW - 0.6, f["h"], anchor=MSO_ANCHOR.MIDDLE)
    _add_par(tf, True, f["text"], f["pt"], NAVY, bold=True, align=PP_ALIGN.CENTER)


def _draw_cards(slide, plan, y):
    for idx, card in enumerate(plan["cards"]):
        x = X0 + idx * (plan["w"] + GAP)
        _rect(slide, x, y, plan["w"], plan["h"], WHITE, line=BORDER, rounded=True)
        _rect(slide, x, y, plan["w"], 0.08, GOLD if idx == 0 else NAVY)
        tf = _textbox(slide, x + 0.25, y + 0.25, plan["w"] - 0.5, plan["h"] - 0.4)
        first = True
        if card["heading"]:
            _add_par(tf, True, card["heading"], plan["pt"] + 2, NAVY, face=HEAD_FONT, bold=True, space_after=6)
            first = False
        if card["body"]:
            _add_par(tf, first, card["body"], plan["pt"], INK_SOFT)


def _draw_bullets(slide, bp, x, y, w, h):
    _rect(slide, x, y, w, h, WHITE, line=BORDER, rounded=True)
    tf = _textbox(slide, x + 0.3, y + 0.25, w - 0.6, h - 0.4)
    for i, b in enumerate(bp["items"]):
        p = _add_par(tf, i == 0, b, bp["pt"], INK, space_after=bp["pt"] * 0.55)
        _make_bullet(p, bp["pt"])


def _draw_table(slide, tp, x, y, w):
    all_rows = ([tp["headers"]] if tp["headers"] else []) + tp["rows"]
    n_cols = len(tp["widths"])
    shape = slide.shapes.add_table(len(all_rows), n_cols, Inches(x), Inches(y), Inches(w), Inches(sum(tp["heights"])))
    tbl = shape.table
    for i, cw in enumerate(tp["widths"]):
        tbl.columns[i].width = Inches(cw)
    for r_idx, row in enumerate(all_rows):
        tbl.rows[r_idx].height = Inches(tp["heights"][r_idx])
        is_head = bool(tp["headers"]) and r_idx == 0
        for c_idx in range(n_cols):
            cell = tbl.cell(r_idx, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if is_head else (WHITE if r_idx % 2 else NAVY_LIGHT)
            cell.margin_left = cell.margin_right = Inches(0.1)
            cell.margin_top = cell.margin_bottom = Inches(0.06)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.text = row[c_idx] if c_idx < len(row) else ""
            _style(p, tp["pt"], WHITE if is_head else INK, bold=is_head)


def _draw_case(slide, cp, x, y, w):
    _rect(slide, x, y, w, cp["h"], GOLD_LIGHT, line=GOLD, rounded=True, line_w=1.2)
    tf = _textbox(slide, x + 0.25, y + 0.18, w - 0.5, cp["h"] - 0.3)
    _add_par(tf, True, "Case context", cp["pt"], GOLD_DARK, bold=True, space_after=4)
    _add_par(tf, False, cp["text"], cp["pt"], INK)


def _draw_diagram(slide, steps: List[str], y: float, h: float) -> None:
    n = len(steps)
    arrow_w, gap = 0.3, 0.1
    box_w = (CW - (n - 1) * (arrow_w + 2 * gap)) / n
    pt = 16
    while pt > 10 and any(_text_h(s, box_w - 0.24, pt, bold=True) > h - 0.16 for s in steps):
        pt -= 1
    x = X0
    for idx, label in enumerate(steps):
        box = _rect(slide, x, y, box_w, h, NAVY if idx == 0 else WHITE, line=NAVY, rounded=True, line_w=1.3)
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = Inches(0.12)
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.text = label
        _style(p, pt, WHITE if idx == 0 else NAVY, bold=True, align=PP_ALIGN.CENTER)
        x += box_w
        if idx < n - 1:
            arr = slide.shapes.add_shape(
                MSO_SHAPE.RIGHT_ARROW, Inches(x + gap), Inches(y + h / 2 - 0.15), Inches(arrow_w), Inches(0.3)
            )
            arr.fill.solid()
            arr.fill.fore_color.rgb = GOLD
            arr.line.fill.background()
            arr.shadow.inherit = False
            x += arrow_w + 2 * gap


def _render_body(slide, plan: Dict[str, Any]) -> None:
    blocks = []
    if "formula" in plan:
        blocks.append(plan["formula"]["h"])
    if plan.get("cards"):
        blocks.append(plan["cards"]["h"])
    if plan.get("middle"):
        blocks.append(max(col["h"] for col in plan["middle"]))
    if "diagram" in plan:
        blocks.append(plan["diagram"]["h"])
    total = sum(blocks) + GAP * max(0, len(blocks) - 1)
    spare = (AREA_BOTTOM - AREA_TOP) - total
    y = AREA_TOP + max(0.0, spare) * 0.4  # sit slightly above centre

    if "formula" in plan:
        _draw_formula(slide, plan["formula"], y)
        y += plan["formula"]["h"] + GAP
    if plan.get("cards"):
        _draw_cards(slide, plan["cards"], y)
        y += plan["cards"]["h"] + GAP
    if plan.get("middle"):
        mid_h = max(col["h"] for col in plan["middle"])
        x = X0
        for col in plan["middle"]:
            cy = y
            for kind, p in col["items"]:
                if kind == "bullets":
                    _draw_bullets(slide, p, x, cy, col["width"], mid_h if len(col["items"]) == 1 else p["h"])
                    cy += p["h"] + GAP
                elif kind == "table":
                    _draw_table(slide, p, x, cy, col["width"])
                    cy += sum(p["heights"]) + GAP
                elif kind == "case":
                    _draw_case(slide, p, x, cy, col["width"])
                    cy += p["h"] + GAP
            x += col["width"] + 0.35
        y += mid_h + GAP
    if "diagram" in plan:
        _draw_diagram(slide, plan["diagram"]["steps"], y, plan["diagram"]["h"])




# ---------------------------------------------------------------------------
# Slide chrome
# ---------------------------------------------------------------------------

def _fit_title(text: str, width: float, max_pt: int, min_pt: int, max_h: float) -> int:
    for pt in range(max_pt, min_pt - 1, -1):
        if _line_count(text, width, pt, HEAD_FONT, True) <= 2 and _text_h(text, width, pt, HEAD_FONT, True) <= max_h:
            return pt
    return min_pt


def _add_header(slide, title: str) -> None:
    _rect(slide, 0, 0, SLIDE_W, 1.05, NAVY)
    _rect(slide, 0, 1.05, SLIDE_W, 0.05, GOLD)
    pt = _fit_title(title, CW, 28, 18, 0.85)
    tf = _textbox(slide, X0, 0.1, CW, 0.85, anchor=MSO_ANCHOR.MIDDLE)
    _add_par(tf, True, title, pt, WHITE, face=HEAD_FONT, bold=True)


def _add_footer(slide, deck_title: str, number: int) -> None:
    label = deck_title if len(deck_title) <= 90 else deck_title[:87] + "…"
    right = SLIDE_W - X0  # page number's right edge; moves left of the logo when there is one
    logo = _STYLE.get("logo_png")
    if logo:
        right = add_logo(slide, logo, SLIDE_W - X0 - 1.5, 6.98, 1.5, 0.34, align="right") - 0.15
    tf = _textbox(slide, X0, 7.0, max(4.0, right - 1.0 - X0), 0.3)
    _add_par(tf, True, f"{footer_label(_STYLE, 'STERLING IQ')}  ·  {label}", 10, MUTED)
    tf = _textbox(slide, right - 1.0, 7.0, 1.0, 0.3)
    _add_par(tf, True, str(number), 10, MUTED, align=PP_ALIGN.RIGHT)


def _set_notes(slide, s: Dict[str, Any], continued: bool) -> None:
    if continued:
        text = "(Continued from the previous slide.)"
    else:
        parts = []
        if s.get("time_minutes"):
            parts.append(f"Time: about {s['time_minutes']} min")
        if s.get("teacher_script"):
            parts.append(s["teacher_script"])
        if s.get("real_world_example"):
            parts.append(f"Real-world example: {s['real_world_example']}")
        if s.get("board_cue"):
            parts.append(f"Board cue: {s['board_cue']}")
        if s.get("ask_class"):
            parts.append(f"Ask the class: {s['ask_class']}")
        text = "\n\n".join(parts)
    if text:
        slide.notes_slide.notes_text_frame.text = text


# ---------------------------------------------------------------------------
# Public: build the PPTX
# ---------------------------------------------------------------------------

def build_slides_pptx_bytes(deck: Dict[str, Any], style: Optional[Dict[str, Any]] = None) -> bytes:
    """`style` = {"theme", "logo_png", "footer_text", "college", "color"} (see app._pptx_style):
    theme colours, logo and footer. Content layout and text fitting are the same either way."""
    pal = style_palette(style)
    with _STYLE_LOCK:
        saved = {k: globals()[k] for k in _THEMED}
        try:
            if pal:
                globals().update({
                    "NAVY": pal["title_bg"], "NAVY_DARK": pal["title_bg_dark"], "NAVY_LIGHT": pal["title_bg_light"],
                    "GOLD": pal["accent"], "GOLD_DARK": pal["accent_dark"], "GOLD_LIGHT": pal["accent_light"],
                    "CREAM": pal["bg"], "BORDER": pal["border"], "INK": pal["ink"], "MUTED": pal["muted"],
                    "ACCENT_ON_DARK": pal["accent_on_dark"],
                })
            globals()["_STYLE"] = dict(style or {})
            return _build_slides(deck)
        finally:
            globals().update(saved)


def _build_slides(deck: Dict[str, Any]) -> bytes:
    deck = normalize_deck(deck)
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    blank = prs.slide_layouts[6]
    deck_title = deck["deck_title"]

    # Title slide
    t_slide = prs.slides.add_slide(blank)
    _set_bg(t_slide, NAVY)
    _rect(t_slide, 10.6, 0, SLIDE_W - 10.6, SLIDE_H, NAVY_DARK)
    _rect(t_slide, 10.52, 0, 0.08, SLIDE_H, ACCENT_ON_DARK)
    _rect(t_slide, 0.9, 2.0, 1.6, 0.08, ACCENT_ON_DARK)
    add_logo(t_slide, _STYLE.get("logo_png"), 0.9, 0.7, 2.6, 0.85, plate=True)
    pt = _fit_title(deck_title, 9.2, 44, 28, 2.1)
    tf = _textbox(t_slide, 0.9, 2.25, 9.2, 2.2)
    _add_par(tf, True, deck_title, pt, WHITE, face=HEAD_FONT, bold=True)
    tf = _textbox(t_slide, 0.9, 4.6, 9.2, 1.0)
    _add_par(tf, True, deck["deck_subtitle"] or "STERLING IQ · Faculty Presentation", 18, RGBColor(225, 220, 210))
    if _STYLE.get("college"):
        tf = _textbox(t_slide, 0.9, 6.55, 9.2, 0.45)
        _add_par(tf, True, _STYLE["college"], 14, RGBColor(225, 220, 210))

    # Content slides (with continuation slides for overflow)
    sources = list(deck["slides"])
    if deck["references"]:
        sources.append({"title": "References", "bullets": deck["references"], "table": {}, "cards": []})

    for s in sources:
        content = _content_of(s)
        page = 0
        while content is not None and _has_any(content) and page < 8:
            slide = prs.slides.add_slide(blank)
            _set_bg(slide, CREAM)
            _add_header(slide, s["title"] if page == 0 else f"{s['title']} (cont.)")
            plan, leftover = _plan_page(content)
            _render_body(slide, plan)
            _add_footer(slide, deck_title, len(prs.slides))
            _set_notes(slide, s, continued=page > 0)
            if leftover is not None and leftover == content:
                break  # no progress possible; avoid an endless loop
            content = leftover
            page += 1

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()

