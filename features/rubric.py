"""Rubric Builder: "what are students submitting?" -> an editable analytic rubric.

Page:  GET /rubric-builder        (?q= makes a rubric at once, ?open=<My Work id> reopens one)
API:
  POST /api/rubric/parse     {query} -> {understood: {topic, marks, levels, criteria}}
  POST /api/rubric/generate  {query, brief?, criteria?, levels?, marks?}
                             -> {rubric, understood, source: "ai"|"starter", aiStatus?, notice?}
                             Without AI (or when the AI fails) it still answers 200 with a starter
                             rubric built in code, labelled source="starter".
  POST /api/rubric/refine    {rubric, instruction} -> {rubric, source}  (AI; a few changes work without it)
  POST /api/rubric/export    {rubric, format: "docx"|"json"} -> Word file (landscape table) or clean JSON

Rubric shape: {title, levels: [names, best first], criteria: [{name, marks, descriptors: [one per level]}], total}
"""

from __future__ import annotations

import io
import re
from typing import Any, Dict, List, Optional

from flask import Blueprint, Response, jsonify, render_template, request
from flask_login import login_required

from features import references_service as svc
from features.ai import AINotReady, ai_error_response, ai_status, ask_ai_json

bp = Blueprint("rubric", __name__)

DEFAULTS = {"criteria": 4, "levels": 4, "marks": 20}
LIMITS = {"criteria": (2, 10), "levels": (2, 6), "marks": (1, 500)}
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
STARTER_LABEL = "Starter rubric, edit to fit"

LEVEL_NAMES = {
    2: ["Meets expectations", "Below expectations"],
    3: ["Excellent", "Satisfactory", "Needs improvement"],
    4: ["Excellent", "Good", "Satisfactory", "Needs improvement"],
    5: ["Excellent", "Very good", "Good", "Satisfactory", "Needs improvement"],
    6: ["Outstanding", "Excellent", "Very good", "Good", "Satisfactory", "Needs improvement"],
}

_NUM_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
              "fifteen": 15, "twenty": 20, "twenty-five": 25, "thirty": 30, "forty": 40, "fifty": 50, "hundred": 100}
_NUM = r"(\d{1,3}|" + "|".join(sorted(_NUM_WORDS, key=len, reverse=True)) + r")"


@bp.route("/rubric-builder")
@login_required
def page():
    try:
        ai_ready = bool(ai_status().get("configured"))
    except Exception:
        ai_ready = False
    return render_template("rubric_builder.html", ai_ready=ai_ready)


# ---------------------------------------------------------------- query parsing (no AI)

def _num(s: str) -> int:
    s = s.lower()
    return int(s) if s.isdigit() else _NUM_WORDS.get(s, 0)


def _clamp(key: str, value: Any) -> Optional[int]:
    try:
        v = int(float(value))
    except (TypeError, ValueError):
        return None
    lo, hi = LIMITS[key]
    return max(lo, min(hi, v))


def parse_query(query: str) -> Dict[str, Any]:
    """'marketing plan presentation, 20 marks, 4 levels' -> {topic, marks, levels, criteria, found: [...]}."""
    q = re.sub(r"\s+", " ", str(query or "")).strip()
    found = {}
    patterns = {
        "marks": [rf"\b{_NUM}\s*-?\s*(?:marks?|mks?|points?|pts?)\b", rf"\bout of\s+{_NUM}\b", rf"\b(?:total|for)\s+{_NUM}\b(?!\s*(?:levels?|criteria))"],
        "levels": [rf"\b{_NUM}\s*-?\s*(?:levels?|bands?|grades?|scales?|columns?)\b", rf"\b{_NUM}\s*-?\s*point scale\b"],
        "criteria": [rf"\b{_NUM}\s*-?\s*(?:criteria|criterion|criterions|rows?|dimensions?|parameters?|aspects?)\b"],
    }
    rest = q
    for key in ("levels", "criteria", "marks"):
        for pat in patterns[key]:
            m = re.search(pat, rest, re.I)
            if m:
                v = _clamp(key, _num(m.group(1)))
                if v:
                    found[key] = v
                    rest = rest[: m.start()] + " " + rest[m.end():]
                break
    topic = re.sub(r"\s{2,}", " ", rest)
    connector = r"(rubric|for|a|an|with|and|of|in|using|having|marking|total)"
    topic = re.sub(rf"\b{connector}\b(?=\s*(?:[,;|·]|$))", "", topic, flags=re.I)  # dangling "with", "and"
    for _ in range(3):
        topic = re.sub(rf"(?:^|\s){connector}\s*$", "", topic.strip(" ,;:-·|"), flags=re.I)
    topic = re.sub(r"^\s*(a |an |rubric for |make |create |build )+", "", topic, flags=re.I)
    topic = re.sub(r"\s*[,;|·]+\s*", ", ", topic).strip(" ,;:-")
    topic = re.sub(r"(,\s*)+$", "", re.sub(r"\s{2,}", " ", topic)).strip()
    out = {k: found.get(k, DEFAULTS[k]) for k in DEFAULTS}
    out["topic"] = topic[:160] or "Assignment"
    out["found"] = sorted(found)
    return out


