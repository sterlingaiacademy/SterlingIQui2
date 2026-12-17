"""Command-line tools:

  flask --app app create-superadmin            create your company's first platform admin
  flask --app app create-college "Name" admin@college.edu   new college + admin invite link
  flask --app app seed-demo                    demo college with an admin and a teacher (local testing)
"""

from __future__ import annotations

import getpass
import secrets

import click

from saas.models import Department, Institution, Programme, Subject, User, db, new_join_code, slugify, utcnow
from saas.security import issue_invitation, normalise_email, password_problem, valid_email


def register_cli(app) -> None:
    @app.cli.command("create-superadmin")
    @click.option("--email", prompt="Email")
    @click.option("--name", prompt="Full name")
    def create_superadmin(email: str, name: str):
        """Create a Super Admin (your company's staff). Prompts for the password."""
        email = normalise_email(email)
        if not valid_email(email):
            raise click.ClickException("That email is not valid.")
        if User.query.filter_by(email=email).first():
            raise click.ClickException("An account with that email already exists.")
        password = getpass.getpass("Password: ")
        problem = password_problem(password, email, name)
        if problem:
            raise click.ClickException(problem)
        if getpass.getpass("Repeat password: ") != password:
            raise click.ClickException("The passwords don't match.")
        user = User(email=email, full_name=name.strip(), role="super_admin", institution_id=None,
                    email_verified_at=utcnow(), preferences={})
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f"Super admin {email} created. Log in at /login.")

    @app.cli.command("send-test-email")
    @click.argument("to")
    def send_test_email(to: str):
        """Send one email to check the SMTP settings in .env."""
        from saas import mailer

        mode = mailer.mode()
        if mode != "smtp":
            raise click.ClickException("SMTP_HOST is not set in .env, so emails are only printed in the terminal (development) "
                                       "or not sent at all (production). Add SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD and MAIL_FROM.")
        ok = mailer.send_email(to, "STERLING IQ test email", "Email is working",
                               ["If you can read this, STERLING IQ can send confirmation and password-reset emails."],
                               "Open STERLING IQ", app.config.get("APP_BASE_URL") or "http://127.0.0.1:5000", "Sent by flask send-test-email.")
        if not ok:
            raise click.ClickException("The mail server refused the message. The reason is in the log line above.")
        click.echo(f"Sent to {to}. Check the inbox (and spam folder).")

    @app.cli.command("sms-status")
    def sms_status():
        """Show whether SMS codes (Twilio Verify) are configured, without sending anything."""
        from saas import phone, sms

        click.echo(f"Twilio Verify configured: {'yes' if sms.configured() else 'no'}")
        click.echo("Countries allowed: " + ", ".join(f"+{c['code']} {c['name']}" for c in phone.country_options()))

    @app.cli.command("create-college")
    @click.argument("name")
    @click.argument("admin_email")
    def create_college(name: str, admin_email: str):
        """Create a college and print an invitation link for its first admin."""
        from flask import url_for

        admin_email = normalise_email(admin_email)
        if not valid_email(admin_email):
            raise click.ClickException("That admin email is not valid.")
        inst = Institution(name=name.strip(), slug=_unique_slug(name), join_code=new_join_code(name),
                           settings={"hidden_tools": [], "indian_default": True})
        db.session.add(inst)
        db.session.flush()
        raw = issue_invitation(inst.id, admin_email, "college_admin", None)
        db.session.commit()
        base = app.config.get("APP_BASE_URL") or "http://127.0.0.1:" + str(__import__("os").getenv("PORT", "5000"))
        with app.test_request_context():
            path = url_for("auth.register", invite=raw)
        click.echo(f"College created: {inst.name}\nTeacher join code: {inst.join_code}\nAdmin invitation link (valid 7 days): {base}{path}")

    @app.cli.command("seed-demo")
    def seed_demo():
        """Create a demo college with one admin and one teacher, and print their passwords once."""
        if Institution.query.filter_by(slug="greenfield-demo").first():
            raise click.ClickException("The demo college already exists.")
        inst = Institution(name="Greenfield Institute of Management Studies (Demo)", slug="greenfield-demo",
                           join_code=new_join_code("Greenfield"), settings={"hidden_tools": [], "indian_default": True})
        db.session.add(inst)
        db.session.flush()
        dept = Department(institution_id=inst.id, name="Department of Management Studies")
        db.session.add(dept)
        db.session.flush()
        programmes = {}
        for name, level in [("MBA", "PG"), ("BBA", "UG"), ("B.Com", "UG"), ("BCA", "UG")]:
            programmes[name] = Programme(institution_id=inst.id, name=name, level=level, department_id=dept.id)
            db.session.add(programmes[name])
        db.session.flush()
        creds = []
        users = {}
        for email, name, role in [("admin@greenfield-demo.test", "Dr. Kavita Rao", "college_admin"),
                                  ("teacher@greenfield-demo.test", "Prof. Anil Kumar", "teacher")]:
            pw = "Demo-" + secrets.token_urlsafe(9)
            u = User(institution_id=inst.id, email=email, full_name=name, role=role, department_id=dept.id,
                     email_verified_at=utcnow(), preferences={})
            u.set_password(pw)
            db.session.add(u)
            users[role] = u
            creds.append((role, email, pw))
        db.session.flush()
        subj = Subject(institution_id=inst.id, programme_id=programmes["MBA"].id, name="Marketing Management",
                       code="MBA-201", semester="2")
        subj.teachers = [users["teacher"]]
        db.session.add(subj)
        db.session.commit()
        click.echo(f"Demo college created. Teacher join code: {inst.join_code}")
        for role, email, pw in creds:
            click.echo(f"  {role:14} {email:32} password: {pw}")
        click.echo("These passwords are shown only once.")


def _unique_slug(name: str) -> str:
    base = slugify(name)
    slug, n = base, 2
    while Institution.query.filter_by(slug=slug).first():
        slug, n = f"{base}-{n}", n + 1
    return slug


__all__ = ["register_cli", "Department", "Programme", "Subject"]
