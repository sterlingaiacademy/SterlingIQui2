"""Login, registration (email or phone), email verification, password reset, logout.

Sign up
  Email: name, email, password + confirm  -> confirmation link by email -> can log in.
  Phone: name, mobile -> SMS code (Twilio Verify) -> code + password + confirm -> logged in.
  Both need the college: a join code (or a sign-up link that already contains it),
  or a personal invitation link (email only).
Log in
  Email + password, or phone + password. No code is asked for at login.
Forgot password
  Email: reset link.  Phone: SMS code, then a new password.
"""

from __future__ import annotations

import time

from flask import (Blueprint, current_app, flash, jsonify, redirect, render_template, request,
                   session, url_for)
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

from saas import mailer, phone as phones, sms
from saas.models import Institution, User, db, utcnow
from saas.permissions import MANAGE_PLATFORM, role_label
from saas.security import (audit, client_ip, find_auth_token, find_invitation, issue_auth_token,
                           normalise_email, password_problem, rate_limited, valid_email)

bp = Blueprint("auth", __name__)

# Used so a login for an unknown account takes as long as one for a real account.
_DUMMY_HASH = generate_password_hash("not-a-real-password-0")

OTP_TTL = 10 * 60          # Twilio Verify codes last 10 minutes
RESEND_AFTER = 30          # seconds before "Send again" works
MAX_CODE_TRIES = 5         # wrong codes per sent code


def external_url(endpoint: str, **values) -> str:
    base = current_app.config.get("APP_BASE_URL")
    if base:
        return base + url_for(endpoint, **values)
    return url_for(endpoint, _external=True, **values)


def home_for(user) -> str:
    return url_for("platform_admin.index") if user.has_permission(MANAGE_PLATFORM) else "/"


def _end_session() -> None:
    """Log out and forget everything, including the 'keep me logged in' cookie."""
    logout_user()
    session.clear()
    session["_remember"] = "clear"  # logout_user sets this, but session.clear() wipes it


def _start_session(user, remember: bool) -> None:
    # New session on login (prevents session fixation); keep nothing from before.
    session.clear()
    login_user(user, remember=remember)
    session.permanent = True
    user.last_login_at = utcnow()


def _safe_next() -> str | None:
    from saas import _safe_next as check

    return check(request.values.get("next"))


def _normalise_code(code: str) -> str:
    return "".join(ch for ch in (code or "").upper() if ch.isalnum() or ch == "-").strip("-")


def find_institution_by_code(code: str) -> Institution | None:
    norm = _normalise_code(code)
    if not norm:
        return None
    inst = Institution.query.filter(db.func.upper(Institution.join_code) == norm).first()
    if inst is None and "-" not in norm and len(norm) > 6:  # typed without the dash
        inst = Institution.query.filter(db.func.replace(db.func.upper(Institution.join_code), "-", "") == norm).first()
    return inst


def _password_errors(password: str, confirm: str, email: str = "", name: str = "") -> str | None:
    problem = password_problem(password, email, name)
    if problem:
        return problem
    if password != confirm:
        return "The two passwords don't match. Please type the same password in both boxes."
    return None


def _channels() -> dict:
    # "phone" = SMS codes available. Without Twilio, mobile sign-up is number + password only.
    return {"email": True, "phone": sms.configured(), "email_confirm": mailer.confirms_email()}


# ---------------------------------------------------------------- login / logout

