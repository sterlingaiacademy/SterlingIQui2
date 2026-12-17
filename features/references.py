"""References: real papers (OpenAlex), background (Wikipedia) and an AI web overview, with citations.

Page:  GET /references            (?q= searches at once, ?open=<My Work id> reopens a reading list)
API (all need a logged-in teacher; the search text is the only thing sent to outside services):
  POST   /api/references/search   {query, filters: {recent, free, sort: "relevance"|"cited"}, remember: true}
                                  -> {query, papers, background, total, ok: {papers, background}}
  POST   /api/references/web      {query} -> {answer, sources, web}  (AI; 503/502/504 + aiStatus when it can't run)
  GET    /api/references/suggest?q=  -> {suggestions: [{label, detail, query, kind, tool}]}
  DELETE /api/references/recent   {query?}  -> forget one recent search (or all)
  POST   /api/references/export   {items, style, format: "docx"|"txt", title} -> file
  POST   /api/references/cite     {items, style} -> {citations: [{text, html}]}
"""

from __future__ import annotations

import io
import re
from typing import Any, Dict, List

from flask import Blueprint, Response, current_app, jsonify, render_template, request
from flask_login import current_user, login_required

from features import references_service as svc
from features.ai import AINotReady, ai_error_response, ai_status, ask_ai_with_web

bp = Blueprint("references", __name__)

RECENT_KEY = "ref_recent"
RECENT_MAX = 20
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@bp.route("/references")
@login_required
def page():
    try:
        ai_ready = bool(ai_status().get("configured"))
    except Exception:
        ai_ready = False
    return render_template("references.html", ai_ready=ai_ready)


# ---------------------------------------------------------------- recent searches (per teacher)

def _recent() -> List[str]:
    prefs = current_user.preferences or {}
    return [q for q in (prefs.get(RECENT_KEY) or []) if isinstance(q, str) and q.strip()][:RECENT_MAX]


def _save_recent(items: List[str]) -> None:
    from saas.models import db

    prefs = dict(current_user.preferences or {})
    prefs[RECENT_KEY] = items[:RECENT_MAX]
    current_user.preferences = prefs
    db.session.commit()


def remember_search(query: str) -> None:
    q = svc.clean_query(query, 120)
    if not q:
        return
    items = [q] + [x for x in _recent() if x.lower() != q.lower()]
    try:
        _save_recent(items)
    except Exception:  # remembering is a nicety; never fail the search for it
        current_app.logger.warning("references: could not save recent search", exc_info=True)


@bp.route("/api/references/recent", methods=["DELETE"])
@login_required
def forget_recent():
    q = svc.clean_query((request.get_json(silent=True) or {}).get("query"), 120)
    items = [x for x in _recent() if q and x.lower() != q.lower()]
    _save_recent(items)
    return jsonify({"recent": items})


# ---------------------------------------------------------------- syllabus topics (GET /api/syllabi)

def syllabus_topics() -> List[Dict[str, str]]:
    """Units and topics from the teacher's syllabi (theirs + shared in their college), via the
    GET /api/syllabi view, so the college scoping stays in one place. Empty if not available."""
    data: Dict[str, Any] = {}
    try:
        adapter = current_app.url_map.bind("localhost")
        endpoint, args = adapter.match("/api/syllabi", method="GET")
        resp = current_app.make_response(current_app.view_functions[endpoint](**args))
        if resp.status_code == 200:
            data = resp.get_json(silent=True) or {}
    except Exception:
        data = {}
    out, seen = [], set()
    for s in (data.get("syllabi") or [])[:30]:
        subject = str(s.get("subject") or "").strip()
        for u in s.get("units") or []:
            unit = f"Unit {u.get('number')}" if u.get("number") not in (None, "") else ""
            names = [str(u.get("title") or "").strip()] + [str(t).strip() for t in (u.get("topics") or [])]
            for name in names:
                if not name or name.lower() in seen:
                    continue
                seen.add(name.lower())
                out.append({"label": name, "detail": " · ".join(x for x in (unit, subject) if x), "query": name,
                            "kind": "syllabus", "tool": "references"})
    return out


@bp.route("/api/references/suggest")
@login_required
def suggest():
    q = svc.clean_query(request.args.get("q"), 120).lower()
    recent = [{"label": r, "detail": "Recent search", "query": r, "kind": "recent", "tool": "references"}
              for r in _recent() if not q or q in r.lower()][: 4 if q else 6]
    topics = []
    for t in syllabus_topics():
        if not q:
            topics.append(t)
        elif q in t["label"].lower() or all(w in (t["label"] + " " + t["detail"]).lower() for w in q.split()):
            topics.append(t)
        if len(topics) >= (6 if q else 4):
            break
    # matches at the start of a word first, like Google
    if q:
        topics.sort(key=lambda t: 0 if re.search(r"\b" + re.escape(q), t["label"].lower()) else 1)
    return jsonify({"suggestions": recent + topics})


# ---------------------------------------------------------------- search

