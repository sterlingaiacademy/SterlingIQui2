"""Finding real readings for teachers: papers (OpenAlex), background (Wikipedia) and an AI web overview.

    from features.references_service import search_papers, search_background, web_overview, cite, citation_text

Every source fails on its own: a slow or broken source returns an empty list with ok=False, so the page
still shows whatever else came back. Results are kept for 10 minutes (in memory, per server process).
Only the search text is ever sent out, with a generic User-Agent; nothing about the teacher.

Citations are built from structured metadata (never from AI text) in four styles: APA 7, Harvard
(Cite Them Right), MLA 9 and IEEE. A citation is a list of (text, italic) segments, so the same
citation can become plain text, safe HTML or a Word paragraph with real italics.
"""

from __future__ import annotations

import datetime as _dt
import html
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import requests

USER_AGENT = "SterlingIQ-FacultyPlatform/1.0"
HEADERS = {"User-Agent": USER_AGENT, "Accept": "application/json"}
TIMEOUT = (3.05, 7)          # connect, read (seconds)
CACHE_TTL = 600              # 10 minutes
CACHE_MAX = 300
STYLES = ("apa", "harvard", "mla", "ieee")
STYLE_LABELS = {"apa": "APA 7", "harvard": "Harvard", "mla": "MLA 9", "ieee": "IEEE"}

OPENALEX_URL = "https://api.openalex.org/works"
CROSSREF_URL = "https://api.crossref.org/works"  # fallback when OpenAlex is busy or down
WIKI_SEARCH_URL = "https://en.wikipedia.org/w/rest.php/v1/search/page"
WIKI_SUMMARY_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/"
OPENALEX_SELECT = ("id,doi,display_name,title,publication_year,authorships,primary_location,open_access,"
                   "best_oa_location,cited_by_count,abstract_inverted_index,type,biblio")
SKIP_TYPES = {"paratext", "erratum", "retraction", "dataset", "peer-review", "grant", "editorial"}


# ---------------------------------------------------------------- tiny cache

_cache: Dict[Any, Tuple[float, Any]] = {}
_cache_lock = threading.Lock()


def cache_get(key):
    with _cache_lock:
        hit = _cache.get(key)
        if hit and hit[0] > time.time():
            return hit[1]
        if hit:
            _cache.pop(key, None)
    return None