def understood(body: Dict[str, Any]) -> Dict[str, Any]:
    """Query numbers, overridden by any number the teacher set in the form."""
    u = parse_query(body.get("query") or "")
    for key in ("criteria", "levels", "marks"):
        v = _clamp(key, body.get(key)) if body.get(key) not in (None, "") else None
        if v:
            u[key] = v
    return u


# ---------------------------------------------------------------- normalising

def distribute(weights: List[float], total: int) -> List[int]:
    """Whole marks that add up to `total`, proportional to `weights` (largest remainder). Each gets
    at least 1 mark when the total allows."""
    n = len(weights)
    if n == 0:
        return []
    w = [max(0.0, float(x or 0)) for x in weights]
    if sum(w) <= 0:
        w = [1.0] * n
    raw = [total * x / sum(w) for x in w]
    base = [int(r) for r in raw]
    order = sorted(range(n), key=lambda i: raw[i] - base[i], reverse=True)
    for i in order[: total - sum(base)]:
        base[i] += 1
    if total >= n:  # nobody gets zero: take from the largest
        for i in range(n):
            while base[i] < 1:
                j = max(range(n), key=lambda k: base[k])
                base[j] -= 1
                base[i] += 1
    return base


def _text(v: Any, limit: int = 600) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:limit]


def normalise(raw: Any, total: Optional[int], levels_wanted: Optional[int] = None) -> Dict[str, Any]:
    """Validate an AI (or edited) rubric and make the marks add up to `total`. Raises ValueError if unusable.
    total=None keeps the marks as they are (rounded to halves) and reports their sum."""
    if not isinstance(raw, dict):
        raise ValueError("not an object")
    levels = [_text(x, 60) for x in (raw.get("levels") or []) if _text(x, 60)][:6]
    crit_in = [c for c in (raw.get("criteria") or []) if isinstance(c, dict) and _text(c.get("name"), 120)][:12]
    if not crit_in:
        raise ValueError("no criteria")
    if len(levels) < 2:
        n = max(2, min(6, levels_wanted or max(len(c.get("descriptors") or []) for c in crit_in) or 4))
        levels = list(LEVEL_NAMES[n])
    criteria = []
    for c in crit_in:
        desc = [_text(d) for d in (c.get("descriptors") or []) if isinstance(d, (str, int, float))]
        desc = (desc + [""] * len(levels))[: len(levels)]
        try:
            marks = float(c.get("marks") or 0)
        except (TypeError, ValueError):
            marks = 0
        criteria.append({"name": _text(c.get("name"), 120), "marks": marks, "descriptors": desc})
    if total is None:
        for c in criteria:
            c["marks"] = max(0.0, round(c["marks"] * 2) / 2)
            c["marks"] = int(c["marks"]) if c["marks"] == int(c["marks"]) else c["marks"]
        total = sum(c["marks"] for c in criteria)
    else:
        for c, m in zip(criteria, distribute([c["marks"] for c in criteria], total)):
            c["marks"] = m
    return {"title": _text(raw.get("title"), 160) or "Rubric", "levels": levels, "criteria": criteria, "total": total}


# ---------------------------------------------------------------- starter rubric (no AI)