@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(_safe_next() or home_for(current_user))

    method = "phone" if request.values.get("method") == "phone" else "email"
    form = {"email": "", "country": phones.allowed_codes()[0], "phone": ""}
    error = None
    unverified_email = None
    if request.method == "POST":
        password = request.form.get("password") or ""
        remember = request.form.get("remember") == "on"
        user = None
        ident = ""
        if method == "phone":
            form["country"] = request.form.get("country") or form["country"]
            form["phone"] = (request.form.get("phone") or "").strip()
            ident, problem = phones.normalise(form["country"], form["phone"])
            if problem:
                error = problem
        else:
            form["email"] = ident = normalise_email(request.form.get("email"))
            if not ident:
                error = "Please enter your email address."
        if error:
            pass
        elif rate_limited(f"login-ip:{client_ip()}", 30, 900) or rate_limited(f"login-id:{ident}", 8, 900):
            error = "Too many attempts. Please wait 15 minutes and try again, or reset your password."
        elif not error and not password:
            error = "Please enter your password."
        elif not error:
            user = User.query.filter((User.phone == ident) if method == "phone" else (User.email == ident)).first()
            ok = user.check_password(password) if user else check_password_hash(_DUMMY_HASH, password)
            if not user or not ok:
                what = "mobile number" if method == "phone" else "email"
                error = f"That {what} and password don't match. Please check and try again."
                if user:
                    audit("login.failed", actor=user, target=ident)
                    db.session.commit()
                user = None
            elif not user.active:
                error = "This account has been switched off. Please contact your college admin."
            elif user.institution_id is not None and (user.institution is None or not user.institution.is_active):
                error = "Your college's account is paused. Please contact your college admin or STERLING IQ support."
            elif user.email and not user.is_verified and mailer.confirms_email():
                unverified_email = user.email
                error = "Please confirm your email first. We sent you a link when you signed up."
            else:
                _start_session(user, remember)
                audit("login", actor=user, target=ident, detail=method)
                db.session.commit()
                return redirect(_safe_next() or home_for(user))

    return render_template("auth/login.html", method=method, form=form, error=error,
                           unverified_email=unverified_email, next=_safe_next() or "",
                           countries=phones.country_options())


@bp.route("/logout", methods=["POST"])
def logout():
    if current_user.is_authenticated:
        audit("logout", actor=current_user)
        db.session.commit()
    _end_session()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))


# ---------------------------------------------------------------- registration

def _register_page(**ctx):
    pending = _pending("phone_reg")
    inv = ctx.get("invitation")
    defaults = dict(
        method="email", form={}, errors={}, invitation=None, invite_token="", invite_role="",
        college=None, code_locked=False, countries=phones.country_options(), channels=_channels(),
        pending=pending, pending_masked=phones.masked(pending["phone"]) if pending else "",
        resend_in=_resend_wait(pending), email_mode=mailer.mode(),
    )
    defaults.update(ctx)
    if inv:
        defaults["method"] = "email"
    return render_template("auth/register.html", **defaults)