def cache_set(key, value):
    with _cache_lock:
        if len(_cache) >= CACHE_MAX:
            for k in sorted(_cache, key=lambda k: _cache[k][0])[: CACHE_MAX // 4]:
                _cache.pop(k, None)
        _cache[key] = (time.time() + CACHE_TTL, value)


def clear_cache():
    with _cache_lock:
        _cache.clear()


def clean_query(q: Any, limit: int = 200) -> str:
    return re.sub(r"\s+", " ", str(q or "")).strip()[:limit]


# ---------------------------------------------------------------- names

_PARTICLES = {"van", "von", "der", "den", "de", "del", "della", "da", "di", "du", "la", "le", "dos", "das", "ter", "ten", "bin", "al"}
_SUFFIXES = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv"}
_ORG_WORDS = re.compile(r"\b(organi[sz]ation|association|institute|university|council|society|committee|ministry|"
                        r"department|agency|foundation|group|consortium|bank|board|commission|centre|center|"
                        r"office|network|team|project|collaboration|wikipedia)\b", re.I)


def split_name(display: str) -> Dict[str, str]:
    """'Wagner A. Kamakura' -> {given: 'Wagner A.', family: 'Kamakura'}; organisations stay whole."""
    name = re.sub(r"\s+", " ", str(display or "")).strip().strip(",")
    if not name:
        return {"given": "", "family": "", "name": "", "org": False}
    if _ORG_WORDS.search(name):
        return {"given": "", "family": name, "name": name, "org": True}
    if "," in name:  # "Family, Given"
        fam, _, giv = name.partition(",")
        return {"given": giv.strip(), "family": fam.strip(), "name": f"{giv.strip()} {fam.strip()}".strip(), "org": False}
    parts = name.split(" ")
    suffix = ""
    if len(parts) > 2 and parts[-1].lower() in _SUFFIXES:
        suffix = parts.pop()
    if len(parts) == 1:
        return {"given": "", "family": parts[0], "name": name, "org": False, "suffix": suffix}
    i = len(parts) - 1
    while i > 1 and parts[i - 1].lower() in _PARTICLES:
        i -= 1
    given, family = " ".join(parts[:i]), " ".join(parts[i:])
    return {"given": given, "family": family, "name": name, "org": False, "suffix": suffix}


def initials(given: str, spaced: bool = True) -> str:
    """'Wagner A.' -> 'W. A.'; 'Jean-Paul' -> 'J.-P.'"""
    out = []
    for word in re.split(r"[\s.]+", given or ""):
        if not word:
            continue
        pieces = [p for p in word.split("-") if p]
        out.append("-".join(p[0].upper() + "." for p in pieces))
    return (" " if spaced else "").join(out)


def _person(a: Dict[str, str], style: str, first: bool = False) -> str:
    fam, giv, suf = a.get("family", ""), a.get("given", ""), a.get("suffix", "")
    if a.get("org") or not giv:
        return fam
    ini = initials(giv)
    if style in ("apa", "harvard"):
        s = f"{fam}, {ini}" if style == "apa" else f"{fam}, {initials(giv, spaced=False)}"
        return f"{s}, {suf}" if suf and style == "apa" else s
    if style == "mla":
        return f"{fam}, {giv}" if first else f"{giv} {fam}"
    if style == "ieee":
        return f"{ini} {fam}"
    return a.get("name") or fam


def _authors(authors: List[Dict[str, str]], style: str) -> str:
    a = [x for x in authors if x.get("family")]
    n = len(a)
    if n == 0:
        return ""
    if style == "apa":
        names = [_person(x, "apa") for x in a]
        if n == 1:
            return names[0]
        if n == 2:
            return f"{names[0]}, & {names[1]}" if not a[0].get("org") else f"{names[0]} & {names[1]}"
        if n <= 20:
            return ", ".join(names[:-1]) + ", & " + names[-1]
        return ", ".join(names[:19]) + ", . . . " + names[-1]
    if style == "harvard":
        names = [_person(x, "harvard") for x in a]
        if n == 1:
            return names[0]
        if n == 2:
            return f"{names[0]} and {names[1]}"
        if n == 3:
            return f"{names[0]}, {names[1]} and {names[2]}"
        return f"{names[0]} et al."
    if style == "mla":
        if n == 1:
            return _person(a[0], "mla", first=True)
        if n == 2:
            return f"{_person(a[0], 'mla', first=True)}, and {_person(a[1], 'mla')}"
        return f"{_person(a[0], 'mla', first=True)}, et al."
    if style == "ieee":
        names = [_person(x, "ieee") for x in a]
        if n == 1:
            return names[0]
        if n == 2:
            return f"{names[0]} and {names[1]}"
        if n <= 6:
            return ", ".join(names[:-1]) + ", and " + names[-1]
        return f"{names[0]} et al."
    return ", ".join(x.get("name", "") for x in a)


# ---------------------------------------------------------------- citations

Seg = Tuple[str, bool]  # (text, italic)

_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"]
_MLA_MONTHS = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."]
_IEEE_MONTHS = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "Jun.", "Jul.", "Aug.", "Sep.", "Oct.", "Nov.", "Dec."]


def _end(s: str, mark: str = ".") -> str:
    s = (s or "").strip()
    return s if not s or s[-1] in ".?!" else s + mark


def _doi_url(doi: str) -> str:
    return f"https://doi.org/{doi}" if doi else ""


def _pages(meta: Dict[str, Any]) -> str:
    return str(meta.get("pages") or "").replace("--", "–").replace("-", "–")


