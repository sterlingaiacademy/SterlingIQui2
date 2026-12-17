"""
Knowledge Base (RAG) Store for institutional syllabi, academic templates,
and approved reference documents (.pdf, .txt, .md).

Each college (tenant) has its own separate store. The tenant is taken from
`CURRENT_TENANT`, which the web layer sets for every request from the logged-in
user's college, so one college's documents are never used for another college.
Documents are persisted by the web layer (saas.knowledge); this module keeps
the searchable chunks in memory, loading a tenant lazily on first use.
"""

import contextvars
import io
import re
from typing import Callable, Dict, List, Optional
from pypdf import PdfReader

# None means "no tenant set": the store then refuses to return anything.
CURRENT_TENANT: contextvars.ContextVar = contextvars.ContextVar("rag_tenant", default=None)

_STORES: Dict[str, Dict[str, List[Dict[str, str]]]] = {}
_LOADER: Optional[Callable[[str], List[Dict[str, str]]]] = None


def set_loader(fn: Callable[[str], List[Dict[str, str]]]) -> None:
    """fn(tenant_key) -> [{name, doc_type, text}] used to load a tenant's documents on first use."""
    global _LOADER
    _LOADER = fn


def _store(tenant: Optional[str] = None) -> Dict[str, List[Dict[str, str]]]:
    key = tenant if tenant is not None else CURRENT_TENANT.get()
    if key is None:
        raise RuntimeError("No tenant set for the knowledge base.")
    if key not in _STORES:
        _STORES[key] = {"docs": [], "chunks": []}
        if _LOADER:
            for doc in _LOADER(key):
                _index_text(_STORES[key], doc["name"], doc.get("doc_type") or "reference", doc["text"])
    return _STORES[key]


def forget_tenant(tenant: str) -> None:
    _STORES.pop(tenant, None)


def extract_text(content_bytes: bytes, is_pdf: bool = False) -> str:
    text = _extract_pdf_text(content_bytes) if is_pdf else content_bytes.decode("utf-8", errors="ignore")
    return text.strip()


def _extract_pdf_text(raw_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(raw_bytes))
    pages = []
    for i, page in enumerate(reader.pages, start=1):
        txt = (page.extract_text() or "").strip()
        if txt:
            pages.append(f"[Page {i}]\n{txt}")
    return "\n\n".join(pages)


def _chunk_text(text: str, doc_name: str, chunk_size: int = 900, overlap: int = 120) -> List[Dict[str, str]]:
    cleaned = re.sub(r"\s+\n", "\n", text).strip()
    if not cleaned:
        return []
    chunks = []
    start = 0
    idx = 1
    while start < len(cleaned):
        end = start + chunk_size
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append({"doc_name": doc_name, "chunk_id": f"{doc_name}#c{idx}", "text": piece})
            idx += 1
        start += max(1, chunk_size - overlap)
    return chunks


def _index_text(store, name: str, doc_type: str, text: str) -> Dict[str, object]:
    store["docs"] = [d for d in store["docs"] if d["name"] != name]
    store["chunks"] = [c for c in store["chunks"] if c["doc_name"] != name]
    new_chunks = _chunk_text(text, name)
    store["docs"].append({
        "name": name,
        "doc_type": doc_type or "reference",
        "chars": str(len(text)),
        "chunks": str(len(new_chunks)),
    })
    store["chunks"].extend(new_chunks)
    return {"name": name, "doc_type": doc_type, "chars": len(text), "chunks": len(new_chunks)}


def add_document(name: str, doc_type: str, content_bytes: bytes, is_pdf: bool = False, tenant: Optional[str] = None) -> Dict[str, object]:
    """Index a syllabus, template, or reference document into the current tenant's store."""
    text = extract_text(content_bytes, is_pdf)
    if not text:
        raise ValueError(f"No readable text found in '{name}'.")
    return add_text(name, doc_type, text, tenant)


def add_text(name: str, doc_type: str, text: str, tenant: Optional[str] = None) -> Dict[str, object]:
    return _index_text(_store(tenant), name, doc_type, text)


def remove_document(name: str, tenant: Optional[str] = None) -> None:
    store = _store(tenant)
    store["docs"] = [d for d in store["docs"] if d["name"] != name]
    store["chunks"] = [c for c in store["chunks"] if c["doc_name"] != name]


def clear_documents(tenant: Optional[str] = None) -> None:
    store = _store(tenant)
    store["docs"] = []
    store["chunks"] = []


def list_documents(tenant: Optional[str] = None) -> List[Dict[str, str]]:
    return list(_store(tenant)["docs"])


def retrieve_relevant_chunks(query: str, top_k: int = 4, tenant: Optional[str] = None) -> List[Dict[str, str]]:
    """Simple keyword-overlap retrieval over the current tenant's documents."""
    try:
        chunks = _store(tenant)["chunks"]
    except RuntimeError:
        return []
    if not chunks:
        return []
    tokens = {t for t in re.findall(r"[a-z0-9]{3,}", query.lower())}
    if not tokens:
        return chunks[:top_k]

    scored = []
    for ch in chunks:
        ch_tokens = set(re.findall(r"[a-z0-9]{3,}", ch["text"].lower()))
        overlap = len(tokens & ch_tokens)
        scored.append((overlap, ch))

    scored.sort(key=lambda item: item[0], reverse=True)
    # Return top_k even if overlap is 0 so uploaded syllabus is still grounded
    return [item[1] for item in scored[:top_k]]