def _college_from_request(errors: dict) -> Institution | None:
    code = (request.values.get("join_code") or request.values.get("code") or "").strip()
    if not code:
        errors["join_code"] = "Please enter the join code your college admin gave you."
        return None
    inst = find_institution_by_code(code)
    if inst is None:
        errors["join_code"] = "We couldn't find a college with that code. Please check it with your college admin."
    elif not inst.is_active:
        errors["join_code"] = "This college's account is paused. Please contact your college admin."
        return None
    return inst


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(home_for(current_user))

    invite_token = (request.values.get("invite") or "").strip()
    invitation = find_invitation(invite_token) if invite_token else None
    if invite_token and invitation is None:
        return render_template("auth/message.html", title="Invitation expired",
                               heading="This invitation link has expired or was already used",
                               message="Ask your college admin to send you a new invitation, or sign up with your college's join code.",
                               action_url=url_for("auth.register"), action_text="Sign up with a join code"), 410

    code = (request.values.get("code") or request.values.get("join_code") or "").strip()
    college = invitation.institution if invitation else (find_institution_by_code(code) if code else None)
    method = "phone" if request.values.get("method") == "phone" and not invitation else "email"
    if _pending("phone_reg") and request.method == "GET" and not invitation:
        method = "phone"
    form = {
        "full_name": (request.form.get("full_name") or "").strip(),
        "email": invitation.email if invitation else normalise_email(request.form.get("email")),
        "join_code": code,
        "country": request.form.get("country") or phones.allowed_codes()[0],
        "phone": (request.form.get("phone") or "").strip(),
    }
    ctx = dict(form=form, invitation=invitation, invite_token=invite_token if invitation else "",
               invite_role=role_label(invitation.role) if invitation else "",
               college=college if college and college.is_active else None,
               code_locked=bool(request.args.get("code")) and bool(college))

    if request.method == "GET":
        return _register_page(method=method, **ctx)

    # ---- POST: email sign-up (phone sign-up uses the /register/phone/... routes)
    errors: dict[str, str] = {}
    password = request.form.get("password") or ""
    confirm = request.form.get("confirm_password") or ""
    if rate_limited(f"register-ip:{client_ip()}", 10, 3600):
        errors["form"] = "Too many sign-ups from this network. Please try again in an hour."
    institution = invitation.institution if invitation else _college_from_request(errors)
    if len(form["full_name"]) < 2 or len(form["full_name"]) > 160:
        errors["full_name"] = "Please enter your full name."
    if not valid_email(form["email"]):
        errors["email"] = "Please enter a valid email address, like name@college.edu.in."
    elif institution is not None and not invitation and not institution.email_allowed(form["email"]):
        allowed = ", ".join("@" + d for d in institution.domain_list())
        errors["email"] = f"{institution.name} only accepts college email addresses ({allowed})."
    elif User.query.filter_by(email=form["email"]).first():
        errors["email"] = "An account with this email already exists. Please log in, or use 'Forgot password'."
    problem = _password_errors(password, confirm, form["email"], form["full_name"])
    if problem:
        errors["confirm_password" if problem.startswith("The two") else "password"] = problem

    if errors:
        return _register_page(method="email", errors=errors, **ctx)

    user = User(institution_id=institution.id, email=form["email"], full_name=form["full_name"],
                role=invitation.role if invitation else "teacher",
                email_verified_at=utcnow() if invitation else None,  # the invite link proved the email
                preferences={})
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    if invitation:
        invitation.accepted_at = utcnow()
        audit("user.joined_by_invite", actor=user, target=user.email, detail=role_label(user.role))
        db.session.commit()
        _start_session(user, remember=False)
        db.session.commit()
        flash(f"Welcome to {institution.name}! Your account is ready.", "success")
        return redirect(home_for(user))

    if not mailer.confirms_email():
        # No email service yet: the confirmation link could never arrive, so the account is ready now.
        audit("user.registered", actor=user, target=user.email, detail="email (not confirmed: no email service)")
        db.session.commit()
        _start_session(user, remember=False)
        db.session.commit()
        flash(f"Welcome to {institution.name}! Your account is ready.", "success")
        return redirect(home_for(user))

    raw = issue_auth_token(user, "verify_email")
    audit("user.registered", actor=user, target=user.email, detail="email")
    db.session.commit()
    sent = mailer.send_verification(user, external_url("auth.verify_email", token=raw))
    if not sent:
        audit("email.failed", actor=user, target=user.email, detail="verification")
        db.session.commit()
    return render_template("auth/check_email.html", email=user.email, college=institution.name,
                           send_failed=not sent, email_mode=mailer.mode())


@bp.route("/register/check-code")
def check_code():
    """Live hint on the sign-up form: which college a join code belongs to."""
    if rate_limited(f"code-ip:{client_ip()}", 60, 600):
        return jsonify({"ok": False, "message": "Too many tries. Please wait a few minutes."}), 429
    inst = find_institution_by_code(request.args.get("code", ""))
    if inst is None or not inst.is_active:
        return jsonify({"ok": False})
    return jsonify({"ok": True, "college": inst.name, "domains": inst.domain_list()})


# ---------------------------------------------------------------- SMS codes (shared)

def _pending(key: str) -> dict | None:
    data = session.get(key)
    if not data or time.time() - data.get("sent", 0) > OTP_TTL:
        session.pop(key, None)
        return None
    return data


def _resend_wait(data: dict | None) -> int:
    return max(0, int(RESEND_AFTER - (time.time() - data["sent"]))) if data else 0


