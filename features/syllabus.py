"""My Syllabus (page + API). See features/__init__.py.

A teacher adds a syllabus once (upload or paste); it is read into units, topics and course outcomes
(features/syllabus_parse.py), saved in the `syllabi` table, and reused by every tool.

Visibility: a syllabus is private to its owner unless `shared`, in which case everyone in the SAME
college can see it (read-only; they can "Make my copy"). Only the owner can edit, share, delete or tick
coverage. Every query is scoped to current_user.institution_id; another college's syllabus is a 404.

Endpoints (JSON, login required by the app's gatekeeper):
  GET    /api/syllabi                      shared contract for the ask bar (mine + shared in my college)
  GET    /api/syllabi/library              the page's list: full syllabi incl. coverage and owner
  POST   /api/syllabi/read                 file (multipart "file") or {"text"} -> preview, not saved
  POST   /api/syllabi                      create
  GET    /api/syllabi/<id>                 one syllabus
  PUT    /api/syllabi/<id>                 update (owner)
  DELETE /api/syllabi/<id>                 delete (owner)
  POST   /api/syllabi/<id>/share           {"shared": bool} (owner)
  POST   /api/syllabi/<id>/copy            my own editable copy of a visible syllabus
  POST   /api/syllabi/<id>/coverage        {"unit", "topic", "taught": bool, "date"} (owner)
  POST   /api/syllabi/<id>/plan            plan settings -> semester plan (settings saved for the owner)
  POST   /api/syllabi/<id>/plan/export     plan settings + {"format": "docx"|"xlsx"} -> file
"""

from __future__ import annotations

import io
import re
from datetime import date, timezone

from flask import Blueprint, jsonify, render_template, request, send_file
from flask_login import current_user
from sqlalchemy import or_

from features import syllabus_parse as sp
from saas.models import Syllabus, db, utcnow

bp = Blueprint("syllabus", __name__)

MAX_JSON_BYTES = 600_000          # a syllabus is ~20 KB; the kept source text can add up to ~360 KB
MAX_UPLOAD_BYTES = 12 * 1024 * 1024
MAX_SYLLABI_PER_TEACHER = 200
ALLOWED_EXT = (".pdf", ".docx", ".txt", ".md", ".text")


# ---------------------------------------------------------------- helpers

def _err(msg: str, status: int = 400):
    return jsonify({"error": msg}), status


def _college_filter():
    iid = current_user.institution_id
    return Syllabus.institution_id.is_(None) if iid is None else Syllabus.institution_id == iid


def _visible():
    """Mine, plus syllabi shared inside my college. Never another college's."""
    return Syllabus.query.filter(_college_filter(), or_(Syllabus.owner_id == current_user.id, Syllabus.shared.is_(True)))


def _get_visible(sid: int) -> Syllabus | None:
    return _visible().filter(Syllabus.id == sid).first()


def _json_body():
    if request.content_length and request.content_length > MAX_JSON_BYTES:
        return None, _err("That's too much text to save at once. Please shorten it.", 413)
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return None, _err("Please send the details as JSON.")
    return body, None


def _owner_only(s: Syllabus):
    if s.owner_id != current_user.id:
        return _err("Only the teacher who added this syllabus can change it. Make your own copy to edit it.", 403)
    return None


def _ms(dt) -> int:
    return int(dt.replace(tzinfo=timezone.utc).timestamp() * 1000) if dt else 0


def _contract(s: Syllabus) -> dict:
    """Exactly the shape fixed in the shared contract for GET /api/syllabi."""
    d = s.data or {}
    return {
        "id": s.id, "subject": s.subject, "code": s.code or "", "programme": s.programme or "",
        "semester": s.semester or "", "shared": bool(s.shared), "mine": s.owner_id == current_user.id,
        "outcomes": [{"code": o.get("code", ""), "text": o.get("text", "")} for o in d.get("outcomes") or []],
        "units": [{"number": u.get("number", ""), "title": u.get("title", ""), "hours": u.get("hours"),
                   "topics": list(u.get("topics") or [])} for u in d.get("units") or []],
    }


def _full(s: Syllabus) -> dict:
    d = s.data or {}
    out = _contract(s)
    coverage = {k: v for k, v in (d.get("coverage") or {}).items()} if s.owner_id == current_user.id else {}
    total = sum(len(u.get("topics") or []) for u in d.get("units") or [])
    out.update({
        "textbooks": list(d.get("textbooks") or []),
        "references": list(d.get("references") or []),
        "coverage": coverage,
        "covered": len(coverage),
        "topicCount": total,
        "planSettings": d.get("plan_settings") if s.owner_id == current_user.id else None,
        "ownerName": (s.owner.full_name if s.owner else "") if s.owner_id != current_user.id else "",
        "updatedAt": _ms(s.updated_at),
    })
    return out


