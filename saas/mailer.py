"""Sends account emails (verify, reset, invite).

Delivery modes (see `mode()`):
  "smtp"     SMTP_HOST is set: mail goes out over SMTP (STARTTLS on 587, SSL on 465).
  "console"  development only, no SMTP_HOST: the email is printed in the terminal
             running the app (nothing is delivered to an inbox).
  "off"      production with no SMTP_HOST: nothing can be sent, and callers say so.

Every send returns True only if the mail server accepted the message.
Test the settings with:  flask --app app send-test-email you@example.com
"""

from __future__ import annotations

import logging
import smtplib
import re
import ssl
from email.message import EmailMessage

from flask import current_app
from markupsafe import escape

log = logging.getLogger("sterling.mail")

# The last few emails, kept in memory only when TESTING (used by the test suite).
OUTBOX: list[dict] = []


def _layout(heading: str, body_lines: list[str], button_text: str, link: str, footer: str) -> tuple[str, str]:
    plain = [re.sub(r"<[^>]+>", "", line).replace("&amp;", "&") for line in body_lines]
    text = "\n\n".join([heading, *plain, f"{button_text}: {link}", footer])
    heading = str(escape(heading))
    paras = "".join(f'<p style="margin:0 0 14px;font:16px/1.55 Arial,sans-serif;color:#3f3f46">{line}</p>' for line in body_lines)
    html = f"""<!doctype html><html><body style="margin:0;background:#faf9f6;padding:32px 12px">
<table role="presentation" width="100%"><tr><td align="center">
<table role="presentation" width="560" style="max-width:560px;background:#fff;border:1px solid #e8e4dc;border-radius:14px">
<tr><td style="padding:30px 34px">
<p style="margin:0 0 6px;font:600 12px Arial,sans-serif;letter-spacing:.12em;color:#b88933">STERLING IQ</p>
<h1 style="margin:0 0 18px;font:600 24px Georgia,serif;color:#1e3a5f">{heading}</h1>
{paras}
<p style="margin:22px 0"><a href="{link}" style="background:#1e3a5f;color:#fff;text-decoration:none;padding:13px 22px;border-radius:10px;font:600 15px Arial,sans-serif;display:inline-block">{button_text}</a></p>
<p style="margin:0 0 6px;font:13px/1.5 Arial,sans-serif;color:#71717a">If the button doesn't work, copy this link into your browser:<br><span style="word-break:break-all">{link}</span></p>
<p style="margin:18px 0 0;font:13px/1.5 Arial,sans-serif;color:#71717a">{footer}</p>
</td></tr></table></td></tr></table></body></html>"""
    return text, html


def mode() -> str:
    cfg = current_app.config
    if cfg.get("TESTING"):
        return "test"
    if cfg.get("SMTP_HOST"):
        return "smtp"
    return "off" if cfg.get("APP_ENV") == "production" else "console"


def can_send() -> bool:
    return mode() != "off"


def confirms_email() -> bool:
    """True when sign-up should wait for the emailed confirmation link.

    Only when emails really go out (SMTP set up, or the test outbox). Without an email
    service the link could never arrive, so new accounts are ready straight away.
    Setting SMTP_* in .env switches confirmation back on, with no code change.
    """
    return mode() in ("smtp", "test")


def send_email(to: str, subject: str, heading: str, body_lines: list[str], button_text: str, link: str, footer: str) -> bool:
    text, html = _layout(heading, body_lines, button_text, link, footer)
    cfg = current_app.config

    if cfg.get("TESTING"):
        OUTBOX.append({"to": to, "subject": subject, "text": text, "link": link})
        return True

    host = cfg.get("SMTP_HOST")
    if not host:
        if mode() == "off":
            log.error("Email to %s NOT sent: SMTP_HOST is not configured.", to)
            return False
        # Development: no mail server configured. Print so the developer can click the link.
        print(f"\n===== EMAIL (not sent: SMTP_HOST is not set) =====\nTo: {to}\nSubject: {subject}\n\n{text}\n==================================================\n", flush=True)
        return True

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg.get("MAIL_FROM") or cfg.get("SMTP_USERNAME") or "no-reply@localhost"
    msg["Reply-To"] = cfg.get("MAIL_REPLY_TO") or msg["From"]
    msg["To"] = to
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    try:
        port = int(cfg.get("SMTP_PORT") or 587)
        if port == 465:
            server = smtplib.SMTP_SSL(host, port, context=ssl.create_default_context(), timeout=15)
        else:
            server = smtplib.SMTP(host, port, timeout=15)
            server.starttls(context=ssl.create_default_context())
        with server:
            if cfg.get("SMTP_USERNAME"):
                server.login(cfg["SMTP_USERNAME"], cfg.get("SMTP_PASSWORD") or "")
            server.send_message(msg)
        return True
    except smtplib.SMTPAuthenticationError:
        log.error("Email to %s failed: the SMTP username or password was rejected (for Gmail, use an App Password).", to)
        return False
    except smtplib.SMTPSenderRefused:
        log.error("Email to %s failed: MAIL_FROM is not an allowed sender for this SMTP account.", to)
        return False
    except Exception as exc:  # never crash a request because mail failed
        log.error("Email to %s failed: %s: %s", to, exc.__class__.__name__, str(exc)[:200])
        return False


def send_verification(user, link: str) -> bool:
    # heading is escaped in _layout; body lines below contain no user input
    return send_email(
        user.email, "Confirm your email for STERLING IQ", f"Welcome, {user.first_name}",
        ["Please confirm this is your email address so you can sign in to STERLING IQ.",
         "This link works for 48 hours."],
        "Confirm my email", link,
        "If you didn't create an account, you can ignore this email.",
    )


def send_password_reset(user, link: str) -> bool:
    return send_email(
        user.email, "Reset your STERLING IQ password", "Reset your password",
        ["We received a request to reset the password for your STERLING IQ account.",
         "This link works for 1 hour and can be used once."],
        "Choose a new password", link,
        "If you didn't ask for this, ignore this email. Your password stays the same.",
    )


def send_invitation(email: str, college: str, role_label: str, inviter: str, link: str) -> bool:
    return send_email(
        email, f"You're invited to {college} on STERLING IQ", f"Join {college}",
        [f"{escape(inviter)} has invited you to join <strong>{escape(college)}</strong> on STERLING IQ as a {role_label.lower()}.",
         "Click below to create your account. It takes under a minute. This invitation works for 7 days."],
        "Create my account", link,
        "If you weren't expecting this, you can ignore this email.",
    )
