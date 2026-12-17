"""Tenant (college) isolation helpers.

Rule: the tenant always comes from the logged-in user on the server, never from
request data. Anything that belongs to a college must be loaded through these
helpers, which add `institution_id = <current user's college>` to the query.
A record from another college is reported as "not found" (404).
"""

from __future__ import annotations

from flask import abort
from flask_login import current_user

from platform_core import rag_store
from saas.models import KnowledgeDocument, WorkItem, db


def current_institution_id() -> int | None:
    if not current_user.is_authenticated:
        abort(401)
    return current_user.institution_id


def tenant_key(user=None) -> str:
    """Key for per-tenant in-memory stores (syllabus search)."""
    u = user or current_user
    return f"inst:{u.institution_id}" if u.institution_id is not None else "platform"


def scoped(model):
    """Query `model` limited to the current user's college."""
    return model.query.filter(model.institution_id == current_institution_id())


def get_scoped_or_404(model, obj_id: int):
    obj = scoped(model).filter(model.id == obj_id).first()
    if obj is None:
        abort(404)
    return obj


def own_work():
    """Work items are private to their author (and always inside their college)."""
    return WorkItem.query.filter(
        WorkItem.user_id == current_user.id,
        WorkItem.institution_id.is_(None) if current_user.institution_id is None else WorkItem.institution_id == current_user.institution_id,
    )


# ---------- syllabus documents (persisted per college, searched in memory) ----------

def _load_tenant_documents(key: str) -> list[dict]:
    if key == "platform":
        q = KnowledgeDocument.query.filter(KnowledgeDocument.institution_id.is_(None))
    elif key.startswith("inst:"):
        q = KnowledgeDocument.query.filter(KnowledgeDocument.institution_id == int(key.split(":", 1)[1]))
    else:
        return []
    return [{"name": d.name, "doc_type": d.doc_type, "text": d.text} for d in q.order_by(KnowledgeDocument.id)]


rag_store.set_loader(_load_tenant_documents)


def kb_documents() -> list[dict]:
    docs = KnowledgeDocument.query.filter(_kb_filter()).order_by(KnowledgeDocument.id).all()
    indexed = {d["name"]: d for d in rag_store.list_documents(tenant_key())}
    out = []
    for d in docs:
        meta = indexed.get(d.name, {})
        out.append({
            "name": d.name, "doc_type": d.doc_type, "chars": str(len(d.text)),
            "chunks": meta.get("chunks", "0"), "mine": d.uploaded_by_id == current_user.id,
        })
    return out


def _kb_filter():
    iid = current_user.institution_id
    return KnowledgeDocument.institution_id.is_(None) if iid is None else KnowledgeDocument.institution_id == iid


def kb_add(name: str, doc_type: str, content: bytes, is_pdf: bool) -> None:
    text = rag_store.extract_text(content, is_pdf)
    if not text:
        raise ValueError(f"No readable text found in '{name}'.")
    name = name[:255]
    doc = KnowledgeDocument.query.filter(_kb_filter(), KnowledgeDocument.name == name).first()
    if doc is None:
        doc = KnowledgeDocument(institution_id=current_user.institution_id, name=name)
        db.session.add(doc)
    doc.doc_type = (doc_type or "reference")[:40]
    doc.text = text
    doc.uploaded_by_id = current_user.id
    db.session.commit()
    rag_store.add_text(name, doc.doc_type, text, tenant=tenant_key())


def kb_clear(all_of_college: bool) -> int:
    """Teachers remove their own uploads; admins (kb.manage) may clear the whole college."""
    q = KnowledgeDocument.query.filter(_kb_filter())
    if not all_of_college:
        q = q.filter(KnowledgeDocument.uploaded_by_id == current_user.id)
    docs = q.all()
    for d in docs:
        rag_store.remove_document(d.name, tenant=tenant_key())
        db.session.delete(d)
    db.session.commit()
    return len(docs)
