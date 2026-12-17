"""College admin console: teachers, invitations, departments, programmes, subjects, settings.

Every object is loaded with `get_scoped_or_404`, so an admin can only ever touch
records of their own college, even by editing ids in the browser.
"""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user

from saas import TOOL_IDS, mailer
from saas.auth import external_url
from saas.branding import college_branding, normalise_logo, set_college_branding
from saas.models import (AuditLog, Department, Invitation, Programme, Subject, User, db,
                         new_join_code, utcnow)
from saas.permissions import (MANAGE_ACADEMICS, MANAGE_COLLEGE, MANAGE_TEACHERS, ROLES,
                              college_assignable_roles, require_permission, role_label)
from saas.security import audit, issue_invitation, normalise_email, valid_email
from saas.tenancy import get_scoped_or_404, scoped

bp = Blueprint("admin", __name__, url_prefix="/admin")

TOOL_NAMES = {
    "classpack": "Class Pack", "ppt": "Slides & Teaching Script", "platform": "Teaching Assistant",
    "cia": "Question Paper", "evaluator": "Mark Answer Sheets", "feedback": "Assignment Feedback",
    "simulator": "Business Simulator", "explorer": "Math in Business",
    "syllabus": "My Syllabus", "references": "References", "rubric": "Rubric Builder",
}


# Professional brand colours offered as swatches on the Letterhead card (plus a custom picker).
BRAND_SWATCHES = ["#1F4E9A", "#1F3A68", "#0B4F3F", "#0E7C66", "#5B1A2A", "#A3324B", "#33236B", "#1F2328"]


def _back(tab: str):
    return redirect(url_for("admin.index", tab=tab))


def _clean_name(value: str, max_len: int = 160) -> str:
    return " ".join((value or "").split())[:max_len]


@bp.route("/")
@require_permission(MANAGE_TEACHERS)
def index():
    inst = current_user.institution
    tab = request.args.get("tab", "teachers")
    if tab not in {"teachers", "academics", "settings", "activity"}:
        tab = "teachers"
    users = scoped(User).order_by(User.role.desc(), User.full_name).all()
    invites = (scoped(Invitation).filter(Invitation.accepted_at.is_(None), Invitation.revoked_at.is_(None),
                                         Invitation.expires_at > utcnow()).order_by(Invitation.created_at.desc()).all())
    departments = scoped(Department).order_by(Department.name).all()
    programmes = scoped(Programme).order_by(Programme.name).all()
    subjects = scoped(Subject).join(Programme).order_by(Programme.name, Subject.semester, Subject.name).all()
    activity = scoped(AuditLog).order_by(AuditLog.created_at.desc()).limit(150).all() if tab == "activity" else []
    new_link = session.pop("_invite_link", None)  # shown once, never put in a URL
    return render_template(
        "admin/college.html", tab=tab, inst=inst, users=users, invites=invites, departments=departments,
        programmes=programmes, subjects=subjects, activity=activity, roles=college_assignable_roles(),
        role_label=role_label, tool_names=TOOL_NAMES, tool_ids=TOOL_IDS,
        hidden_tools=set((inst.settings or {}).get("hidden_tools", [])),
        indian_default=(inst.settings or {}).get("indian_default", True) is not False,
        register_url=external_url("auth.register", code=inst.join_code), new_link=new_link,
        teacher_count=sum(1 for u in users if u.active),
        branding=college_branding(inst), brand_swatches=BRAND_SWATCHES,
    )


# ---------------------------------------------------------------- teachers & invitations

@bp.route("/invite", methods=["POST"])
@require_permission(MANAGE_TEACHERS)
def invite():
    email = normalise_email(request.form.get("email"))
    role = request.form.get("role") or "teacher"
    if role not in dict(college_assignable_roles()):
        role = "teacher"
    if not valid_email(email):
        flash("Please enter a valid email address.", "error")
        return _back("teachers")
    existing = User.query.filter_by(email=email).first()
    if existing:
        msg = "That person already has an account in your college." if existing.institution_id == current_user.institution_id \
            else "That email already has a STERLING IQ account with another institution. Ask them to use a different email."
        flash(msg, "error")
        return _back("teachers")
    raw = issue_invitation(current_user.institution_id, email, role, current_user.id)
    audit("invite.created", actor=current_user, target=email, detail=role_label(role))
    db.session.commit()
    link = external_url("auth.register", invite=raw)
    mailer.send_invitation(email, current_user.institution.name, role_label(role), current_user.full_name, link)
    flash(f"Invitation sent to {email}. You can also copy the link below and send it yourself.", "success")
    session["_invite_link"] = link
    return _back("teachers")


@bp.route("/invites/<int:invite_id>/revoke", methods=["POST"])
@require_permission(MANAGE_TEACHERS)
def revoke_invite(invite_id: int):
    inv = get_scoped_or_404(Invitation, invite_id)
    inv.revoked_at = utcnow()
    audit("invite.revoked", actor=current_user, target=inv.email)
    db.session.commit()
    flash(f"Invitation for {inv.email} cancelled.", "success")
    return _back("teachers")