def _join(segs: List[Seg]) -> List[Seg]:
    out: List[Seg] = []
    for text, it in segs:
        if not text:
            continue
        if out and out[-1][1] == it:
            out[-1] = (out[-1][0] + text, it)
        else:
            out.append((text, it))
    # tidy doubled spaces / punctuation at joins
    return [(re.sub(r"\s{2,}", " ", t).replace("..", "."), it) for t, it in out]


def cite(meta: Dict[str, Any], style: str = "apa", today: Optional[_dt.date] = None) -> List[Seg]:
    """A reference-list entry as (text, italic) segments. Missing fields are simply left out."""
    style = style if style in STYLES else "apa"
    today = today or _dt.date.today()
    kind = meta.get("kind") or "paper"
    authors = meta.get("authors") or []
    title = re.sub(r"\s+", " ", str(meta.get("title") or "")).strip()
    title = re.sub(r"(?<!\.)\.\s*$", "", title) or "Untitled"  # styles add their own full stop
    year = str(meta.get("year") or "").strip()
    venue = str(meta.get("venue") or "").strip()
    vol, issue, pages = str(meta.get("volume") or ""), str(meta.get("issue") or ""), _pages(meta)
    doi = str(meta.get("doi") or "").strip()
    url = str(meta.get("url") or "").strip()
    link = _doi_url(doi) or url
    publisher = str(meta.get("publisher") or "").strip()
    is_book = meta.get("type") in ("book", "monograph") and kind == "paper"
    auth = _authors(authors, style)

    if kind == "web":  # web page (Wikipedia article, AI source)
        site = str(meta.get("site") or "").strip()
        if style == "apa":
            when = f"{_MONTHS[today.month - 1]} {today.day}, {today.year}"
            if site.lower() == "wikipedia":  # APA 7: Title. (n.d.). In Wikipedia. Retrieved <date>, from <url>
                return _join([(_end(title) + f" ({year or 'n.d.'}). In ", False), ("Wikipedia", True),
                              (f". Retrieved {when}, from {url}", False)])
            segs = [(f"{_end(auth)} ({year or 'n.d.'}). ", False), (_end(title), True), (" ", False)] if auth else \
                   [(_end(title), True), (f" ({year or 'n.d.'}). ", False)]
            if site:
                segs.append((_end(site) + " ", False))
            return _join(segs + [(url, False)])
        if style == "harvard":
            who = auth or site or title
            segs = [(f"{who} ({year or 'no date'}) ", False)]
            segs += [(title, True), (". ", False)] if who != title else []
            return _join(segs + [(f"Available at: {url} (Accessed: {today.day} {_MONTHS[today.month - 1]} {today.year}).", False)])
        if style == "mla":
            segs = [(_end(auth) + " ", False)] if auth else []
            segs += [(f"“{_end(title)}” ", False)]
            if site:
                segs += [(site, True), (", ", False)]
            return _join(segs + [(f"{url}. Accessed {today.day} {_MLA_MONTHS[today.month - 1]} {today.year}.", False)])
        segs = [(f"{auth}, ", False)] if auth else []
        segs += [(f"“{title},” ", False)]
        if site:
            segs += [(site, True), (". ", False)]
        return _join(segs + [(f"[Online]. Available: {url} (accessed {_IEEE_MONTHS[today.month - 1]} {today.day}, {today.year}).", False)])

    if style == "apa":
        segs: List[Seg] = []
        if auth:
            segs.append((f"{_end(auth)} ({year or 'n.d.'}). ", False))
            segs.append((_end(title) + " ", is_book))
        else:
            segs.append((_end(title) + " ", is_book))
            segs.append((f"({year or 'n.d.'}). ", False))
        if is_book:
            if publisher:
                segs.append((_end(publisher) + " ", False))
        elif venue:
            segs.append((venue, True))
            if vol:
                segs += [(", ", False), (vol, True)]
                if issue:
                    segs.append((f"({issue})", False))
            if pages:
                segs.append((f", {pages}", False))
            segs.append((". ", False))
        if link:
            segs.append((link, False))
        return _join(segs)

    if style == "harvard":
        who = auth or title
        segs = [(f"{who} ({year or 'no date'}) ", False)]
        if is_book:
            if who != title:
                segs += [(title, True), (". ", False)]
            if publisher:
                segs.append((_end(publisher) + " ", False))
        else:
            if who != title:
                segs.append((f"‘{title}’" + (", " if venue else ". "), False))
            if venue:
                segs.append((venue, True))
                if vol:
                    segs.append((f", {vol}" + (f"({issue})" if issue else ""), False))
                if pages:
                    segs.append((f", pp. {pages}", False))
                segs.append((". ", False))
        if doi:
            segs.append((f"Available at: {_doi_url(doi)}.", False))
        elif url:
            segs.append((f"Available at: {url} (Accessed: {today.day} {_MONTHS[today.month - 1]} {today.year}).", False))
        return _join(segs)

    if style == "mla":
        segs = [(_end(auth) + " ", False)] if auth else []
        if is_book:
            segs += [(_end(title), True), (" ", False)]
            if publisher:
                segs.append((f"{publisher}, ", False))
            segs.append((f"{year}." if year else "", False))
        else:
            segs.append((f"“{_end(title)}” ", False))
            bits = []
            if vol:
                bits.append(f"vol. {vol}")
            if issue:
                bits.append(f"no. {issue}")
            if year:
                bits.append(year)
            if pages:
                bits.append(f"pp. {pages}")
            if venue:
                segs += [(venue, True), (", " if bits else ". ", False)]
            if bits:
                segs.append((", ".join(bits) + ". ", False))
        if link:
            segs.append((" " + link + ".", False))
        return _join([(t.replace(". .", "."), i) for t, i in segs])

    # IEEE
    segs = [(f"{auth}, ", False)] if auth else []
    if is_book:
        segs += [(title, True), (". ", False)]
        if publisher:
            segs.append((f"{publisher}, ", False))
        segs.append((f"{year}." if year else "", False))
    else:
        segs.append((f"“{title},” ", False))
        if venue:
            segs += [(venue, True), (", ", False)]
        if vol:
            segs.append((f"vol. {vol}, ", False))
        if issue:
            segs.append((f"no. {issue}, ", False))
        if pages:
            segs.append((f"pp. {pages}, ", False))
        segs.append((f"{year or 'n.d.'}", False))
        segs.append((f", doi: {doi}." if doi else ".", False))
        if not doi and url:
            segs.append((f" [Online]. Available: {url}", False))
    return _join(segs)


