"""Multi-college SaaS layer: database, accounts, roles, tenant isolation.

`init_saas(app)` is the only thing app.py needs to call. After it runs:
  * every page and /api/ endpoint requires a logged-in, verified, active user
    (except the login / register / reset pages and static files);
  * every state-changing request must carry the CSRF token;
  * the syllabus store and saved work are limited to the user's own college.
"""

from __future__ import annotations

import os
import secrets
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlparse

from flask import flash, g, jsonify, redirect, render_template, request, session, url_for
from flask_login import LoginManager, current_user, logout_user
from flask_migrate import Migrate
from sqlalchemy import event
from sqlalchemy.engine import Engine

from platform_core import rag_store
from saas.models import Institution, Programme, User, db
from saas.permissions import (MANAGE_COLLEGE, MANAGE_PLATFORM, MANAGE_TEACHERS, ROLES,
                              role_label)
from saas.security import csrf_ok, csrf_token

DEFAULT_PROGRAMMES = ["MBA", "BBA", "B.Com", "M.Com", "BCA", "MCA", "B.Sc", "B.Tech", "BA"]
TOOL_IDS = ["syllabus", "references", "classpack", "ppt", "platform", "cia", "evaluator", "feedback", "rubric", "simulator", "explorer"]

# Endpoints anyone may open without logging in.
PUBLIC_ENDPOINTS = {
    "static", "auth.login", "auth.register", "auth.verify_email", "auth.resend_verification",
    "auth.forgot_password", "auth.reset_password", "auth.check_code", "healthz",
    "auth.phone_register", "auth.phone_send", "auth.phone_resend", "auth.phone_verify", "auth.phone_restart",
    "auth.reset_phone_send", "auth.reset_phone_resend", "auth.reset_phone_verify",
}

login_manager = LoginManager()
migrate = Migrate()


@event.listens_for(Engine, "connect")
def _sqlite_foreign_keys(dbapi_connection, connection_record):  # pragma: no cover - driver hook
    if dbapi_connection.__class__.__module__.startswith("sqlite3"):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()


def _secret_key(app) -> str:
    key = os.getenv("SECRET_KEY", "").strip()
    if key:
        return key
    if os.getenv("APP_ENV", "development").lower() == "production":
        raise RuntimeError("SECRET_KEY must be set in production.")
    # Development: create one random key and keep it in instance/ (git-ignored).
    path = Path(app.instance_path) / "secret_key"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(secrets.token_hex(32))
        path.chmod(0o600)
    return path.read_text().strip()


def _database_url(app) -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if url.startswith("postgres://"):  # Heroku-style URLs
        url = "postgresql://" + url[len("postgres://"):]
    if url:
        return url
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    return "sqlite:///" + str(Path(app.instance_path) / "sterling.db")


def configure(app, test_config: dict | None = None) -> None:
    secure = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    app.config.update(
        SECRET_KEY=_secret_key(app) if not (test_config or {}).get("SECRET_KEY") else test_config["SECRET_KEY"],
        SQLALCHEMY_DATABASE_URI=_database_url(app),
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=secure,
        REMEMBER_COOKIE_HTTPONLY=True,
        REMEMBER_COOKIE_SAMESITE="Lax",
        REMEMBER_COOKIE_SECURE=secure,
        # "Keep me logged in": lasts until the user logs out. Browsers cap cookies at 400 days,
        # so the cookie is renewed on every visit and only lapses after 400 days unused.
        # Logging out, changing/resetting the password, or an admin switching the account off ends it.
        REMEMBER_COOKIE_DURATION=timedelta(days=400),
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
        APP_BASE_URL=os.getenv("APP_BASE_URL", "").rstrip("/"),
        TRUST_PROXY=os.getenv("TRUST_PROXY", "false").lower() == "true",
        SMTP_HOST=os.getenv("SMTP_HOST", ""),
        SMTP_PORT=os.getenv("SMTP_PORT", "587"),
        SMTP_USERNAME=os.getenv("SMTP_USERNAME", ""),
        SMTP_PASSWORD=os.getenv("SMTP_PASSWORD", ""),
        MAIL_FROM=os.getenv("MAIL_FROM", ""),
        MAIL_REPLY_TO=os.getenv("MAIL_REPLY_TO", ""),
        APP_ENV=os.getenv("APP_ENV", "development").lower(),
        TWILIO_ACCOUNT_SID=os.getenv("TWILIO_ACCOUNT_SID", ""),
        TWILIO_AUTH_TOKEN=os.getenv("TWILIO_AUTH_TOKEN", ""),
        TWILIO_VERIFY_SERVICE_SID=os.getenv("TWILIO_VERIFY_SERVICE_SID", ""),
        MAX_CONTENT_LENGTH=int(os.getenv("MAX_UPLOAD_MB", "40")) * 1024 * 1024,
    )
    if test_config:
        app.config.update(test_config)