def _active_admins() -> int:
    return scoped(User).filter(User.role == "college_admin", User.active.is_(True)).count()


@bp.route("/users/<int:user_id>/role", methods=["POST"])
@require_permission(MANAGE_TEACHERS)
def change_role(user_id: int):
    user = get_scoped_or_404(User, user_id)
    role = request.form.get("role") or ""
    if role not in dict(college_assignable_roles()):
        flash("Please choose a valid role.", "error")
        return _back("teachers")
    if user.role == "college_admin" and role != "college_admin" and _active_admins() <= 1:
        flash("Your college needs at least one admin. Make someone else an admin first.", "error")
        return _back("teachers")
    if user.role != role:
        old = user.role
        user.role = role
        user.session_version += 1  # new permissions take effect on their next page
        audit("user.role_changed", actor=current_user, target=user.login_id, detail=f"{role_label(old)} → {role_label(role)}")
        db.session.commit()
        flash(f"{user.full_name} is now a {role_label(role).lower()}.", "success")
    return _back("teachers")


@bp.route("/users/<int:user_id>/status", methods=["POST"])
@require_permission(MANAGE_TEACHERS)
def change_status(user_id: int):
    user = get_scoped_or_404(User, user_id)
    activate = request.form.get("active") == "1"
    if not activate and user.id == current_user.id:
        flash("You can't switch off your own account.", "error")
        return _back("teachers")
    if not activate and user.role == "college_admin" and _active_admins() <= 1:
        flash("Your college needs at least one active admin.", "error")
        return _back("teachers")
    user.active = activate
    user.session_version += 1  # signs them out immediately when switched off
    audit("user.activated" if activate else "user.deactivated", actor=current_user, target=user.login_id)
    db.session.commit()
    flash(f"{user.full_name} can {'now' if activate else 'no longer'} log in.", "success")
    return _back("teachers")


@bp.route("/users/<int:user_id>/verify", methods=["POST"])
@require_permission(MANAGE_TEACHERS)
def mark_verified(user_id: int):
    """For teachers who can't receive the confirmation email (e.g. strict college mail filters)."""
    user = get_scoped_or_404(User, user_id)
    if not user.email_verified:
        user.email_verified_at = utcnow()
        audit("user.verified_by_admin", actor=current_user, target=user.login_id)
        db.session.commit()
        flash(f"{user.full_name} can now log in.", "success")
    return _back("teachers")


# ---------------------------------------------------------------- college settings

@bp.route("/join-code", methods=["POST"])
@require_permission(MANAGE_COLLEGE)
def rotate_code():
    inst = current_user.institution
    inst.join_code = new_join_code(inst.name)
    audit("college.join_code_changed", actor=current_user)
    db.session.commit()
    flash(f"New join code: {inst.join_code}. The old code no longer works.", "success")
    return _back("teachers")


@bp.route("/settings", methods=["POST"])
@require_permission(MANAGE_COLLEGE)
def save_settings():
    inst = current_user.institution
    name = _clean_name(request.form.get("name"), 200)
    if len(name) < 3:
        flash("Please enter your college's full name.", "error")
        return _back("settings")
    domains = []
    for d in (request.form.get("allowed_email_domains") or "").replace(";", ",").replace(" ", ",").split(","):
        d = d.strip().lower().lstrip("@")
        if d and "." in d and len(d) <= 100 and all(c.isalnum() or c in ".-" for c in d):
            domains.append(d)
    hidden = [t for t in TOOL_IDS if request.form.get(f"tool_{t}") != "on"]
    if len(hidden) == len(TOOL_IDS):
        flash("Please keep at least one tool switched on.", "error")
        return _back("settings")
    inst.name = name
    inst.allowed_email_domains = ",".join(dict.fromkeys(domains))[:500]
    settings = dict(inst.settings or {})
    settings["hidden_tools"] = hidden
    settings["indian_default"] = request.form.get("indian_default") == "on"
    settings["department_line"] = _clean_name(request.form.get("department_line"), 160)
    inst.settings = settings
    audit("college.settings_changed", actor=current_user)
    db.session.commit()
    flash("College settings saved.", "success")
    return _back("settings")


@bp.route("/branding", methods=["POST"])
@require_permission(MANAGE_COLLEGE)
def save_branding():
    """College letterhead: logo, the line under the name and the brand colour (own college only)."""
    inst = current_user.institution
    if inst is None:
        flash("Only a college admin can set a college letterhead.", "error")
        return _back("settings")
    remove = request.form.get("remove_logo") == "1"
    logo_png = None
    upload = request.files.get("logo")
    if upload and upload.filename and not remove:
        try:
            logo_png = normalise_logo(upload.read())
        except ValueError as exc:
            flash(str(exc), "error")
            return _back("settings")
    color = request.form.get("color")
    set_college_branding(
        inst,
        letterhead_line=request.form.get("letterhead_line") if "letterhead_line" in request.form else None,
        color=color if color else None,
        logo_png=logo_png,
        remove_logo=remove,
    )
    audit("college.letterhead_changed", actor=current_user,
          detail="logo removed" if remove else "new logo" if logo_png else "name line and colour")
    db.session.commit()
    flash("Logo removed. Files now show the college name only." if remove
          else "Letterhead saved. Every teacher's PDFs, Word files and slides will use it.", "success")
    return _back("settings")


