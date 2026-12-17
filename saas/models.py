"""Database tables for the multi-college (multi-tenant) platform.

Every row that belongs to a college carries `institution_id`. Code that reads
college data must go through `saas.tenancy` helpers, which add the filter for
the logged-in user's college automatically.
"""

from __future__ import annotations

import re
import secrets
from datetime import datetime, timezone

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import MetaData, UniqueConstraint
from werkzeug.security import check_password_hash, generate_password_hash

# Stable constraint names so Alembic migrations work on SQLite and PostgreSQL alike.
metadata = MetaData(naming_convention={
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
})
db = SQLAlchemy(metadata=metadata)


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def new_join_code(name: str = "") -> str:
    prefix = re.sub(r"[^A-Z]", "", (name or "").upper())[:3] or "COL"
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I to avoid misreading
    return f"{prefix}-{''.join(secrets.choice(alphabet) for _ in range(6))}"


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:60] or "college"


class Institution(db.Model):
    __tablename__ = "institutions"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(80), nullable=False, unique=True)
    join_code = db.Column(db.String(20), nullable=False, unique=True)
    status = db.Column(db.String(20), nullable=False, default="active")  # active | suspended
    allowed_email_domains = db.Column(db.String(500), nullable=False, default="")
    settings = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    users = db.relationship("User", back_populates="institution", lazy="dynamic")
    departments = db.relationship("Department", back_populates="institution", cascade="all, delete-orphan", lazy="dynamic")
    programmes = db.relationship("Programme", back_populates="institution", cascade="all, delete-orphan", lazy="dynamic")

    @property
    def is_active(self) -> bool:
        return self.status == "active"

    def domain_list(self) -> list[str]:
        return [d.strip().lower().lstrip("@") for d in (self.allowed_email_domains or "").split(",") if d.strip()]

    def email_allowed(self, email: str) -> bool:
        domains = self.domain_list()
        if not domains:
            return True
        domain = email.rsplit("@", 1)[-1].lower()
        return any(domain == d or domain.endswith("." + d) for d in domains)


subject_teachers = db.Table(
    "subject_teachers",
    db.Column("subject_id", db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), primary_key=True),
    db.Column("user_id", db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
)