def _filters(body: Dict[str, Any]) -> Dict[str, Any]:
    f = body.get("filters") if isinstance(body.get("filters"), dict) else {}
    return {"recent": bool(f.get("recent")), "free": bool(f.get("free")),
            "sort": "cited" if f.get("sort") == "cited" else "relevance"}


@bp.route("/api/references/search", methods=["POST"])
@login_required
def search():
    body = request.get_json(silent=True) or {}
    query = svc.clean_query(body.get("query"))
    if len(query) < 2:
        return jsonify({"error": "Type a topic to search, for example “market segmentation”."}), 400
    f = _filters(body)
    res = svc.search_all(query, f["recent"], f["free"], f["sort"])
    if body.get("remember", True):
        remember_search(query)
    papers, background = res["papers"], res["background"]
    return jsonify({
        "query": query,
        "filters": f,
        "papers": papers["papers"],
        "total": papers.get("total", 0),
        "background": background["items"],
        "ok": {"papers": papers["ok"], "background": background["ok"]},
    })


@bp.route("/api/references/web", methods=["POST"])
@login_required
def web():
    query = svc.clean_query((request.get_json(silent=True) or {}).get("query"))
    if len(query) < 2:
        return jsonify({"error": "Type a topic to search."}), 400
    try:
        return jsonify(svc.web_overview(query, ask_ai_with_web))
    except AINotReady as exc:
        return ai_error_response(exc)


# ---------------------------------------------------------------- citations and export

STYLE_NAMES = svc.STYLE_LABELS


def _items(body: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw = body.get("items") if isinstance(body.get("items"), list) else []
    return [i for i in (svc.clean_item(r) for r in raw[:200]) if i]


@bp.route("/api/references/cite", methods=["POST"])
@login_required
def cite_items():
    body = request.get_json(silent=True) or {}
    style = body.get("style") if body.get("style") in svc.STYLES else "apa"
    out = []
    for it in _items(body):
        segs = svc.cite(it, style)
        out.append({"text": svc.citation_text(segs), "html": svc.citation_html(segs)})
    return jsonify({"style": style, "citations": out})


def reading_list_text(items: List[Dict[str, Any]], style: str, title: str = "") -> str:
    ordered = svc.sort_for_style(items, style)
    lines = [title or "Reading list", f"{STYLE_NAMES[style]} style", ""]
    for n, it in enumerate(ordered, start=1):
        text = svc.citation_text(svc.cite(it, style))
        lines.append(f"[{n}] {text}" if style == "ieee" else text)
        if it.get("note"):
            lines.append(f"    Note: {it['note']}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def reading_list_docx(items: List[Dict[str, Any]], style: str, title: str = "") -> bytes:
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    sec = doc.sections[0]
    branding = svc.safe_branding()
    if branding.get("page_size") == "Letter":
        sec.page_width, sec.page_height = Cm(21.59), Cm(27.94)
    else:
        sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    for side in ("left_margin", "right_margin"):
        setattr(sec, side, Cm(2.2))
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    svc.add_letterhead(doc, branding)
    doc.add_heading(title or "Reading list", level=1)
    sub = doc.add_paragraph().add_run(f"{len(items)} source{'s' if len(items) != 1 else ''} · {STYLE_NAMES[style]} style")
    sub.font.size = Pt(9.5)
    sub.font.color.rgb = RGBColor(0x6B, 0x73, 0x85)
    for n, it in enumerate(svc.sort_for_style(items, style), start=1):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_after = Pt(8)
        if style == "ieee":
            pf.left_indent, pf.first_line_indent = Cm(1.0), Cm(-1.0)
            p.add_run(f"[{n}]\t")
        else:  # hanging indent, as APA, Harvard and MLA lists expect
            pf.left_indent, pf.first_line_indent = Cm(1.27), Cm(-1.27)
        for text, italic in svc.cite(it, style):
            r = p.add_run(text)
            r.italic = italic
        if it.get("note"):
            note = doc.add_paragraph()
            note.paragraph_format.left_indent = Cm(1.27)
            r = note.add_run(it["note"])
            r.font.size = Pt(9.5)
            r.font.color.rgb = RGBColor(0x6B, 0x73, 0x85)
    footer = str(branding.get("footer_text") or "").strip()
    if footer:
        sec.footer.paragraphs[0].text = footer
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@bp.route("/api/references/export", methods=["POST"])
@login_required
def export():
    body = request.get_json(silent=True) or {}
    items = _items(body)
    if not items:
        return jsonify({"error": "Add at least one source to the reading list first."}), 400
    style = body.get("style") if body.get("style") in svc.STYLES else "apa"
    title = svc.clean_query(body.get("title"), 160)
    slug = re.sub(r"[^a-z0-9]+", "-", (title or "reading-list").lower()).strip("-")[:60] or "reading-list"
    if body.get("format") == "txt":
        return Response(reading_list_text(items, style, title), mimetype="text/plain; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{slug}.txt"'})
    return Response(reading_list_docx(items, style, title), mimetype=DOCX_MIME,
                    headers={"Content-Disposition": f'attachment; filename="{slug}.docx"'})