def _sms_rate_problem(phone: str) -> str | None:
    if (rate_limited(f"sms-phone:{phone}", 3, 600) or rate_limited(f"sms-phone-day:{phone}", 8, 86400)
            or rate_limited(f"sms-ip:{client_ip()}", 10, 3600)):
        return "Too many codes requested. Please wait 10 minutes and try again."
    return None


def _send(phone: str) -> str | None:
    """Send a code; return a user-facing problem or None."""
    problem = _sms_rate_problem(phone)
    if problem:
        return problem
    try:
        sms.send_code(phone)
    except sms.SmsError as exc:
        return str(exc)
    return None


def _check(key: str, code: str) -> tuple[bool, str | None]:
    data = _pending(key)
    if data is None:
        return False, "Your code has expired. Please ask for a new code."
    code = "".join(ch for ch in (code or "") if ch.isdigit())
    if len(code) < 4 or len(code) > 10:
        return False, "Please enter the 6-digit code from the SMS."
    if data.get("tries", 0) >= MAX_CODE_TRIES or rate_limited(f"sms-check-ip:{client_ip()}", 30, 3600):
        return False, "Too many wrong codes. Please ask for a new code."
    data["tries"] = data.get("tries", 0) + 1
    session[key] = data
    try:
        approved = sms.check_code(data["phone"], code)
    except sms.SmsError as exc:
        return False, str(exc)
    if not approved:
        left = MAX_CODE_TRIES - data["tries"]
        return False, f"That code isn't right. Please check the SMS and try again ({left} {'try' if left == 1 else 'tries'} left)." if left > 0 else "Too many wrong codes. Please ask for a new code."
    return True, None


# ---------------------------------------------------------------- phone sign-up

@bp.route("/register/phone", methods=["POST"])
def phone_register():
    """Mobile sign-up while SMS codes are not set up: name, number, password, confirm.

    The number is saved but NOT marked verified (phone_verified_at stays empty).
    Once Twilio is configured this route is closed and sign-up goes through the SMS code again.
    """
    if sms.configured():
        return redirect(url_for("auth.register", method="phone"))
    errors: dict[str, str] = {}
    form = {"full_name": (request.form.get("full_name") or "").strip(),
            "join_code": (request.form.get("join_code") or "").strip(),
            "country": request.form.get("country") or phones.allowed_codes()[0],
            "phone": (request.form.get("phone") or "").strip(), "email": ""}
    if rate_limited(f"register-ip:{client_ip()}", 10, 3600):
        errors["form"] = "Too many sign-ups from this network. Please try again in an hour."
    institution = _college_from_request(errors)
    if len(form["full_name"]) < 2 or len(form["full_name"]) > 160:
        errors["full_name"] = "Please enter your full name."
    e164, problem = phones.normalise(form["country"], form["phone"])
    if problem:
        errors["phone"] = problem
    elif User.query.filter_by(phone=e164).first():
        errors["phone"] = "An account with this mobile number already exists. Please log in."
    password = request.form.get("password") or ""
    problem = _password_errors(password, request.form.get("confirm_password") or "", "", form["full_name"])
    if problem:
        errors["confirm_password" if problem.startswith("The two") else "password"] = problem
    if errors:
        return _register_page(method="phone", errors=errors, form=form,
                              college=institution if institution and institution.is_active else None,
                              code_locked=request.form.get("code_locked") == "1" and institution is not None)

    user = User(institution_id=institution.id, phone=e164, full_name=form["full_name"],
                role="teacher", preferences={})
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    audit("user.registered", actor=user, target=phones.masked(e164), detail="phone (not verified: SMS not set up)")
    db.session.commit()
    _start_session(user, remember=False)
    db.session.commit()
    flash(f"Welcome to {institution.name}! Your account is ready.", "success")
    return redirect(home_for(user))