CRITERIA_BANK = {
    "presentation": [("Content and understanding", "understanding of the topic"), ("Structure and flow", "structure and flow"),
                     ("Delivery and communication", "delivery and communication"), ("Slides and visual aids", "use of slides and visuals"),
                     ("Handling questions", "handling of questions")],
    "case": [("Problem identification", "identification of the key problem"), ("Analysis using concepts", "analysis using course concepts"),
             ("Use of evidence", "use of facts and evidence from the case"), ("Recommendations", "practical, justified recommendations"),
             ("Structure and writing", "structure and writing")],
    "report": [("Focus and research question", "focus on a clear question"), ("Use of sources and evidence", "use of sources and evidence"),
               ("Method and analysis", "method and analysis"), ("Findings and conclusions", "findings and conclusions"),
               ("Structure, writing and referencing", "structure, writing and referencing")],
    "reflective": [("Depth of reflection", "reflection on own learning"), ("Link to theory", "links to course concepts"),
                   ("Examples from experience", "use of personal examples"), ("Learning and next steps", "learning and next steps"),
                   ("Clarity of writing", "clarity of writing")],
    "group": [("Quality of the work", "quality of the final work"), ("Analysis and ideas", "analysis and ideas"),
              ("Teamwork and contribution", "teamwork and fair contribution"), ("Presentation of results", "presentation of results"),
              ("Planning and timeliness", "planning and timeliness")],
    "lab": [("Aim and procedure", "statement of aim and procedure"), ("Observations and data", "recording of observations and data"),
            ("Calculations and results", "calculations and results"), ("Inference and conclusion", "inference and conclusion"),
            ("Neatness and completeness", "neatness and completeness")],
    "viva": [("Conceptual understanding", "understanding of concepts"), ("Application", "application to examples"),
             ("Clarity of answers", "clarity of answers"), ("Confidence and communication", "confidence and communication")],
    "poster": [("Content accuracy", "accuracy of content"), ("Layout and visual design", "layout and visual design"),
               ("Clarity of message", "clarity of the main message"), ("Use of evidence and sources", "use of evidence and sources")],
    "general": [("Content and understanding", "understanding of the topic"), ("Analysis", "analysis and critical thinking"),
                ("Use of evidence and examples", "use of evidence and examples"), ("Structure and presentation", "structure and presentation")],
}
EXTRA_CRITERIA = [("Originality", "original thinking"), ("Referencing", "referencing and academic honesty"),
                  ("Use of course concepts", "use of course concepts"), ("Timeliness and completeness", "completeness and timeliness"),
                  ("Practical relevance", "practical relevance"), ("Language and grammar", "language and grammar")]
_KIND_WORDS = [("presentation", r"present|pitch|seminar|talk|ppt|slides"), ("case", r"\bcase"),
               ("reflective", r"reflect|journal|diary|log\b"), ("group", r"group|team"), ("lab", r"\blab|practical|experiment"),
               ("viva", r"viva|oral|interview"), ("poster", r"poster|infographic"),
               ("report", r"report|research|project|dissertation|essay|paper|assignment|plan\b|proposal")]
_SCALE = [
    "Excellent {w}: thorough, accurate and insightful; goes beyond the basics.",
    "Very good {w}: accurate and well supported, with very minor gaps.",
    "Good {w}: mostly accurate and clear, with a few gaps.",
    "Adequate {w}: covers the basics but lacks depth or support.",
    "Limited {w}: thin, partly unclear or with errors.",
    "Little or no {w}; major parts missing or incorrect.",
]


def assignment_kind(text: str) -> str:
    t = (text or "").lower()
    for kind, pat in _KIND_WORDS:
        if re.search(pat, t):
            return kind
    return "general"


def descriptors_for(what: str, n_levels: int) -> List[str]:
    out = []
    for i in range(n_levels):
        p = i / (n_levels - 1) if n_levels > 1 else 0
        line = _SCALE[int(p * 5 + 0.5)].format(w=what)
        out.append(line[0].upper() + line[1:])
    return out


def starter_criterion(name: str, n_levels: int, what: str = "") -> Dict[str, Any]:
    return {"name": name, "marks": 0, "descriptors": descriptors_for(what or name.lower(), n_levels)}