class Department(db.Model):
    __tablename__ = "departments"
    __table_args__ = (UniqueConstraint("institution_id", "name", name="uq_departments_institution_name"),)

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(db.Integer, db.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    institution = db.relationship("Institution", back_populates="departments")


class Programme(db.Model):
    __tablename__ = "programmes"
    __table_args__ = (UniqueConstraint("institution_id", "name", name="uq_programmes_institution_name"),)

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(db.Integer, db.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    name = db.Column(db.String(160), nullable=False)
    level = db.Column(db.String(40), nullable=False, default="")  # e.g. UG, PG, Diploma
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    institution = db.relationship("Institution", back_populates="programmes")
    department = db.relationship("Department")
    subjects = db.relationship("Subject", back_populates="programme", cascade="all, delete-orphan", lazy="dynamic")


class Subject(db.Model):
    __tablename__ = "subjects"

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(db.Integer, db.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    programme_id = db.Column(db.Integer, db.ForeignKey("programmes.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    code = db.Column(db.String(40), nullable=False, default="")
    semester = db.Column(db.String(20), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    programme = db.relationship("Programme", back_populates="subjects")
    teachers = db.relationship("User", secondary=subject_teachers, back_populates="subjects")


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    # Empty only for platform staff (super admins).
    institution_id = db.Column(db.Integer, db.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=True, index=True)
    # A user has an email, a phone number, or both. Either can be used to log in.
    email = db.Column(db.String(254), nullable=True, unique=True, index=True)
    phone = db.Column(db.String(20), nullable=True, unique=True, index=True)  # E.164, e.g. +919876543210
    full_name = db.Column(db.String(160), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(40), nullable=False, default="teacher")
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    email_verified_at = db.Column(db.DateTime, nullable=True)
    phone_verified_at = db.Column(db.DateTime, nullable=True)  # set only after the SMS code is approved
    active = db.Column("is_active", db.Boolean, nullable=False, default=True)
    session_version = db.Column(db.Integer, nullable=False, default=1)
    preferences = db.Column(db.JSON, nullable=False, default=dict)
    last_login_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    institution = db.relationship("Institution", back_populates="users")
    department = db.relationship("Department")
    subjects = db.relationship("Subject", secondary=subject_teachers, back_populates="teachers")

    # Flask-Login: the id includes session_version, so bumping it (password
    # change / reset / deactivation) signs out every existing session.
    def get_id(self) -> str:
        return f"{self.id}:{self.session_version}"

    @property
    def is_active(self) -> bool:  # Flask-Login checks this
        return bool(self.active)

    @property
    def email_verified(self) -> bool:
        return self.email_verified_at is not None

    @property
    def phone_verified(self) -> bool:
        return self.phone_verified_at is not None

    @property
    def is_verified(self) -> bool:
        """May log in once the email or phone they signed up with is confirmed."""
        return self.email_verified or self.phone_verified

    @property
    def login_id(self) -> str:
        return self.email or self.phone or f"user {self.id}"

    @property
    def phone_display(self) -> str:
        from saas.phone import pretty

        return pretty(self.phone) if self.phone else ""

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)  # scrypt (Werkzeug default)

    def check_password(self, password: str) -> bool:
        return bool(self.password_hash) and check_password_hash(self.password_hash, password)

    def has_permission(self, permission: str) -> bool:
        from saas.permissions import role_has

        return role_has(self.role, permission)

    @property
    def first_name(self) -> str:
        parts = [p for p in (self.full_name or "").split() if not p.rstrip(".").lower() in {"dr", "prof", "mr", "mrs", "ms"}]
        return parts[0] if parts else (self.full_name or "")


class Invitation(db.Model):
    __tablename__ = "invitations"

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(db.Integer, db.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    email = db.Column(db.String(254), nullable=False)
    role = db.Column(db.String(40), nullable=False, default="teacher")
    token_hash = db.Column(db.String(64), nullable=False, unique=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    accepted_at = db.Column(db.DateTime, nullable=True)
    revoked_at = db.Column(db.DateTime, nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    institution = db.relationship("Institution")

    @property
    def is_usable(self) -> bool:
        return self.accepted_at is None and self.revoked_at is None and self.expires_at > utcnow()


class AuthToken(db.Model):
    __tablename__ = "auth_tokens"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    purpose = db.Column(db.String(30), nullable=False)  # verify_email | reset_password
    token_hash = db.Column(db.String(64), nullable=False, unique=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User")


class Syllabus(db.Model):
    """A course syllabus a teacher saved: units, topics and course outcomes, read once and
    reused by every tool. Private to its owner unless `shared` (then the whole college sees it).

    `data` holds the structured syllabus:
      {"outcomes": [{"code": "CO1", "text": "..."}],
       "units": [{"number": "1", "title": "...", "hours": 8, "topics": ["...", "..."]}],
       "textbooks": ["..."], "references": ["..."],
       "coverage": {"<unit index>:<topic index>": "YYYY-MM-DD"}}
    """

    __tablename__ = "syllabi"

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(db.Integer, db.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=True, index=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject = db.Column(db.String(200), nullable=False)
    code = db.Column(db.String(40), nullable=False, default="")
    programme = db.Column(db.String(160), nullable=False, default="")
    semester = db.Column(db.String(20), nullable=False, default="")
    data = db.Column(db.JSON, nullable=False, default=dict)
    raw_text = db.Column(db.Text, nullable=False, default="")
    shared = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    owner = db.relationship("User")


class WorkItem(db.Model):
    """One saved output in "My Work". Private to the teacher who made it."""

    __tablename__ = "work_items"
    __table_args__ = (UniqueConstraint("user_id", "public_id", name="uq_work_items_user_public_id"),)

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(db.Integer, db.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    public_id = db.Column(db.String(64), nullable=False)
    tool = db.Column(db.String(40), nullable=False)
    title = db.Column(db.String(200), nullable=False, default="Untitled")
    summary = db.Column(db.String(400), nullable=False, default="")
    state = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    def to_dict(self, with_state: bool = True) -> dict:
        out = {
            "id": self.public_id,
            "tool": self.tool,
            "title": self.title,
            "summary": self.summary,
            "createdAt": int(self.created_at.replace(tzinfo=timezone.utc).timestamp() * 1000),
            "updatedAt": int(self.updated_at.replace(tzinfo=timezone.utc).timestamp() * 1000),
        }
        if with_state:
            out["state"] = self.state or {}
        return out


class KnowledgeDocument(db.Model):
    """A syllabus / template uploaded for the Teaching Assistant. Shared within one college only."""

    __tablename__ = "knowledge_documents"
    __table_args__ = (UniqueConstraint("institution_id", "name", name="uq_knowledge_documents_institution_name"),)

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(db.Integer, db.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=True, index=True)
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    name = db.Column(db.String(255), nullable=False)
    doc_type = db.Column(db.String(40), nullable=False, default="reference")
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(db.Integer, db.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=True, index=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = db.Column(db.String(60), nullable=False)
    target = db.Column(db.String(200), nullable=False, default="")
    detail = db.Column(db.String(500), nullable=False, default="")
    ip = db.Column(db.String(64), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    actor = db.relationship("User")
