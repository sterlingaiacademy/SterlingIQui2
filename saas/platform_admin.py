"""Super Admin console (your company's team): every college on the platform."""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user
from sqlalchemy import func

from saas import mailer
from saas.auth import external_url
from saas.models import AuditLog, Institution, User, WorkItem, db, new_join_code, slugify, utcnow
from saas.permissions import MANAGE_PLATFORM, require_permission
from saas.security import audit, issue_invitation, normalise_email, valid_email

bp = Blueprint("platform_admin", __name__, url_prefix="/platform-admin")


def _unique_slug(name: str) -> str:
    base = slugify(name)
    slug, n = base, 2
    while Institution.query.filter_by(slug=slug).first():
        slug, n = f"{base}-{n}", n + 1
    return slug


def _unique_code(name: str) -> str:
    code = new_join_code(name)
    while Institution.query.filter_by(join_code=code).first():
        code = new_join_code(name)
    return code


@bp.route("/")
@require_permission(MANAGE_PLATFORM)
def index():
    colleges = Institution.query.order_by(Institution.created_at.desc()).all()
    user_counts = dict(db.session.query(User.institution_id, func.count(User.id)).group_by(User.institution_id).all())
    admin_counts = dict(db.session.query(User.institution_id, func.count(User.id))
                        .filter(User.role == "college_admin", User.active.is_(True)).group_by(User.institution_id).all())
    work_counts = dict(db.session.query(WorkItem.institution_id, func.count(WorkItem.id)).group_by(WorkItem.institution_id).all())
    recent = AuditLog.query.filter(AuditLog.action.like("college.%") | AuditLog.action.like("platform.%")) \
        .order_by(AuditLog.created_at.desc()).limit(30).all()
    return render_template("admin/platform.html", colleges=colleges, user_counts=user_counts,
                           admin_counts=admin_counts, work_counts=work_counts, recent=recent,
                           new_link=session.pop("_invite_link", None), new_college=session.pop("_new_college", None))


@bp.route("/colleges", methods=["POST"])
@require_permission(MANAGE_PLATFORM)
def create_college():
    name = " ".join((request.form.get("name") or "").split())[:200]
    admin_email = normalise_email(request.form.get("admin_email"))
    domains = ",".join(d.strip().lower().lstrip("@") for d in (request.form.get("allowed_email_domains") or "").split(",") if d.strip())[:500]
    if len(name) < 3:
        flash("Please enter the college's full name.", "error")
        return redirect(url_for("platform_admin.index"))
    if not valid_email(admin_email):
        flash("Please enter a valid email for the college's admin.", "error")
        return redirect(url_for("platform_admin.index"))
    if User.query.filter_by(email=admin_email).first():
        flash("That admin email already has an account. Use a different email.", "error")
        return redirect(url_for("platform_admin.index"))
    inst = Institution(name=name, slug=_unique_slug(name), join_code=_unique_code(name), status="active",
                       allowed_email_domains=domains, settings={"hidden_tools": [], "indian_default": True})
    db.session.add(inst)
    db.session.flush()
    raw = issue_invitation(inst.id, admin_email, "college_admin", current_user.id)
    audit("college.created", actor=current_user, institution_id=inst.id, target=name, detail=admin_email)
    db.session.commit()
    link = external_url("auth.register", invite=raw)
    mailer.send_invitation(admin_email, name, "College admin", current_user.full_name, link)
    session["_invite_link"] = link
    session["_new_college"] = name
    flash(f"{name} is ready. We emailed {admin_email} an invitation to become its admin.", "success")
    return redirect(url_for("platform_admin.index"))


@bp.route("/colleges/<int:inst_id>/status", methods=["POST"])
@require_permission(MANAGE_PLATFORM)
def set_status(inst_id: int):
    inst = db.get_or_404(Institution, inst_id)
    activate = request.form.get("active") == "1"
    inst.status = "active" if activate else "suspended"
    audit("college.reactivated" if activate else "college.suspended", actor=current_user, institution_id=inst.id, target=inst.name)
    db.session.commit()
    flash(f"{inst.name} is now {'active' if activate else 'paused: its users cannot log in'}.", "success")
    return redirect(url_for("platform_admin.index"))


@bp.route("/colleges/<int:inst_id>/invite-admin", methods=["POST"])
@require_permission(MANAGE_PLATFORM)
def invite_admin(inst_id: int):
    inst = db.get_or_404(Institution, inst_id)
    email = normalise_email(request.form.get("email"))
    if not valid_email(email) or User.query.filter_by(email=email).first():
        flash("Please enter a valid email that doesn't already have an account.", "error")
        return redirect(url_for("platform_admin.index"))
    raw = issue_invitation(inst.id, email, "college_admin", current_user.id)
    audit("platform.admin_invited", actor=current_user, institution_id=inst.id, target=email)
    db.session.commit()
    link = external_url("auth.register", invite=raw)
    mailer.send_invitation(email, inst.name, "College admin", current_user.full_name, link)
    session["_invite_link"] = link
    session["_new_college"] = inst.name
    flash(f"Admin invitation for {inst.name} sent to {email}.", "success")
    return redirect(url_for("platform_admin.index"))


__all__ = ["bp", "utcnow"]