def _remap_coverage(old: dict, new_units: list) -> dict:
    """Keep ticks when a teacher edits units: match by (unit position, topic text), then by topic text."""
    old_units = (old or {}).get("units") or []
    cov = (old or {}).get("coverage") or {}
    by_pos, by_text = {}, {}
    for key, when in cov.items():
        try:
            ui, ti = (int(x) for x in key.split(":"))
            topic = old_units[ui]["topics"][ti]
        except (ValueError, IndexError, KeyError, TypeError):
            continue
        by_pos[(ui, topic.lower())] = when
        by_text.setdefault(topic.lower(), when)
    out = {}
    for ui, u in enumerate(new_units):
        for ti, t in enumerate(u.get("topics") or []):
            when = by_pos.get((ui, t.lower())) or by_text.get(t.lower())
            if when:
                out[f"{ui}:{ti}"] = when
    return out


def _apply_payload(s: Syllabus, body: dict) -> str | None:
    """Validate and copy editable fields onto `s`. Returns an error message or None."""
    clean = sp.clean_syllabus(body)
    if not clean["subject"]:
        return "Please give the subject a name."
    if not clean["units"]:
        return "Please add at least one unit."
    old = dict(s.data or {})
    s.subject, s.code, s.programme, s.semester = clean["subject"], clean["code"], clean["programme"], clean["semester"]
    data = {k: clean[k] for k in ("outcomes", "units", "textbooks", "references")}
    data["coverage"] = _remap_coverage(old, clean["units"]) if old else {}
    if old.get("plan_settings"):
        data["plan_settings"] = old["plan_settings"]
    s.data = data
    if "rawText" in body and isinstance(body["rawText"], str):
        s.raw_text = body["rawText"][:sp.MAX_TEXT_CHARS]
    return None


# ---------------------------------------------------------------- page

@bp.route("/syllabus")
def page():
    return render_template("syllabus.html")


# ---------------------------------------------------------------- list

@bp.get("/api/syllabi")
def list_contract():
    rows = _visible().order_by(Syllabus.updated_at.desc()).all()
    # mine first, then colleagues' shared ones
    rows.sort(key=lambda s: s.owner_id != current_user.id)
    return jsonify({"syllabi": [_contract(s) for s in rows]})


@bp.get("/api/syllabi/library")
def library():
    rows = _visible().order_by(Syllabus.updated_at.desc()).all()
    rows.sort(key=lambda s: s.owner_id != current_user.id)
    return jsonify({"syllabi": [_full(s) for s in rows]})


# ---------------------------------------------------------------- read (preview)

@bp.post("/api/syllabi/read")
def read():
    text = ""
    if request.files.get("file"):
        f = request.files["file"]
        name = (f.filename or "").lower()
        content = f.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            return _err("That file is too large. Please use a file under 12 MB.", 413)
        if not content:
            return _err("That file is empty.")
        if name and not name.endswith(ALLOWED_EXT + (".doc",)):
            return _err("Please upload a PDF, Word (.docx) or text file.")
        try:
            text = sp.extract_upload_text(name, content)
        except ValueError as exc:
            return _err(str(exc))
        pasted = (request.form.get("text") or "").strip()
        if pasted:
            text = f"{text}\n\n{pasted}"
    else:
        if request.content_length and request.content_length > sp.MAX_TEXT_CHARS * 2:
            return _err("That's a lot of text. Please paste just the syllabus part.", 413)
        body = request.get_json(silent=True) or {}
        text = str(body.get("text") or request.form.get("text") or "")
    text = text.strip()
    if len(text) < 20:
        return _err("Please add a syllabus file or paste its text first.")
    if len(text) > sp.MAX_TEXT_CHARS:
        text = text[:sp.MAX_TEXT_CHARS]

    syl, read_by, ai_status = sp.read_syllabus(text)
    out = {"syllabus": syl, "readBy": read_by, "rawText": text[:sp.MAX_TEXT_CHARS]}
    if ai_status:
        out["aiStatus"] = ai_status
    if not syl["units"]:
        out["notice"] = "We couldn't find the units. Add them below, or paste the text with headings like \"Unit 1\"."
    elif read_by == "basic":
        out["notice"] = "Read without AI. Please check the units."
    return jsonify(out)


# ---------------------------------------------------------------- create / read / update / delete

@bp.post("/api/syllabi")
def create():
    body, bad = _json_body()
    if bad:
        return bad
    count = Syllabus.query.filter(_college_filter(), Syllabus.owner_id == current_user.id).count()
    if count >= MAX_SYLLABI_PER_TEACHER:
        return _err("You have a lot of syllabi saved. Please delete some old ones first.")
    s = Syllabus(institution_id=current_user.institution_id, owner_id=current_user.id, subject="", data={},
                 shared=bool(body.get("shared")))
    msg = _apply_payload(s, body)
    if msg:
        return _err(msg)
    db.session.add(s)
    db.session.commit()
    return jsonify({"syllabus": _full(s)}), 201


@bp.get("/api/syllabi/<int:sid>")
def get_one(sid: int):
    s = _get_visible(sid)
    if s is None:
        return _err("Not found.", 404)
    return jsonify({"syllabus": _full(s)})