def citation_text(segs: List[Seg]) -> str:
    return re.sub(r"\s{2,}", " ", "".join(t for t, _ in segs)).strip()


def citation_html(segs: List[Seg]) -> str:
    out = []
    for t, it in segs:
        e = html.escape(t, quote=True)
        out.append(f"<i>{e}</i>" if it else e)
    return "".join(out).strip()


def all_citations(meta: Dict[str, Any]) -> Dict[str, Dict[str, str]]:
    res = {}
    for s in STYLES:
        segs = cite(meta, s)
        res[s] = {"text": citation_text(segs), "html": citation_html(segs)}
    return res


# ---------------------------------------------------------------- OpenAlex (papers)

def reconstruct_abstract(inv: Optional[Dict[str, List[int]]]) -> str:
    if not isinstance(inv, dict) or not inv:
        return ""
    slots: Dict[int, str] = {}
    for word, positions in inv.items():
        for p in positions or []:
            if isinstance(p, int) and 0 <= p < 5000:
                slots[p] = word
    text = " ".join(slots[i] for i in sorted(slots))
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()
    return re.sub(r"^(abstract|summary)[\s:.\-–]+", "", text, flags=re.I)


def snippet(text: str, n: int = 260) -> str:
    text = (text or "").strip()
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(" ", 1)[0]
    return cut.rstrip(",;:.") + "…"