@bp.route("/register/phone/send", methods=["POST"])
def phone_send():
    errors: dict[str, str] = {}
    code = (request.form.get("join_code") or "").strip()
    form = {"full_name": (request.form.get("full_name") or "").strip(), "join_code": code,
            "country": request.form.get("country") or phones.allowed_codes()[0],
            "phone": (request.form.get("phone") or "").strip(), "email": ""}
    institution = _college_from_request(errors)
    if len(form["full_name"]) < 2 or len(form["full_name"]) > 160:
        errors["full_name"] = "Please enter your full name."
    e164, problem = phones.normalise(form["country"], form["phone"])
    if problem:
        errors["phone"] = problem
    elif User.query.filter_by(phone=e164).first():
        errors["phone"] = "An account with this mobile number already exists. Please log in, or use 'Forgot password'."
    if not sms.configured():
        errors["form"] = "Sign-up by mobile number isn't switched on yet. Please sign up with your email address."
    if not errors:
        problem = _send(e164)
        if problem:
            errors["form"] = problem
    ctx = dict(form=form, college=institution if institution and institution.is_active else None,
               code_locked=request.form.get("code_locked") == "1" and institution is not None)
    if errors:
        session.pop("phone_reg", None)
        return _register_page(method="phone", errors=errors, **ctx)
    session["phone_reg"] = {"name": form["full_name"], "phone": e164, "inst": institution.id,
                            "sent": time.time(), "tries": 0}
    audit("otp.sent", institution_id=institution.id, target=phones.masked(e164), detail="sign-up")
    db.session.commit()
    return redirect(url_for("auth.register", method="phone"))


@bp.route("/register/phone/resend", methods=["POST"])
def phone_resend():
    data = _pending("phone_reg")
    if data is None:
        flash("Your code expired. Please enter your number again.", "error")
        return redirect(url_for("auth.register", method="phone"))
    if _resend_wait(data):
        flash(f"Please wait {_resend_wait(data)} seconds before asking for another code.", "error")
        return redirect(url_for("auth.register", method="phone"))
    problem = _send(data["phone"])
    if problem:
        flash(problem, "error")
    else:
        data.update(sent=time.time(), tries=0)
        session["phone_reg"] = data
        flash(f"We've sent a new code to {phones.masked(data['phone'])}.", "success")
    return redirect(url_for("auth.register", method="phone"))


@bp.route("/register/phone/restart", methods=["POST"])
def phone_restart():
    session.pop("phone_reg", None)
    return redirect(url_for("auth.register", method="phone"))


@bp.route("/register/phone/verify", methods=["POST"])
def phone_verify():
    data = _pending("phone_reg")
    if data is None:
        flash("Your code expired. Please enter your number again.", "error")
        return redirect(url_for("auth.register", method="phone"))
    password = request.form.get("password") or ""
    errors: dict[str, str] = {}
    problem = _password_errors(password, request.form.get("confirm_password") or "", "", data["name"])
    if problem:
        errors["confirm_password" if problem.startswith("The two") else "password"] = problem
    else:
        ok, problem = _check("phone_reg", request.form.get("otp"))
        if not ok:
            errors["otp"] = problem
    if errors:
        return _register_page(method="phone", errors=errors)

    institution = db.session.get(Institution, data["inst"])
    if institution is None or not institution.is_active or User.query.filter_by(phone=data["phone"]).first():
        session.pop("phone_reg", None)
        flash("This number can't be registered. Please log in or contact your college admin.", "error")
        return redirect(url_for("auth.login", method="phone"))
    user = User(institution_id=institution.id, phone=data["phone"], phone_verified_at=utcnow(),
                full_name=data["name"], role="teacher", preferences={})
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    audit("user.registered", actor=user, target=phones.masked(user.phone), detail="phone (SMS verified)")
    db.session.commit()
    _start_session(user, remember=False)
    db.session.commit()
    flash(f"Welcome to {institution.name}! Your mobile number is confirmed and your account is ready.", "success")
    return redirect(home_for(user))


# ---------------------------------------------------------------- email verification