@bp.put("/api/syllabi/<int:sid>")
def update(sid: int):
    s = _get_visible(sid)
    if s is None:
        return _err("Not found.", 404)
    denied = _owner_only(s)
    if denied:
        return denied
    body, bad = _json_body()
    if bad:
        return bad
    msg = _apply_payload(s, body)
    if msg:
        return _err(msg)
    if "shared" in body:
        s.shared = bool(body["shared"])
    s.updated_at = utcnow()
    db.session.commit()
    return jsonify({"syllabus": _full(s)})


@bp.delete("/api/syllabi/<int:sid>")
def delete(sid: int):
    s = _get_visible(sid)
    if s is None:
        return _err("Not found.", 404)
    denied = _owner_only(s)
    if denied:
        return denied
    db.session.delete(s)
    db.session.commit()
    return jsonify({"ok": True})


@bp.post("/api/syllabi/<int:sid>/share")
def share(sid: int):
    s = _get_visible(sid)
    if s is None:
        return _err("Not found.", 404)
    denied = _owner_only(s)
    if denied:
        return denied
    body, bad = _json_body()
    if bad:
        return bad
    s.shared = bool(body.get("shared"))
    db.session.commit()
    return jsonify({"syllabus": _full(s)})


@bp.post("/api/syllabi/<int:sid>/copy")
def copy(sid: int):
    s = _get_visible(sid)
    if s is None:
        return _err("Not found.", 404)
    count = Syllabus.query.filter(_college_filter(), Syllabus.owner_id == current_user.id).count()
    if count >= MAX_SYLLABI_PER_TEACHER:
        return _err("You have a lot of syllabi saved. Please delete some old ones first.")
    d = s.data or {}
    new = Syllabus(institution_id=current_user.institution_id, owner_id=current_user.id, subject=s.subject,
                   code=s.code, programme=s.programme, semester=s.semester, shared=False, raw_text=s.raw_text or "",
                   data={k: d.get(k) or [] for k in ("outcomes", "units", "textbooks", "references")} | {"coverage": {}})
    db.session.add(new)
    db.session.commit()
    return jsonify({"syllabus": _full(new)}), 201


# ---------------------------------------------------------------- coverage

@bp.post("/api/syllabi/<int:sid>/coverage")
def coverage(sid: int):
    s = _get_visible(sid)
    if s is None:
        return _err("Not found.", 404)
    denied = _owner_only(s)
    if denied:
        return denied
    body, bad = _json_body()
    if bad:
        return bad
    data = dict(s.data or {})
    units = data.get("units") or []
    try:
        ui, ti = int(body.get("unit")), int(body.get("topic"))
        if ui < 0 or ti < 0:
            raise IndexError
        units[ui]["topics"][ti]  # noqa: B018 - existence check
    except (TypeError, ValueError, IndexError, KeyError):
        return _err("That topic isn't in this syllabus any more. Please refresh.")
    cov = dict(data.get("coverage") or {})
    key = f"{ui}:{ti}"
    if body.get("taught", True):
        when = sp.parse_iso(body.get("date")) or date.today()
        cov[key] = when.isoformat()
    else:
        cov.pop(key, None)
    data["coverage"] = cov
    s.data = data
    db.session.commit()
    return jsonify({"coverage": cov, "covered": len(cov),
                    "topicCount": sum(len(u.get("topics") or []) for u in units)})


# ---------------------------------------------------------------- semester plan

def _plan_for(s: Syllabus, body: dict) -> dict:
    data = s.data or {}
    cov = (data.get("coverage") or {}) if s.owner_id == current_user.id else {}
    return sp.build_plan(data, body, cov)


@bp.post("/api/syllabi/<int:sid>/plan")
def plan(sid: int):
    s = _get_visible(sid)
    if s is None:
        return _err("Not found.", 404)
    body, bad = _json_body()
    if bad:
        return bad
    result = _plan_for(s, body)
    if s.owner_id == current_user.id:
        data = dict(s.data or {})
        data["plan_settings"] = result["settings"]
        s.data = data
        db.session.commit()
    return jsonify({"plan": result})


def _safe_filename(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", s or "syllabus").strip("-")[:60] or "syllabus"


@bp.post("/api/syllabi/<int:sid>/plan/export")
def plan_export(sid: int):
    s = _get_visible(sid)
    if s is None:
        return _err("Not found.", 404)
    body, bad = _json_body()
    if bad:
        return bad
    fmt = str(body.get("format") or "docx").lower()
    if fmt not in ("docx", "xlsx"):
        return _err("Choose Word or Excel.")
    result = _plan_for(s, body)
    if not result["sessions"]:
        return _err("Add units to this syllabus first.")
    college = ""
    try:
        from saas.branding import export_branding
        b = export_branding()
        college = b.get("college") or ""
    except Exception:  # branding is optional decoration on the export
        college = current_user.institution.name if current_user.institution else ""
    info = {"subject": s.subject, "code": s.code, "programme": s.programme, "semester": s.semester}
    name = f"Teaching-plan-{_safe_filename(s.subject)}"
    if fmt == "docx":
        blob = sp.plan_docx(info, result, college)
        mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        blob = sp.plan_xlsx(info, result, college)
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return send_file(io.BytesIO(blob), mimetype=mime, as_attachment=True, download_name=f"{name}.{fmt}")
