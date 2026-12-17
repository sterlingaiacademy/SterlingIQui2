"""Roles and what each one may do.

To add a role later (e.g. "hod" or "exam_cell"), add one entry to ROLES with its
permissions. Nothing else needs to change: routes check permissions, not role names.
"""

from __future__ import annotations

from functools import wraps

from flask import abort, jsonify, request
from flask_login import current_user

# Permissions
USE_TOOLS = "tools.use"                 # every teaching tool
OWN_WORK = "work.own"                   # save / reopen own "My Work"
KB_UPLOAD = "kb.upload"                 # add syllabus documents for own college
KB_MANAGE = "kb.manage"                 # remove any of the college's documents
MANAGE_TEACHERS = "college.teachers"    # invite / deactivate / change role
MANAGE_ACADEMICS = "college.academics"  # departments, programmes, subjects
MANAGE_COLLEGE = "college.settings"     # name, join code, email domains, tools shown
VIEW_AUDIT = "college.audit"
MANAGE_PLATFORM = "platform.manage"     # all colleges (super admin only)

ROLES: dict[str, dict] = {
    "super_admin": {
        "label": "Platform admin",
        "tenant_scoped": False,
        "assignable_by_college": False,
        "permissions": {USE_TOOLS, OWN_WORK, KB_UPLOAD, KB_MANAGE, MANAGE_PLATFORM},
    },
    "college_admin": {
        "label": "College admin",
        "tenant_scoped": True,
        "assignable_by_college": True,
        "permissions": {USE_TOOLS, OWN_WORK, KB_UPLOAD, KB_MANAGE, MANAGE_TEACHERS,
                        MANAGE_ACADEMICS, MANAGE_COLLEGE, VIEW_AUDIT},
    },
    "teacher": {
        "label": "Teacher",
        "tenant_scoped": True,
        "assignable_by_college": True,
        "permissions": {USE_TOOLS, OWN_WORK, KB_UPLOAD},
    },
}


def role_has(role: str, permission: str) -> bool:
    return permission in ROLES.get(role, {}).get("permissions", set())


def role_label(role: str) -> str:
    return ROLES.get(role, {}).get("label", role.replace("_", " ").title())


def college_assignable_roles() -> list[tuple[str, str]]:
    return [(key, r["label"]) for key, r in ROLES.items() if r.get("assignable_by_college")]


def _wants_json() -> bool:
    return request.path.startswith("/api/") or request.is_json


def require_permission(permission: str):
    """Route decorator: 401 if not logged in, 403 if the role lacks the permission."""

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                if _wants_json():
                    return jsonify({"error": "Please log in."}), 401
                abort(401)
            if not current_user.has_permission(permission):
                if _wants_json():
                    return jsonify({"error": "You don't have permission to do that."}), 403
                abort(403)
            return view(*args, **kwargs)

        return wrapper

    return decorator