def _paper_from_work(w: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", str(w.get("display_name") or w.get("title") or "")))).strip()
    if not title or (w.get("type") or "") in SKIP_TYPES:
        return None
    authors = []
    for a in (w.get("authorships") or [])[:60]:
        nm = ((a.get("author") or {}).get("display_name") or a.get("raw_author_name") or "").strip()
        if nm:
            authors.append(split_name(nm))
    prim = w.get("primary_location") or {}
    src = prim.get("source") or {}
    best = w.get("best_oa_location") or {}
    oa = w.get("open_access") or {}
    biblio = w.get("biblio") or {}
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", str(w.get("doi") or ""), flags=re.I).strip()
    first, last = biblio.get("first_page") or "", biblio.get("last_page") or ""
    pages = f"{first}-{last}" if first and last and first != last else str(first or "")
    pdf = best.get("pdf_url") or prim.get("pdf_url") or ""
    free = bool(oa.get("is_oa"))
    free_url = pdf or oa.get("oa_url") or best.get("landing_page_url") or ""
    url = _doi_url(doi) or prim.get("landing_page_url") or w.get("id") or ""
    abstract = reconstruct_abstract(w.get("abstract_inverted_index"))
    meta = {
        "kind": "paper",
        "id": str(w.get("id") or "").rsplit("/", 1)[-1] or doi or title[:60],
        "type": w.get("type") or "article",
        "title": title,
        "authors": authors,
        "authorCount": len(w.get("authorships") or []),
        "year": w.get("publication_year") or "",
        "venue": (src.get("display_name") or prim.get("raw_source_name") or "").strip(),
        "publisher": (src.get("host_organization_name") or "").strip(),
        "volume": biblio.get("volume") or "",
        "issue": biblio.get("issue") or "",
        "pages": pages,
        "doi": doi,
        "url": url,
        "pdf": pdf if str(pdf).startswith("http") else "",
        "freeUrl": free_url if str(free_url).startswith("http") else "",
        "free": free,
        "citedBy": int(w.get("cited_by_count") or 0),
        "abstract": abstract[:3000],
        "snippet": snippet(abstract),
        "source": "OpenAlex",
    }
    meta["cite"] = all_citations(meta)
    return meta


def _openalex_params(query: str, recent: bool, free: bool, sort: str, limit: int, select: bool) -> Dict[str, Any]:
    filters = []
    if recent:
        filters.append(f"publication_year:>{_dt.date.today().year - 11}")
    if free:
        filters.append("open_access.is_oa:true")
    params: Dict[str, Any] = {"search": query, "per-page": max(1, min(limit + 4, 25))}
    if filters:
        params["filter"] = ",".join(filters)
    if sort == "cited":
        params["sort"] = "cited_by_count:desc"
    if select:
        params["select"] = OPENALEX_SELECT
    key = os.getenv("OPENALEX_API_KEY", "").strip()
    if key:
        params["api_key"] = key
    mailto = os.getenv("OPENALEX_MAILTO", "").strip()  # optional "polite pool" contact for the server operator
    if mailto:
        params["mailto"] = mailto
    return params


def search_papers(query: str, recent: bool = False, free: bool = False, sort: str = "relevance",
                  limit: int = 10) -> Dict[str, Any]:
    """{"ok", "papers": [...], "total"}. Never raises."""
    query = clean_query(query)
    sort = "cited" if sort == "cited" else "relevance"
    if not query:
        return {"ok": True, "papers": [], "total": 0}
    key = ("papers", query.lower(), bool(recent), bool(free), sort, limit)
    hit = cache_get(key)
    if hit is not None:
        return hit
    data = None
    try:
        for select in (True, False):  # if OpenAlex ever rejects the field list, ask for everything
            resp = requests.get(OPENALEX_URL, params=_openalex_params(query, recent, free, sort, limit, select),
                                headers=HEADERS, timeout=TIMEOUT)
            if resp.status_code == 200:
                data = resp.json()
                break
            if resp.status_code != 400:
                break
    except (requests.RequestException, ValueError):
        data = None
    if not isinstance(data, dict):
        # OpenAlex rate-limits anonymous searches when it is busy; Crossref still gives real papers.
        # ("Free to read" can't be checked there, so that filter stays an honest "couldn't search".)
        out = None if free else search_crossref(query, recent, sort, limit)
        if out is None:
            return {"ok": False, "papers": [], "total": 0}
        cache_set(key, out)
        return out
    papers = []
    for w in data.get("results") or []:
        p = _paper_from_work(w) if isinstance(w, dict) else None
        if p:
            papers.append(p)
        if len(papers) >= limit:
            break
    out = {"ok": True, "papers": papers, "total": int((data.get("meta") or {}).get("count") or len(papers))}
    cache_set(key, out)
    return out


CROSSREF_TYPES = {"journal-article": "article", "book-chapter": "book-chapter", "book": "book", "monograph": "book",
                  "edited-book": "book", "reference-book": "book", "proceedings-article": "article", "report": "report",
                  "reference-entry": "book-chapter", "posted-content": "preprint", "dissertation": "dissertation"}


def _paper_from_crossref(w: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    kind = CROSSREF_TYPES.get(str(w.get("type") or ""))
    title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", " ".join(w.get("title") or [])))).strip()
    if not kind or not title:
        return None
    authors = []
    for a in (w.get("author") or [])[:60]:
        nm = " ".join(x for x in (a.get("given"), a.get("family")) if x).strip() or (a.get("name") or "").strip()
        if nm:
            authors.append(split_name(nm))
    parts = ((w.get("issued") or {}).get("date-parts") or [[None]])[0] or [None]
    doi = str(w.get("DOI") or "").strip()
    abstract = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(w.get("abstract") or "")))).strip()
    abstract = re.sub(r"^(abstract|summary)\s*[:.]?\s*", "", abstract, flags=re.I)
    meta = {
        "kind": "paper",
        "id": doi or title[:60],
        "type": kind,
        "title": title,
        "authors": authors,
        "authorCount": len(w.get("author") or []),
        "year": parts[0] or "",
        "venue": ((w.get("container-title") or [""])[0] or "").strip(),
        "publisher": str(w.get("publisher") or "").strip(),
        "volume": str(w.get("volume") or ""),
        "issue": str(w.get("issue") or ""),
        "pages": str(w.get("page") or ""),
        "doi": doi,
        "url": _doi_url(doi) or str(w.get("URL") or ""),
        "pdf": "",
        "freeUrl": "",
        "free": False,
        "citedBy": int(w.get("is-referenced-by-count") or 0),
        "abstract": abstract[:3000],
        "snippet": snippet(abstract),
        "source": "Crossref",
    }
    meta["cite"] = all_citations(meta)
    return meta