def starter_rubric(u: Dict[str, Any], brief: str = "") -> Dict[str, Any]:
    kind = assignment_kind(f"{u['topic']} {brief}")
    bank = list(CRITERIA_BANK[kind])
    for extra in EXTRA_CRITERIA + CRITERIA_BANK["general"]:
        if all(extra[0] != b[0] for b in bank):
            bank.append(extra)
    chosen = bank[: u["criteria"]]
    levels = list(LEVEL_NAMES[u["levels"]])
    topic = u["topic"].strip()
    title = f"Rubric: {topic[0].upper() + topic[1:]}" if topic and topic != "Assignment" else "Assignment rubric"
    rubric = {"title": title, "levels": levels,
              "criteria": [starter_criterion(name, len(levels), what) for name, what in chosen]}
    return normalise(rubric, u["marks"])


# ---------------------------------------------------------------- AI

SYSTEM = (
    "You write analytic marking rubrics for college teachers in India (BBA, MBA, B.Com and similar). "
    "Return ONLY a JSON object: {\"title\": str, \"levels\": [level names, best first], "
    "\"criteria\": [{\"name\": str, \"marks\": number, \"descriptors\": [one per level, same order as levels]}]}. "
    "Criteria must be distinct, observable and specific to the assignment. Descriptors: one short sentence each "
    "(at most 22 words), plain English, describing what the work looks like at that level, so different teachers "
    "would give the same level. Marks must add up to the total."
)


def _ai_prompt(u: Dict[str, Any], brief: str) -> str:
    lines = [f"Assignment: {u['topic']}", f"Total marks: {u['marks']}", f"Number of criteria: {u['criteria']}",
             f"Number of levels: {u['levels']} (suggested names: {', '.join(LEVEL_NAMES[u['levels']])})"]
    if brief:
        lines.append(f"Assignment brief from the teacher:\n{brief[:6000]}")
    return "\n".join(lines)


AI_NOTICES = {  # shown after "Starter rubric, edit to fit."
    "not_configured": "AI isn't set up yet, so this one was built from your words.",
    "provider_error": "The AI couldn't run just now, so this one was built from your words.",
    "network": "Couldn't reach the AI, so this one was built from your words.",
}


@bp.route("/api/rubric/parse", methods=["POST"])
@login_required
def parse():
    return jsonify({"understood": understood(request.get_json(silent=True) or {})})


@bp.route("/api/rubric/generate", methods=["POST"])
@login_required
def generate():
    body = request.get_json(silent=True) or {}
    query = _text(body.get("query"), 300)
    brief = str(body.get("brief") or "").strip()[:8000]
    if not query and not brief:
        return jsonify({"error": "Type what students are submitting, for example “case analysis, 20 marks”."}), 400
    u = understood(body)
    if not query and brief:
        u["topic"] = _text(brief.split("\n")[0], 80) or "Assignment"
    try:
        raw = ask_ai_json(SYSTEM, [{"role": "user", "content": _ai_prompt(u, brief)}])
        rubric = normalise(raw, u["marks"], u["levels"])
        return jsonify({"rubric": rubric, "understood": u, "source": "ai"})
    except AINotReady as exc:
        code, why = exc.code, AI_NOTICES.get(exc.code, AI_NOTICES["provider_error"])
    except ValueError:
        code, why = "provider_error", "The AI's answer wasn't complete, so this one was built from your words."
    return jsonify({"rubric": starter_rubric(u, brief), "understood": u, "source": "starter",
                    "label": STARTER_LABEL, "aiStatus": code, "notice": why})


_ADD_RE = re.compile(r"^\s*(?:please\s+)?add\s+(?:a|an|one)?\s*(?:new\s+)?(?:criterion|criteria|row)\s*(?:for|on|about|called|:)?\s*(.+?)\s*$", re.I)