def init_saas(app, test_config: dict | None = None) -> None:
    configure(app, test_config)
    db.init_app(app)
    migrate.init_app(app, db, render_as_batch=True, directory=str(Path(__file__).resolve().parent.parent / "migrations"))

    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to continue."
    login_manager.login_message_category = "info"
    login_manager.session_protection = "basic"

    @app.after_request
    def _renew_keep_me_logged_in(response):
        # Renew the "keep me logged in" cookie on each visit, but only for people who ticked it
        # (Flask-Login's own REFRESH_EACH_REQUEST would give everyone one). Registered after
        # init_app, so it runs before Flask-Login writes the cookie.
        name = app.config.get("REMEMBER_COOKIE_NAME", "remember_token")
        if (request.cookies.get(name) and "_remember" not in session and "_user_id" in session
                and current_user.is_authenticated):
            session["_remember"] = "set"
        return response

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            uid, version = user_id.split(":", 1)
            user = db.session.get(User, int(uid))
        except (ValueError, TypeError):
            return None
        if user is None or str(user.session_version) != version or not user.active:
            return None
        return user

    from saas.account import bp as account_bp
    from saas.admin import bp as admin_bp
    from saas.auth import bp as auth_bp
    from saas.cli import register_cli
    from saas.platform_admin import bp as platform_bp
    from saas.branding import bp as branding_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(account_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(platform_bp)
    app.register_blueprint(branding_bp)
    register_cli(app)

    app.add_url_rule("/healthz", "healthz", lambda: jsonify({"ok": True}))

    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["sterling_account"] = account_payload
    app.jinja_env.globals["role_label"] = role_label

    app.before_request(_gatekeeper)
    app.after_request(_security_headers)

    @app.errorhandler(401)
    def _unauth(_e):
        if _is_api():
            return jsonify({"error": "Please log in."}), 401
        return redirect(url_for("auth.login", next=_safe_next(request.full_path)))

    @app.errorhandler(403)
    def _forbidden(_e):
        if _is_api():
            return jsonify({"error": "You don't have permission to do that."}), 403
        return render_template("auth/message.html", title="Not allowed",
                               heading="You don't have access to this page",
                               message="This page is for a different role. If you think you need access, ask your college admin.",
                               action_url="/", action_text="Go to home"), 403

    @app.errorhandler(404)
    def _not_found(_e):
        if _is_api():
            return jsonify({"error": "Not found."}), 404
        return render_template("auth/message.html", title="Not found", heading="We couldn't find that page",
                               message="The link may be old or mistyped.", action_url="/", action_text="Go to home"), 404

    @app.errorhandler(413)
    def _too_big(_e):
        return jsonify({"error": "That file is too large."}), 413


def _is_api() -> bool:
    return request.path.startswith("/api/")


def _safe_next(target: str | None) -> str | None:
    if not target:
        return None
    target = target.rstrip("?")
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc or not target.startswith("/") or target.startswith("//") or "\\" in target:
        return None
    return target


def _gatekeeper():
    # Each request only ever sees its own college's syllabus documents.
    if current_user.is_authenticated:
        from saas.tenancy import tenant_key

        g._rag_token = rag_store.CURRENT_TENANT.set(tenant_key())
    else:
        g._rag_token = rag_store.CURRENT_TENANT.set(None)

    if request.method in ("POST", "PUT", "PATCH", "DELETE") and not csrf_ok():
        if _is_api() or request.is_json:
            return jsonify({"error": "Your session expired. Please refresh the page and try again."}), 400
        flash("Your session expired. Please try again.", "error")
        return redirect(request.full_path.rstrip("?"))

    if request.endpoint in PUBLIC_ENDPOINTS:
        return None

    if not current_user.is_authenticated:
        if _is_api():
            return jsonify({"error": "Please log in."}), 401
        nxt = _safe_next(request.full_path)
        return redirect(url_for("auth.login", next=nxt) if nxt and nxt != "/" else url_for("auth.login"))

    if current_user.institution_id is not None:
        inst = current_user.institution
        if inst is None or not inst.is_active:
            logout_user()
            if _is_api():
                return jsonify({"error": "Your college's account is paused. Please contact support."}), 403
            flash("Your college's account is paused. Please contact your college admin or STERLING IQ support.", "error")
            return redirect(url_for("auth.login"))
    return None


def _security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    if request.endpoint and request.endpoint.startswith(("auth.", "admin.", "platform_admin.", "account.")):
        resp.headers.setdefault("Cache-Control", "no-store")
    token = g.pop("_rag_token", None)
    if token is not None:
        rag_store.CURRENT_TENANT.reset(token)
    return resp


def institution_programmes(inst: Institution | None) -> list[str]:
    if inst is None:
        return list(DEFAULT_PROGRAMMES)
    names = [p.name for p in inst.programmes.order_by(Programme.name)]
    return names or list(DEFAULT_PROGRAMMES)


def account_payload() -> dict | None:
    from saas.branding import branding_payload
    """Everything the browser needs about the logged-in user and their college (no secrets)."""
    if not current_user.is_authenticated:
        return None
    u = current_user
    inst = u.institution
    settings = (inst.settings if inst else {}) or {}
    prefs = u.preferences or {}
    programmes = institution_programmes(inst)
    default_prog = prefs.get("default_programme") if prefs.get("default_programme") in programmes else programmes[0]
    return {
        "name": u.full_name,
        "firstName": u.first_name,
        "email": u.email or u.phone_display,
        "phone": u.phone_display,
        "role": u.role,
        "roleLabel": role_label(u.role),
        "college": inst.name if inst else "STERLING IQ (platform)",
        "department": u.department.name if u.department else settings.get("department_line", ""),
        "programmes": programmes,
        "defaultProgramme": default_prog,
        "indian": prefs.get("indian", settings.get("indian_default", True)) is not False,
        "hiddenTools": [t for t in settings.get("hidden_tools", []) if t in TOOL_IDS],
        "subjects": [{"name": s.name, "code": s.code, "programme": s.programme.name, "semester": s.semester} for s in u.subjects],
        "canManageCollege": u.has_permission(MANAGE_COLLEGE) or u.has_permission(MANAGE_TEACHERS),
        "isPlatformAdmin": u.has_permission(MANAGE_PLATFORM),
        "branding": branding_payload(u),
    }


__all__ = ["init_saas", "db", "account_payload", "ROLES"]