def search_crossref(query: str, recent: bool = False, sort: str = "relevance", limit: int = 10) -> Optional[Dict[str, Any]]:
    """Same shape as search_papers, from Crossref. None if Crossref can't be reached either."""
    params: Dict[str, Any] = {"query.bibliographic": query, "rows": max(1, min(limit + 6, 30)),
                              "select": "DOI,title,author,container-title,issued,volume,issue,page,type,"
                                        "is-referenced-by-count,abstract,publisher,URL"}
    if recent:
        params["filter"] = f"from-pub-date:{_dt.date.today().year - 10}"
    if sort == "cited":
        params["sort"], params["order"] = "is-referenced-by-count", "desc"
    mailto = os.getenv("OPENALEX_MAILTO", "").strip()
    if mailto:
        params["mailto"] = mailto
    try:
        resp = requests.get(CROSSREF_URL, params=params, headers=HEADERS, timeout=TIMEOUT)
        if resp.status_code != 200:
            return None
        msg = (resp.json() or {}).get("message") or {}
    except (requests.RequestException, ValueError):
        return None
    papers = []
    for w in msg.get("items") or []:
        p = _paper_from_crossref(w) if isinstance(w, dict) else None
        if p:
            papers.append(p)
        if len(papers) >= limit:
            break
    return {"ok": True, "papers": papers, "total": int(msg.get("total-results") or len(papers))}


# ---------------------------------------------------------------- Wikipedia (background)