@bp.route("/verify-email/<token>")
def verify_email(token: str):
    tok = find_auth_token(token, "verify_email")
    if tok is None:
        return render_template("auth/message.html", title="Link expired", heading="This confirmation link has expired",
                               message="Links work for 48 hours and only once. Log in with your email and password and we'll offer to send a new one.",
                               action_url=url_for("auth.login"), action_text="Go to log in"), 410
    user = tok.user
    tok.used_at = utcnow()
    if not user.email_verified:
        user.email_verified_at = utcnow()
        audit("user.email_verified", actor=user, target=user.email)
    db.session.commit()
    if user.active and (user.institution is None or user.institution.is_active):
        _start_session(user, remember=False)
        db.session.commit()
        flash("Your email is confirmed. Welcome to STERLING IQ!", "success")
        return redirect(home_for(user))
    flash("Your email is confirmed.", "success")
    return redirect(url_for("auth.login"))


@bp.route("/resend-verification", methods=["POST"])
def resend_verification():
    email = normalise_email(request.form.get("email"))
    failed = False
    if not rate_limited(f"resend:{email}", 3, 3600) and not rate_limited(f"resend-ip:{client_ip()}", 10, 3600):
        user = User.query.filter_by(email=email).first()
        if user and not user.email_verified and user.active:
            raw = issue_auth_token(user, "verify_email")
            db.session.commit()
            failed = not mailer.send_verification(user, external_url("auth.verify_email", token=raw))
    return render_template("auth/check_email.html", email=email, college=None, resent=True,
                           send_failed=failed, email_mode=mailer.mode())


# ---------------------------------------------------------------- password reset

@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    method = "phone" if request.values.get("method") == "phone" else "email"
    pending = _pending("reset_phone")
    if pending and request.method == "GET" and request.args.get("method") != "email":
        method = "phone"
    sent = False
    email = ""
    failed = False
    if request.method == "POST":  # email reset link
        email = normalise_email(request.form.get("email"))
        sent = True  # same answer whether or not the account exists
        if valid_email(email) and not rate_limited(f"forgot:{email}", 3, 3600) and not rate_limited(f"forgot-ip:{client_ip()}", 15, 3600):
            user = User.query.filter_by(email=email).first()
            if user and user.active:
                raw = issue_auth_token(user, "reset_password")
                audit("password.reset_requested", actor=user, target=user.email)
                db.session.commit()
                failed = not mailer.send_password_reset(user, external_url("auth.reset_password", token=raw))
    return render_template("auth/forgot.html", method=method, sent=sent, email=email, send_failed=failed,
                           countries=phones.country_options(), channels=_channels(), pending=pending,
                           pending_masked=phones.masked(pending["phone"]) if pending else "",
                           resend_in=_resend_wait(pending), errors={}, form={})


@bp.route("/forgot-password/phone/send", methods=["POST"])
def reset_phone_send():
    form = {"country": request.form.get("country") or phones.allowed_codes()[0], "phone": (request.form.get("phone") or "").strip()}
    e164, problem = phones.normalise(form["country"], form["phone"])
    if not problem and not sms.configured():
        problem = "Reset by SMS isn't switched on yet. Please use your email address."
    if problem:
        return render_template("auth/forgot.html", method="phone", sent=False, email="", send_failed=False,
                               countries=phones.country_options(), channels=_channels(), pending=None,
                               pending_masked="", resend_in=0, errors={"phone": problem}, form=form)
    user = User.query.filter_by(phone=e164).first()
    # Only text numbers that have an account, but answer the same either way.
    if user and user.active:
        problem = _send(e164)
        if problem and "Too many" in problem:
            flash(problem, "error")
            return redirect(url_for("auth.forgot_password", method="phone"))
        audit("password.reset_requested", actor=user, target=phones.masked(e164), detail="sms")
        db.session.commit()
    session["reset_phone"] = {"phone": e164, "sent": time.time(), "tries": 0}
    return redirect(url_for("auth.forgot_password", method="phone"))