@bp.route("/api/rubric/refine", methods=["POST"])
@login_required
def refine():
    body = request.get_json(silent=True) or {}
    instruction = _text(body.get("instruction"), 500)
    try:
        current = body.get("rubric") or {}
        total = _clamp("marks", current.get("total") or sum(float(c.get("marks") or 0) for c in current.get("criteria") or [])) or DEFAULTS["marks"]
        rubric = normalise(current, total)
    except (ValueError, TypeError, AttributeError):
        return jsonify({"error": "Make a rubric first, then ask for changes."}), 400
    if not instruction:
        return jsonify({"error": "Type what to change, for example “simpler language”."}), 400
    try:
        raw = ask_ai_json(SYSTEM + " Keep the same JSON shape. Change only what the teacher asks; keep the total marks.",
                          [{"role": "user", "content": f"Current rubric (total {total} marks):\n{_json(rubric)}\n\nChange: {instruction}"}])
        return jsonify({"rubric": normalise(raw, total, len(rubric["levels"])), "source": "ai"})
    except AINotReady as exc:
        m = _ADD_RE.match(instruction)
        if m and len(rubric["criteria"]) < 12:  # this one works without AI
            name = m.group(1).strip(" .").capitalize()[:80]
            crit = rubric["criteria"] + [starter_criterion(name, len(rubric["levels"]), name.lower())]
            crit[-1]["marks"] = max(1, round(total / len(crit)))
            return jsonify({"rubric": normalise(dict(rubric, criteria=crit), total), "source": "starter"})
        return ai_error_response(exc)
    except ValueError:
        return jsonify({"error": "The AI's answer wasn't complete. Please try again.", "aiStatus": "provider_error"}), 502


def _json(obj: Any) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False)


# ---------------------------------------------------------------- export

def rubric_docx(rubric: Dict[str, Any]) -> bytes:
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    branding = svc.safe_branding()
    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    w, h = (Cm(27.94), Cm(21.59)) if branding.get("page_size") == "Letter" else (Cm(29.7), Cm(21.0))
    sec.page_width, sec.page_height = w, h
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Cm(1.6))
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10)
    svc.add_letterhead(doc, branding)
    doc.add_heading(rubric["title"], level=1)
    sub = doc.add_paragraph().add_run(f"Total: {rubric['total']} marks · {len(rubric['criteria'])} criteria · {len(rubric['levels'])} levels")
    sub.font.size = Pt(9.5)
    sub.font.color.rgb = RGBColor(0x6B, 0x73, 0x85)

    levels = rubric["levels"]
    table = doc.add_table(rows=1, cols=len(levels) + 1)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    def shade(cell, hex_fill):
        tc_pr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), hex_fill)
        tc_pr.append(shd)

    head = table.rows[0].cells
    for i, name in enumerate(["Criterion (marks)"] + levels):
        head[i].text = ""
        r = head[i].paragraphs[0].add_run(name)
        r.bold = True
        r.font.size = Pt(10)
        shade(head[i], "EEF2FB")
    for c in rubric["criteria"]:
        cells = table.add_row().cells
        cells[0].text = ""
        p = cells[0].paragraphs[0]
        r = p.add_run(c["name"])
        r.bold = True
        r2 = p.add_run(f"\n{c['marks']} mark{'s' if c['marks'] != 1 else ''}")
        r2.font.size = Pt(9)
        r2.font.color.rgb = RGBColor(0x6B, 0x73, 0x85)
        for i, d in enumerate(c["descriptors"]):
            cells[i + 1].text = d
    usable = (w - Cm(3.2))
    first = Cm(4.8)
    other = int((usable - first) / max(1, len(levels)))
    for row in table.rows:
        row.cells[0].width = first
        for cell in row.cells[1:]:
            cell.width = other
    # repeat the header row on every page
    tr_pr = table.rows[0]._tr.get_or_add_trPr()
    hdr = OxmlElement("w:tblHeader")
    hdr.set(qn("w:val"), "true")
    tr_pr.append(hdr)
    footer = str(branding.get("footer_text") or "").strip()
    if footer:
        sec.footer.paragraphs[0].text = footer
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@bp.route("/api/rubric/export", methods=["POST"])
@login_required
def export():
    body = request.get_json(silent=True) or {}
    raw = body.get("rubric") or {}
    try:
        rubric = normalise(raw, None)  # export exactly the marks the teacher set
    except (ValueError, TypeError, AttributeError):
        return jsonify({"error": "There's no rubric to export yet."}), 400
    if body.get("format") == "json":
        return jsonify({"rubric": rubric})
    slug = re.sub(r"[^a-z0-9]+", "-", rubric["title"].lower()).strip("-")[:60] or "rubric"
    return Response(rubric_docx(rubric), mimetype=DOCX_MIME,
                    headers={"Content-Disposition": f'attachment; filename="{slug}.docx"'})