def _wiki_summary(key: str) -> Dict[str, Any]:
    try:
        resp = requests.get(WIKI_SUMMARY_URL + quote(key, safe=""), headers=HEADERS, timeout=TIMEOUT)
        if resp.status_code == 200:
            return resp.json() or {}
    except (requests.RequestException, ValueError):
        pass
    return {}


def search_background(query: str, limit: int = 4) -> Dict[str, Any]:
    """{"ok", "items": [{title, description, summary, thumbnail, url, cite}]}. Never raises."""
    query = clean_query(query)
    if not query:
        return {"ok": True, "items": []}
    key = ("wiki", query.lower(), limit)
    hit = cache_get(key)
    if hit is not None:
        return hit
    try:
        resp = requests.get(WIKI_SEARCH_URL, params={"q": query, "limit": limit}, headers=HEADERS, timeout=TIMEOUT)
        pages = resp.json().get("pages") if resp.status_code == 200 else None
    except (requests.RequestException, ValueError, AttributeError):
        pages = None
    if not isinstance(pages, list):
        return {"ok": False, "items": []}
    pages = [p for p in pages if isinstance(p, dict) and p.get("key")][:limit]
    summaries: List[Dict[str, Any]] = [{} for _ in pages]
    top = pages[:3]
    if top:
        with ThreadPoolExecutor(max_workers=len(top)) as ex:
            for i, s in enumerate(ex.map(lambda p: _wiki_summary(p["key"]), top)):
                summaries[i] = s if isinstance(s, dict) else {}
    items = []
    for p, s in zip(pages, summaries):
        if s.get("type") == "disambiguation":
            continue
        excerpt = html.unescape(re.sub(r"<[^>]+>", "", str(p.get("excerpt") or "")))
        summary = re.sub(r"\s+", " ", str(s.get("extract") or "")).strip() or (excerpt + "…" if excerpt else "")
        thumb = (s.get("thumbnail") or {}).get("source") or ("https:" + p["thumbnail"]["url"]
                                                              if isinstance(p.get("thumbnail"), dict) and str(p["thumbnail"].get("url", "")).startswith("//") else "")
        url = ((s.get("content_urls") or {}).get("desktop") or {}).get("page") or f"https://en.wikipedia.org/wiki/{quote(p['key'])}"
        meta = {
            "kind": "web",
            "id": "wiki:" + str(p.get("key")),
            "title": str(s.get("title") or p.get("title") or "").strip(),
            "description": str(s.get("description") or p.get("description") or "").strip(),
            "summary": snippet(summary, 420),
            "thumbnail": thumb if str(thumb).startswith("https://") else "",
            "url": url,
            "site": "Wikipedia",
            "authors": [],
            "year": "",
            "source": "Wikipedia",
        }
        meta["cite"] = all_citations(meta)
        items.append(meta)
    out = {"ok": True, "items": items}
    cache_set(key, out)
    return out


def search_all(query: str, recent: bool = False, free: bool = False, sort: str = "relevance") -> Dict[str, Any]:
    """Papers and background together, fetched in parallel."""
    with ThreadPoolExecutor(max_workers=2) as ex:
        fp = ex.submit(search_papers, query, recent, free, sort)
        fb = ex.submit(search_background, query)
        papers, background = fp.result(), fb.result()
    return {"papers": papers, "background": background}


# ---------------------------------------------------------------- AI web overview

WEB_SYSTEM = (
    "You help college teachers in India prepare classes. Search the web, then write a short, plain-English "
    "overview of the topic for a teacher: 2 short paragraphs (about 120 words in total), then 3 to 5 bullet "
    "points with key facts, recent developments or good examples (Indian examples where they fit). "
    "Use simple words. Do not put URLs or a source list in your answer; the sources are shown separately. "
    "If facts are uncertain, say so briefly. No preamble."
)


