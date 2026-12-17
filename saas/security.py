"""Tokens, CSRF, rate limiting, password rules and the audit log."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import timedelta

from flask import request, session

from saas.models import AuditLog, AuthToken, Invitation, db, utcnow

EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[a-z]{2,}$", re.IGNORECASE)
COMMON_PASSWORDS = {
    "password1", "password123", "12345678a", "qwerty123", "welcome123", "admin123",
    "abc12345", "iloveyou1", "letmein123", "teacher123", "college123", "india123",
}

VERIFY_TTL = timedelta(hours=48)
RESET_TTL = timedelta(hours=1)
INVITE_TTL = timedelta(days=7)


# ---------- validation ----------

def normalise_email(email: str) -> str:
    return (email or "").strip().lower()


def valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match(email or "")) and len(email) <= 254


def password_problem(password: str, email: str = "", name: str = "") -> str | None:
    """Return a plain-language problem with the password, or None if it is fine."""
    pw = password or ""
    if len(pw) < 8:
        return "Use at least 8 characters."
    if len(pw) > 200:
        return "That password is too long."
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        return "Use at least one letter and one number."
    lowered = pw.lower()
    if lowered in COMMON_PASSWORDS:
        return "That password is too common. Please choose another."
    local = (email or "").split("@")[0].lower()
    if local and len(local) >= 4 and local in lowered:
        return "Don't use your email address in your password."
    return None


# ---------- one-time tokens (only a SHA-256 hash is stored) ----------

def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def issue_auth_token(user, purpose: str) -> str:
    ttl = VERIFY_TTL if purpose == "verify_email" else RESET_TTL
    # Only the newest link of each kind works.
    AuthToken.query.filter_by(user_id=user.id, purpose=purpose, used_at=None).update({"used_at": utcnow()})
    raw = secrets.token_urlsafe(32)
    db.session.add(AuthToken(user_id=user.id, purpose=purpose, token_hash=hash_token(raw), expires_at=utcnow() + ttl))
    return raw


def find_auth_token(raw: str, purpose: str) -> AuthToken | None:
    if not raw or len(raw) > 200:
        return None
    tok = AuthToken.query.filter_by(token_hash=hash_token(raw), purpose=purpose).first()
    if not tok or tok.used_at is not None or tok.expires_at < utcnow():
        return None
    return tok


def issue_invitation(institution_id: int, email: str, role: str, created_by_id: int | None) -> str:
    # One live invite per email per college.
    Invitation.query.filter_by(institution_id=institution_id, email=email, accepted_at=None, revoked_at=None).update({"revoked_at": utcnow()})
    raw = secrets.token_urlsafe(32)
    db.session.add(Invitation(institution_id=institution_id, email=email, role=role, token_hash=hash_token(raw),
                              expires_at=utcnow() + INVITE_TTL, created_by_id=created_by_id))
    return raw


def find_invitation(raw: str) -> Invitation | None:
    if not raw or len(raw) > 200:
        return None
    inv = Invitation.query.filter_by(token_hash=hash_token(raw)).first()
    return inv if inv and inv.is_usable else None


# ---------- CSRF ----------

def csrf_token() -> str:
    tok = session.get("_csrf")
    if not tok:
        tok = secrets.token_urlsafe(32)
        session["_csrf"] = tok
    return tok


def csrf_ok() -> bool:
    expected = session.get("_csrf")
    sent = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token") or ""
    return bool(expected) and hmac.compare_digest(str(expected), str(sent))


# ---------- rate limiting (in-process; use Redis when running several workers) ----------

_hits: dict[str, deque] = defaultdict(deque)
_lock = threading.Lock()


def client_ip() -> str:
    return (request.headers.get("X-Forwarded-For", "").split(",")[0].strip() if request.headers.get("X-Forwarded-For") and _trust_proxy() else request.remote_addr) or "?"


def _trust_proxy() -> bool:
    from flask import current_app

    return bool(current_app.config.get("TRUST_PROXY"))


def rate_limited(bucket: str, limit: int, window_seconds: int) -> bool:
    """Record one attempt; return True if this key has gone over the limit."""
    if _testing_disabled():
        return False
    now = time.monotonic()
    key = f"{bucket}"
    with _lock:
        q = _hits[key]
        while q and now - q[0] > window_seconds:
            q.popleft()
        if len(q) >= limit:
            return True
        q.append(now)
        return False


def reset_rate_limits() -> None:
    with _lock:
        _hits.clear()


def _testing_disabled() -> bool:
    from flask import current_app

    return bool(current_app.config.get("RATELIMIT_DISABLED"))


# ---------- audit log ----------

def audit(action: str, *, actor=None, institution_id=None, target: str = "", detail: str = "") -> None:
    try:
        ip = client_ip()
    except RuntimeError:
        ip = ""
    db.session.add(AuditLog(
        institution_id=institution_id if institution_id is not None else getattr(actor, "institution_id", None),
        actor_id=getattr(actor, "id", None),
        action=action[:60], target=(target or "")[:200], detail=(detail or "")[:500], ip=ip[:64],
    ))
