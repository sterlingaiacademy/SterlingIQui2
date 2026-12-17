"""One-time SMS codes through Twilio Verify.

Why Twilio Verify: the app is a server-rendered Flask app, and Verify is a plain
server-to-server REST API (we already use `requests`). Twilio generates the code,
sends the SMS, expires it after 10 minutes, limits wrong guesses, and has built-in
SMS-fraud protection. The code never passes through or is stored by this app, so it
cannot be faked or hard-coded. (Firebase phone auth would need a browser SDK,
reCAPTCHA and a second token check, which is more moving parts for the same result.)

Settings: TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_VERIFY_SERVICE_SID.
If they are missing, phone sign-up is shown as unavailable; nothing is simulated.
"""

from __future__ import annotations

import logging

import requests
from flask import current_app

log = logging.getLogger("sterling.sms")
API = "https://verify.twilio.com/v2/Services/{sid}/{path}"


class SmsError(Exception):
    """Raised with a message that is safe to show to the user."""


def configured() -> bool:
    cfg = current_app.config
    return all(cfg.get(k) for k in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_VERIFY_SERVICE_SID"))


def _post(path: str, data: dict) -> tuple[int, dict]:
    """The only network call. Tests replace this function."""
    cfg = current_app.config
    resp = requests.post(
        API.format(sid=cfg["TWILIO_VERIFY_SERVICE_SID"], path=path),
        data=data, auth=(cfg["TWILIO_ACCOUNT_SID"], cfg["TWILIO_AUTH_TOKEN"]), timeout=12,
    )
    try:
        body = resp.json()
    except ValueError:
        body = {}
    return resp.status_code, body


# Twilio error codes -> what we tell the teacher
_FRIENDLY = {
    60200: "That phone number isn't valid. Please check it.",
    60203: "Too many codes were sent to this number. Please wait 10 minutes and try again.",
    60202: "Too many wrong codes. Please ask for a new code.",
    60205: "This number can't receive SMS (it may be a landline). Please use a mobile number.",
    60410: "This number can't be used right now. Please contact support.",
    60605: "We can't send SMS to this country yet.",
    20429: "Too many requests. Please wait a minute and try again.",
}


def send_code(phone: str) -> None:
    if not configured():
        raise SmsError("Phone sign-up isn't switched on yet. Please use your email address instead.")
    try:
        status, body = _post("Verifications", {"To": phone, "Channel": "sms"})
    except requests.RequestException as exc:
        log.error("Twilio Verify send failed: %s", exc.__class__.__name__)
        raise SmsError("We couldn't send the code just now. Please try again in a minute.")
    if status in (200, 201) and body.get("status") == "pending":
        return
    code = body.get("code")
    log.error("Twilio Verify send rejected: HTTP %s, code %s, %s", status, code, body.get("message"))
    raise SmsError(_FRIENDLY.get(code, "We couldn't send the code just now. Please try again in a minute."))


def check_code(phone: str, code: str) -> bool:
    """True only when Twilio says the code is approved."""
    if not configured():
        raise SmsError("Phone sign-up isn't switched on yet.")
    try:
        status, body = _post("VerificationCheck", {"To": phone, "Code": code})
    except requests.RequestException as exc:
        log.error("Twilio Verify check failed: %s", exc.__class__.__name__)
        raise SmsError("We couldn't check the code just now. Please try again.")
    if status == 200:
        return body.get("status") == "approved"
    if status == 404:  # expired, already used, or too many attempts
        raise SmsError("This code has expired. Please ask for a new code.")
    err = body.get("code")
    log.error("Twilio Verify check rejected: HTTP %s, code %s", status, err)
    raise SmsError(_FRIENDLY.get(err, "We couldn't check the code just now. Please try again."))