def web_overview(query: str, ask_with_web) -> Dict[str, Any]:
    """Uses features.ai.ask_ai_with_web (passed in so tests can patch it). Raises AINotReady when AI can't run."""
    query = clean_query(query)
    key = ("web", query.lower())
    hit = cache_get(key)
    if hit is not None:
        return hit
    res = ask_with_web(WEB_SYSTEM, f"Topic: {query}")
    answer = str(res.get("reply") or "").strip()
    answer = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1", answer)  # keep link text only
    sources = []
    for i, s in enumerate(res.get("sources") or [], start=1):
        url = str(s.get("url") or "")
        if not url.startswith(("http://", "https://")):
            continue
        site = re.sub(r"^www\.", "", re.sub(r"^https?://([^/]+).*$", r"\1", url))
        title = str(s.get("title") or site).strip()
        meta = {"kind": "web", "id": f"web:{url[:180]}", "title": title, "url": url, "site": site,
                "authors": [], "year": "", "source": "Web"}
        meta["cite"] = all_citations(meta)
        meta["n"] = len(sources) + 1
        sources.append(meta)
    out = {"answer": answer, "sources": sources, "web": bool(res.get("web"))}
    cache_set(key, out)
    return out


# ---------------------------------------------------------------- reading list export

def sort_for_style(items: List[Dict[str, Any]], style: str) -> List[Dict[str, Any]]:
    if style == "ieee":
        return list(items)  # numbered in the teacher's order
    return sorted(items, key=lambda m: citation_text(cite(m, style)).lower().lstrip("“‘\"'"))


def clean_item(raw: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Accept an item sent back by the page; keep only the fields citations use."""
    if not isinstance(raw, dict):
        return None
    title = clean_query(raw.get("title"), 500)
    if not title:
        return None
    authors = []
    for a in (raw.get("authors") or [])[:60]:
        if isinstance(a, dict) and (a.get("family") or a.get("name")):
            authors.append({k: clean_query(a.get(k), 120) for k in ("given", "family", "name", "suffix")} | {"org": bool(a.get("org"))})
            if not authors[-1]["family"]:
                authors[-1] = split_name(authors[-1]["name"])
        elif isinstance(a, str) and a.strip():
            authors.append(split_name(a))
    url = clean_query(raw.get("url"), 600)
    item = {
        "kind": "web" if raw.get("kind") == "web" else "paper",
        "type": clean_query(raw.get("type"), 40),
        "title": title,
        "authors": authors,
        "year": clean_query(raw.get("year"), 10),
        "venue": clean_query(raw.get("venue"), 300),
        "publisher": clean_query(raw.get("publisher"), 200),
        "volume": clean_query(raw.get("volume"), 20),
        "issue": clean_query(raw.get("issue"), 20),
        "pages": clean_query(raw.get("pages"), 30),
        "doi": clean_query(raw.get("doi"), 200),
        "url": url if url.startswith(("http://", "https://")) else "",
        "site": clean_query(raw.get("site"), 120),
        "note": clean_query(raw.get("note"), 500),
    }
    return item


# ---------------------------------------------------------------- Word helpers (shared with the rubric export)

def add_letterhead(doc, branding: Optional[Dict[str, Any]] = None) -> None:
    """College name (and logo, when the teacher keeps it on) at the top of a python-docx Document."""
    import io

    from docx.shared import Pt, RGBColor

    b = branding or {}
    college = str(b.get("college") or "").strip()
    line = str(b.get("letterhead_line") or "").strip()
    if not college and not b.get("logo_png"):
        return
    p = doc.add_paragraph()
    if b.get("logo_png"):
        try:
            from docx.shared import Cm
            p.add_run().add_picture(io.BytesIO(b["logo_png"]), height=Cm(1.2))
            p.add_run("  ")
        except Exception:  # a broken logo must never stop the export
            pass
    if college:
        r = p.add_run(college)
        r.bold = True
        r.font.size = Pt(12)
        try:
            r.font.color.rgb = RGBColor.from_string(str(b.get("color") or "#1F4E9A").lstrip("#").upper())
        except ValueError:
            pass
    if line:
        r = doc.add_paragraph().add_run(line)
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0x6B, 0x73, 0x85)


def safe_branding() -> Dict[str, Any]:
    try:
        from saas.branding import export_branding
        return export_branding() or {}
    except Exception:
        return {}
