"""The teacher's own settings, and "My Work" saved on the server (private to each teacher)."""

from __future__ import annotations

import re
import secrets
from datetime import datetime, timezone

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from saas import account_payload, institution_programmes
from saas.branding import SLIDE_THEMES, WATERMARKS, college_branding, export_prefs, set_export_prefs, slide_theme
from saas.models import Department, WorkItem, db, utcnow
from saas.permissions import OWN_WORK, require_permission
from saas.security import audit
from saas.tenancy import own_work, scoped

bp = Blueprint("account", __name__)

WORK_TOOLS = {"ppt", "classpack", "platform", "cia", "evaluator", "batch", "feedback", "rubric", "references"}
MAX_STATE_BYTES = 4 * 1024 * 1024
MAX_ITEMS_PER_USER = 1000
PUBLIC_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


# ---------------------------------------------------------------- settings page

@bp.route("/setup", methods=["GET", "POST"])
@login_required
def settings():
    user = current_user._get_current_object()
    inst = user.institution
    departments = scoped(Department).order_by(Department.name).all() if inst else []
    programmes = institution_programmes(inst)
    errors = {}
    if request.method == "POST":
        name = (request.form.get("full_name") or "").strip()
        if len(name) < 2 or len(name) > 160:
            errors["full_name"] = "Please enter your full name."
        dept_raw = request.form.get("department_id") or ""
        dept = None
        if dept_raw:
            dept = next((d for d in departments if str(d.id) == dept_raw), None)
            if dept is None:
                errors["department_id"] = "Please choose a department from the list."
        default_prog = request.form.get("default_programme") or ""
        if default_prog and default_prog not in programmes:
            errors["default_programme"] = "Please choose a programme from the list."
        if not errors:
            user.full_name = name
            user.department_id = dept.id if dept else None
            prefs = dict(user.preferences or {})
            prefs["default_programme"] = default_prog or programmes[0]
            prefs["indian"] = request.form.get("indian") == "on"
            user.preferences = prefs
            if "page_size" in request.form:  # the Exports card (letterhead use, page size, slide theme…)
                set_export_prefs(user, request.form)
            audit("profile.updated", actor=user)
            db.session.commit()
            flash("Your settings are saved.", "success")
            return redirect(url_for("account.settings"))
    letterhead = college_branding(inst)
    themes = {k: dict(slide_theme(k, letterhead["color"]), label=v["label"]) for k, v in SLIDE_THEMES.items()}
    return render_template("setup.html", departments=departments, programmes=programmes, errors=errors,
                           account=account_payload(), user=user, institution=inst,
                           export=export_prefs(user), letterhead=letterhead, slide_themes=themes,
                           watermarks=[w for w in WATERMARKS if w and w != "FOR INTERNAL USE"])


@bp.route("/api/me")
@login_required
def me():
    return jsonify(account_payload())


# ---------------------------------------------------------------- My Work API

def _ts(ms) -> datetime | None:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).replace(tzinfo=None)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _clean_entry(entry: dict) -> tuple[dict | None, str | None]:
    if not isinstance(entry, dict):
        return None, "Invalid item."
    tool = str(entry.get("tool") or "")
    if tool not in WORK_TOOLS:
        return None, "Unknown tool."
    pid = str(entry.get("id") or "")
    if pid and not PUBLIC_ID_RE.match(pid):
        return None, "Invalid id."
    state = entry.get("state") or {}
    if not isinstance(state, dict):
        return None, "Invalid state."
    import json

    if len(json.dumps(state, ensure_ascii=False)) > MAX_STATE_BYTES:
        return None, "This item is too large to save."
    return {
        "id": pid or f"w{secrets.token_hex(8)}",
        "tool": tool,
        "title": str(entry.get("title") or "Untitled")[:200],
        "summary": str(entry.get("summary") or "")[:400],
        "state": state,
    }, None


def _upsert(clean: dict, created=None, updated=None) -> tuple[WorkItem, bool]:
    item = own_work().filter(WorkItem.public_id == clean["id"]).first()
    is_new = item is None
    if is_new:
        if own_work().count() >= MAX_ITEMS_PER_USER:
            oldest = own_work().order_by(WorkItem.updated_at.asc()).first()
            db.session.delete(oldest)
        item = WorkItem(user_id=current_user.id, institution_id=current_user.institution_id,
                        public_id=clean["id"], created_at=created or utcnow())
        db.session.add(item)
    item.tool = clean["tool"]
    item.title = clean["title"]
    item.summary = clean["summary"]
    item.state = clean["state"]
    item.updated_at = updated or utcnow()
    return item, is_new


@bp.route("/api/work", methods=["GET"])
@require_permission(OWN_WORK)
def work_list():
    items = own_work().order_by(WorkItem.updated_at.desc()).limit(MAX_ITEMS_PER_USER).all()
    return jsonify({"items": [i.to_dict(with_state=False) for i in items]})


@bp.route("/api/work/<public_id>", methods=["GET"])
@require_permission(OWN_WORK)
def work_get(public_id: str):
    item = own_work().filter(WorkItem.public_id == public_id).first()
    if item is None:
        return jsonify({"error": "Not found."}), 404
    return jsonify(item.to_dict())


@bp.route("/api/work", methods=["POST"])
@require_permission(OWN_WORK)
def work_save():
    clean, err = _clean_entry(request.get_json(silent=True) or {})
    if err:
        return jsonify({"error": err}), 400
    item, is_new = _upsert(clean)
    db.session.commit()
    return jsonify({"id": item.public_id, "created": is_new, "updatedAt": item.to_dict(False)["updatedAt"]})


@bp.route("/api/work/<public_id>", methods=["DELETE"])
@require_permission(OWN_WORK)
def work_delete(public_id: str):
    item = own_work().filter(WorkItem.public_id == public_id).first()
    if item is None:
        return jsonify({"error": "Not found."}), 404
    db.session.delete(item)
    db.session.commit()
    return jsonify({"ok": True})


@bp.route("/api/work/import", methods=["POST"])
@require_permission(OWN_WORK)
def work_import():
    """One-time move of items saved in this browser (before accounts existed) into the account."""
    data = request.get_json(silent=True) or {}
    entries = data.get("items") or []
    if not isinstance(entries, list) or len(entries) > 500:
        return jsonify({"error": "Invalid import."}), 400
    imported = 0
    for entry in entries:
        clean, err = _clean_entry(entry)
        if err:
            continue
        _upsert(clean, created=_ts(entry.get("createdAt")), updated=_ts(entry.get("updatedAt")))
        imported += 1
    audit("work.imported", actor=current_user, detail=f"{imported} items")
    db.session.commit()
    return jsonify({"imported": imported})