# ---------------------------------------------------------------- departments / programmes / subjects

@bp.route("/departments", methods=["POST"])
@require_permission(MANAGE_ACADEMICS)
def add_department():
    name = _clean_name(request.form.get("name"))
    if len(name) < 2:
        flash("Please enter a department name.", "error")
    elif scoped(Department).filter(db.func.lower(Department.name) == name.lower()).first():
        flash("That department already exists.", "error")
    else:
        db.session.add(Department(institution_id=current_user.institution_id, name=name))
        audit("department.added", actor=current_user, target=name)
        db.session.commit()
        flash(f"Added {name}.", "success")
    return _back("academics")


@bp.route("/departments/<int:dept_id>/delete", methods=["POST"])
@require_permission(MANAGE_ACADEMICS)
def delete_department(dept_id: int):
    dept = get_scoped_or_404(Department, dept_id)
    db.session.delete(dept)
    audit("department.deleted", actor=current_user, target=dept.name)
    db.session.commit()
    flash(f"Removed {dept.name}. Teachers and programmes in it were kept.", "success")
    return _back("academics")


@bp.route("/programmes", methods=["POST"])
@require_permission(MANAGE_ACADEMICS)
def add_programme():
    name = _clean_name(request.form.get("name"))
    level = _clean_name(request.form.get("level"), 40)
    dept_id = request.form.get("department_id") or ""
    dept = get_scoped_or_404(Department, int(dept_id)) if dept_id.isdigit() else None
    if len(name) < 2:
        flash("Please enter a programme name, e.g. MBA or B.Com.", "error")
    elif scoped(Programme).filter(db.func.lower(Programme.name) == name.lower()).first():
        flash("That programme already exists.", "error")
    else:
        db.session.add(Programme(institution_id=current_user.institution_id, name=name, level=level,
                                 department_id=dept.id if dept else None))
        audit("programme.added", actor=current_user, target=name)
        db.session.commit()
        flash(f"Added {name}. It now appears in every tool's programme list.", "success")
    return _back("academics")


@bp.route("/programmes/<int:prog_id>/delete", methods=["POST"])
@require_permission(MANAGE_ACADEMICS)
def delete_programme(prog_id: int):
    prog = get_scoped_or_404(Programme, prog_id)
    db.session.delete(prog)
    audit("programme.deleted", actor=current_user, target=prog.name)
    db.session.commit()
    flash(f"Removed {prog.name} and its subjects.", "success")
    return _back("academics")


@bp.route("/subjects", methods=["POST"])
@require_permission(MANAGE_ACADEMICS)
def add_subject():
    name = _clean_name(request.form.get("name"), 200)
    prog_id = request.form.get("programme_id") or ""
    if not prog_id.isdigit():
        flash("Please choose a programme for the subject.", "error")
        return _back("academics")
    prog = get_scoped_or_404(Programme, int(prog_id))
    if len(name) < 2:
        flash("Please enter a subject name.", "error")
        return _back("academics")
    subject = Subject(institution_id=current_user.institution_id, programme_id=prog.id, name=name,
                      code=_clean_name(request.form.get("code"), 40), semester=_clean_name(request.form.get("semester"), 20))
    teacher_ids = [int(t) for t in request.form.getlist("teacher_ids") if t.isdigit()]
    if teacher_ids:
        subject.teachers = scoped(User).filter(User.id.in_(teacher_ids)).all()
    db.session.add(subject)
    audit("subject.added", actor=current_user, target=f"{prog.name}: {name}")
    db.session.commit()
    flash(f"Added {name} to {prog.name}.", "success")
    return _back("academics")


@bp.route("/subjects/<int:subject_id>/teachers", methods=["POST"])
@require_permission(MANAGE_ACADEMICS)
def set_subject_teachers(subject_id: int):
    subject = get_scoped_or_404(Subject, subject_id)
    teacher_ids = [int(t) for t in request.form.getlist("teacher_ids") if t.isdigit()]
    subject.teachers = scoped(User).filter(User.id.in_(teacher_ids)).all() if teacher_ids else []
    audit("subject.teachers_changed", actor=current_user, target=subject.name)
    db.session.commit()
    flash(f"Updated who teaches {subject.name}.", "success")
    return _back("academics")


@bp.route("/subjects/<int:subject_id>/delete", methods=["POST"])
@require_permission(MANAGE_ACADEMICS)
def delete_subject(subject_id: int):
    subject = get_scoped_or_404(Subject, subject_id)
    db.session.delete(subject)
    audit("subject.deleted", actor=current_user, target=subject.name)
    db.session.commit()
    flash(f"Removed {subject.name}.", "success")
    return _back("academics")


__all__ = ["bp", "ROLES"]