@bp.route("/forgot-password/phone/resend", methods=["POST"])
def reset_phone_resend():
    data = _pending("reset_phone")
    if data is None:
        return redirect(url_for("auth.forgot_password", method="phone"))
    if _resend_wait(data):
        flash(f"Please wait {_resend_wait(data)} seconds before asking for another code.", "error")
    else:
        user = User.query.filter_by(phone=data["phone"]).first()
        problem = _send(data["phone"]) if user and user.active else None
        if problem:
            flash(problem, "error")
        else:
            data.update(sent=time.time(), tries=0)
            session["reset_phone"] = data
            flash(f"If {phones.masked(data['phone'])} has an account, we've sent a new code.", "success")
    return redirect(url_for("auth.forgot_password", method="phone"))


@bp.route("/forgot-password/phone/verify", methods=["POST"])
def reset_phone_verify():
    data = _pending("reset_phone")
    if data is None:
        flash("Your code expired. Please enter your number again.", "error")
        return redirect(url_for("auth.forgot_password", method="phone"))
    user = User.query.filter_by(phone=data["phone"]).first()
    password = request.form.get("password") or ""
    errors = {}
    problem = _password_errors(password, request.form.get("confirm_password") or "", (user.email or "") if user else "", user.full_name if user else "")
    if problem:
        errors["confirm_password" if problem.startswith("The two") else "password"] = problem
    elif user is None or not user.active:
        errors["otp"] = "That code isn't right. Please check the SMS and try again."
    else:
        ok, problem = _check("reset_phone", request.form.get("otp"))
        if not ok:
            errors["otp"] = problem
    if errors:
        pending = _pending("reset_phone")
        return render_template("auth/forgot.html", method="phone", sent=False, email="", send_failed=False,
                               countries=phones.country_options(), channels=_channels(), pending=pending,
                               pending_masked=phones.masked(pending["phone"]) if pending else "",
                               resend_in=_resend_wait(pending), errors=errors, form={})
    user.set_password(password)
    user.session_version += 1          # signs out every other device
    user.phone_verified_at = user.phone_verified_at or utcnow()
    audit("password.reset", actor=user, target=phones.masked(user.phone), detail="sms")
    db.session.commit()
    _end_session()
    flash("Your password has been changed. Please log in with your new password.", "success")
    return redirect(url_for("auth.login", method="phone"))


@bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str):
    tok = find_auth_token(token, "reset_password")
    if tok is None:
        return render_template("auth/message.html", title="Link expired", heading="This reset link has expired",
                               message="Reset links work for 1 hour and only once. Please ask for a new one.",
                               action_url=url_for("auth.forgot_password"), action_text="Send a new link"), 410
    error = None
    if request.method == "POST":
        password = request.form.get("password") or ""
        user = tok.user
        error = _password_errors(password, request.form.get("confirm_password") or "", user.email or "", user.full_name)
        if not error:
            user.set_password(password)
            user.session_version += 1        # signs out every other device
            if not user.email_verified:
                user.email_verified_at = utcnow()  # they proved they own the inbox
            tok.used_at = utcnow()
            audit("password.reset", actor=user, target=user.email)
            db.session.commit()
            _end_session()
            flash("Your password has been changed. Please log in with your new password.", "success")
            return redirect(url_for("auth.login"))
    return render_template("auth/reset.html", error=error, token=token)


@bp.route("/account/password", methods=["GET", "POST"])
@login_required
def change_password():
    error = None
    if request.method == "POST":
        current = request.form.get("current_password") or ""
        new = request.form.get("password") or ""
        if rate_limited(f"chpw:{current_user.id}", 8, 900):
            error = "Too many attempts. Please wait 15 minutes."
        elif not current_user.check_password(current):
            error = "Your current password is not correct."
        else:
            error = _password_errors(new, request.form.get("confirm_password") or "", current_user.email or "", current_user.full_name)
        if not error:
            user = current_user._get_current_object()
            user.set_password(new)
            user.session_version += 1
            audit("password.changed", actor=user)
            db.session.commit()
            _start_session(user, remember=False)  # keep this device signed in, sign out the others
            db.session.commit()
            flash("Password changed. You've been signed out on your other devices.", "success")
            return redirect(url_for("account.settings"))
    return render_template("auth/change_password.html", error=error)
