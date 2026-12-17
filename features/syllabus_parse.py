"""Reading a syllabus: file -> text -> {subject, code, programme, semester, outcomes, units, textbooks, references}.

Two readers, same output shape:
  * `ai_parse(text)`        the AI (features/ai.py ask_ai_json) with the instruction in `build_instruction()`
  * `heuristic_parse(text)` plain code for typical Indian university syllabi; works with no AI key

`read_syllabus(text)` uses the AI when it is available and falls back to the heuristic otherwise,
returning (syllabus, read_by, ai_status). Everything goes through `clean_syllabus`, which caps sizes
and fixes types, so the API and the database only ever see the validated shape.

Also here (pure functions, easy to test): `build_plan` (semester teaching plan) and the Word / Excel
exporters for that plan.
"""

from __future__ import annotations

import io
import math
import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

from features.ai import AINotReady, ask_ai_json

# ---------------------------------------------------------------- limits

MAX_TEXT_CHARS = 120_000      # text kept from an upload / paste
AI_TEXT_CHARS = 28_000        # text sent to the AI (syllabi are short; this covers 10+ pages)
MAX_UNITS = 30
MAX_TOPICS = 60
MAX_OUTCOMES = 30
MAX_BOOKS = 25
TOPIC_CHARS = 200
TITLE_CHARS = 200
OUTCOME_CHARS = 500
BOOK_CHARS = 300

ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}


def roman_to_int(s: str) -> Optional[int]:
    s = (s or "").strip().lower()
    if not s or any(ch not in ROMAN for ch in s):
        return None
    total, prev = 0, 0
    for ch in reversed(s):
        v = ROMAN[ch]
        total = total - v if v < prev else total + v
        prev = max(prev, v)
    return total if 0 < total < 200 else None


def norm_number(raw: Any, fallback: int) -> str:
    """'II' -> '2', '3' -> '3', '' -> str(fallback)."""
    s = str(raw if raw is not None else "").strip().strip(".:-)( ")
    s = re.sub(r"^(?:unit|module|chapter|block)\s*[-:.]?\s*", "", s, flags=re.I)
    if s.isdigit():
        return str(int(s))
    r = roman_to_int(s)
    if r:
        return str(r)
    return s[:6] if s else str(fallback)


# ---------------------------------------------------------------- text helpers

_SMALL_WORDS = {"a", "an", "and", "as", "at", "by", "for", "in", "of", "on", "or", "the", "to", "with", "vs", "via"}
_KEEP_UPPER = {"IT", "HR", "AI", "ML", "IOT", "ERP", "CRM", "SQL", "GST", "UPI", "RBI", "SEBI", "IPO", "ROI", "SWOT",
               "PESTLE", "STP", "B2B", "B2C", "FMCG", "CSR", "TQM", "JIT", "HRM", "HRD", "OB", "ICT", "API", "ESG",
               "MBA", "BBA", "BCA", "MCA", "CPU", "OS", "DBMS", "LAN", "WAN", "TCP", "IP", "CO", "PO", "UGC", "NEP",
               "MSME", "GDP", "WTO", "IMF", "FDI", "EOQ", "ABC", "PERT", "CPM", "BEP", "NPV", "IRR", "CAPM", "LPP"}


def smart_title(s: str) -> str:
    """ALL CAPS headings read badly on cards: 'INTRODUCTION TO MARKETING' -> 'Introduction to Marketing'."""
    letters = [c for c in s if c.isalpha()]
    if not letters or sum(c.isupper() for c in letters) / len(letters) < 0.8:
        return s
    words = []
    for i, w in enumerate(s.split()):
        bare = re.sub(r"[^A-Za-z0-9]", "", w)
        if bare.upper() in _KEEP_UPPER or (len(bare) <= 4 and roman_to_int(bare) and bare.upper() == bare and i > 0 and len(bare) > 1):
            words.append(w)
        elif i > 0 and w.lower() in _SMALL_WORDS:
            words.append(w.lower())
        else:
            words.append(w[:1].upper() + w[1:].lower())
    return " ".join(words)


def clip(s: Any, n: int) -> str:
    s = re.sub(r"\s+", " ", str(s if s is not None else "")).strip()
    if len(s) <= n:
        return s
    cut = s[:n].rsplit(" ", 1)[0]
    return (cut or s[:n]).rstrip(" ,;:-") + "…"


def _cap_first(s: str) -> str:
    return s[:1].upper() + s[1:] if s else s


def normalize_text(text: str) -> str:
    t = (text or "").replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ").replace("\t", "  ")
    t = t.replace("–", "-").replace("—", "-").replace("‒", "-").replace("−", "-")
    t = t.replace("•", "•").replace("", "•").replace("●", "•").replace("▪", "•").replace("", "•")
    t = t.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    t = re.sub(r"^\s*\[Page \d+\]\s*$", "", t, flags=re.M)        # markers from rag_store.extract_text
    t = re.sub(r"^\s*(?:page\s*)?\d{1,3}\s*(?:of\s*\d{1,3})?\s*$", "", t, flags=re.M | re.I)  # bare page numbers
    t = re.sub(r"[ \f\v]+\n", "\n", t)
    return t[:MAX_TEXT_CHARS]


# ---------------------------------------------------------------- reading files

def extract_upload_text(filename: str, content: bytes) -> str:
    """PDF, DOCX or plain text -> text. Raises ValueError with a plain message when unreadable."""
    name = (filename or "").lower()
    if name.endswith(".pdf") or content[:5] == b"%PDF-":
        from platform_core.rag_store import extract_text
        try:
            text = extract_text(content, True)
        except Exception as exc:  # pypdf raises many types for damaged files
            raise ValueError("We couldn't open that PDF. Try another copy, or paste the text instead.") from exc
        if not text.strip():
            raise ValueError("That PDF has no readable text (it may be a scan). Please paste the text instead.")
        return text
    if name.endswith(".docx") or content[:2] == b"PK":
        return _docx_text(content)
    if name.endswith(".doc"):
        raise ValueError("Old .doc files can't be read. Save it as .docx or PDF, or paste the text.")
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return content.decode(enc)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="ignore")


_NUMERAL_CELL = re.compile(r"^(?:(?:unit|module|chapter)\s*[-:.]?\s*)?([ivxl]{1,6}|\d{1,2})\.?$", re.I)
_HOURS_CELL = re.compile(r"^(\d{1,3})\s*(?:hrs?\.?|hours?|periods?|l)?$", re.I)


def _docx_text(content: bytes) -> str:
    """Paragraphs and tables in document order. Table rows that look like 'I | Content | 10' become
    'Unit I Content (10 Hrs)' so the same line reader handles tabular syllabi."""
    try:
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph
        doc = Document(io.BytesIO(content))
    except Exception as exc:
        raise ValueError("We couldn't open that Word file. Save it again as .docx or PDF, or paste the text.") from exc

    lines: List[str] = []

    def table_lines(tbl) -> None:
        for row in tbl.rows:
            cells, seen = [], set()
            for cell in row.cells:
                key = id(cell._tc)
                if key in seen:  # merged cells repeat
                    continue
                seen.add(key)
                txt = "\n".join(p.text for p in cell.paragraphs).strip()
                for inner in cell.tables:
                    table_lines(inner)
                if txt:
                    cells.append(txt)
            if not cells:
                continue
            first = _NUMERAL_CELL.match(cells[0].strip())
            if first and len(cells) >= 2:
                rest = cells[1:]
                hours = ""
                if len(rest) >= 2 and _HOURS_CELL.match(rest[-1].strip()):
                    hours = f" ({_HOURS_CELL.match(rest[-1].strip()).group(1)} Hrs)"
                    rest = rest[:-1]
                head, *body = rest
                head_lines = head.split("\n")
                lines.append(f"Unit {first.group(1)} {head_lines[0]}{hours}")
                lines.extend(head_lines[1:])
                for b in body:
                    lines.extend(b.split("\n"))
            else:
                lines.append(" | ".join(c.replace("\n", " ") if i else c for i, c in enumerate(cells)))

    body = doc.element.body
    for child in body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            lines.append(Paragraph(child, doc).text)
        elif tag == "tbl":
            table_lines(Table(child, doc))
    text = "\n".join(lines).strip()
    if not text:
        raise ValueError("That Word file looks empty. Please paste the text instead.")
    return text


# ---------------------------------------------------------------- the heuristic reader

UNIT_RE = re.compile(
    r"^\s*(?:[•*\-]\s*)?(?P<kind>unit|module|chapter|block)(?![a-z])\s*(?:no\.?|number)?\s*[-:.]?\s*"
    r"(?P<num>[ivxl]{1,6}|\d{1,2})(?![a-z0-9])(?!\.\d)\s*(?P<rest>.*)$", re.I)
HOURS_RE = re.compile(
    r"[(\[]?\s*(?:(?:no\.?\s*of\s*)?(?:teaching\s*)?(?:hours|hrs|periods|lectures|sessions)\s*[:\-=]?\s*(?P<a>\d{1,3})"
    r"|(?P<b>\d{1,3})\s*(?:hours|hrs?|periods|lectures|sessions|l)\b\.?)\s*[)\]]?", re.I)
TOTAL_HOURS_RE = re.compile(r"^\s*(?:total|grand total)\b.*\b(?:hours|hrs|periods|lectures)\b", re.I)
CO_RE = re.compile(r"^\s*(?:[•*\-]\s*)?(?:CO|C\.O\.|CLO|LO)\s*[-.]?\s*(?P<n>\d{1,2})\s*[:.)\-|]?\s*(?P<text>.*)$", re.I)
BULLET_RE = re.compile(r"^\s*(?:[•*▪◦➢►✓\-]|\(?[a-z]\)|\(?\d{1,2}(?:\.\d{1,2})*[.)]|\d{1,2}\.\d{1,2})\s+", re.I)

SECTION_RES = [
    ("outcomes", re.compile(r"^\s*(?:course|learning|programme specific)?\s*(?:outcomes?|cos?)\s*(?:\(\s*cos?\s*\))?\s*[:\-]?\s*$|"
                            r"^\s*(?:course|learning)\s+outcomes?\b", re.I)),
    ("textbooks", re.compile(r"^\s*(?:(?:recommended|prescribed|essential|core)\s+)?(?:text\s*-?\s*books?|textbooks?|essential\s+readings?|prescribed\s+(?:books?|readings?))\b", re.I)),
    ("references", re.compile(r"^\s*(?:reference\s*books?|references?|suggested\s+(?:books?|readings?)|further\s+readings?|"
                              r"additional\s+readings?|reference\s+materials?|recommended\s+(?:books?|readings?))\b", re.I)),
    ("other", re.compile(r"^\s*(?:course\s+objectives?|objectives?|web\s*(?:resources|links|references)|online\s+resources|"
                         r"e-?resources|journals?|evaluation|assessment|internal\s+assessment|mapping|co\s*-?\s*po|"
                         r"pedagogy|teaching\s+methods?|question\s+paper\s+pattern|scheme\s+of\s+(?:examination|evaluation)|"
                         r"course\s+description|pre-?requisites?|practical|lab(?:oratory)?\s+(?:work|exercises?)|"
                         r"skill\s+development|activities)\b", re.I)),
]

PROGRAMMES = ["PGDM", "MBA", "BBA", "BBM", "B.Com", "M.Com", "BCA", "MCA", "B.Sc", "M.Sc", "B.Tech", "M.Tech", "B.E.", "M.E.",
              "B.A.", "M.A.", "BA", "MA", "B.Ed", "M.Ed", "LLB", "B.Pharm", "M.Pharm", "Ph.D"]


def _section_of(line: str) -> Optional[Tuple[str, str]]:
    """('textbooks', 'rest of line') when the line is a section heading."""
    s = line.strip()
    if len(s) > 120:
        return None
    for name, rx in SECTION_RES:
        m = rx.match(s)
        if m:
            rest = s[m.end():].strip(" :-|")
            # "References" followed by a long sentence is still a heading only if it starts the line cleanly
            return name, rest
    return None


def _pull_hours(s: str) -> Tuple[str, Optional[int]]:
    m = None
    for m_ in HOURS_RE.finditer(s):
        m = m_  # last mention wins ("Unit 2 ... (12 Hrs)")
    if not m:
        return s, None
    val = int(m.group("a") or m.group("b"))
    if not 0 < val <= 200:
        return s, None
    out = (s[:m.start()] + " " + s[m.end():]).strip()
    out = re.sub(r"\s*[|]\s*$", "", out)
    return re.sub(r"\s{2,}", " ", out).strip(" -:|,;"), val


def _split_title(rest: str) -> Tuple[str, str]:
    """Unit heading remainder -> (title, content that follows the title on the same line)."""
    rest = rest.strip(" -:.|)")
    if not rest:
        return "", ""
    # "INTRODUCTION TO MARKETING Marketing - meaning, ..." : leading run of caps words is the title
    m = re.match(r"^((?:[A-Z0-9&/(),'-]{2,}|[A-Z]|AND|OF|TO|IN|&)(?:\s+(?:[A-Z0-9&/(),'-]{2,}|[A-Z]|&))*)\s+(?=[A-Z][a-z])", rest)
    if m and len(m.group(1)) >= 6 and len(rest) - len(m.group(1)) > 10:
        return m.group(1).strip(" -:,"), rest[m.end():]
    # "Title: content" / "Title - content"
    m = re.match(r"^(.{3,90}?)\s*(?::|\s-\s|\s\|\s)\s*(.+)$", rest)
    if m and (len(m.group(2)) > 25 or "," in m.group(2) or ";" in m.group(2)):
        return m.group(1), m.group(2)
    if len(rest) > 90 and ("," in rest or ";" in rest):
        return "", rest  # whole line is content; title comes from the first topic
    return rest, ""


def _split_commas(s: str) -> List[str]:
    """Split on commas that are not inside brackets."""
    out, depth, cur = [], 0, []
    for ch in s:
        if ch in "([{":
            depth += 1
        elif ch in ")]}" and depth:
            depth -= 1
        if ch == "," and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return [p.strip() for p in out if p.strip()]


_SENTENCE_SPLIT = re.compile(r"(?<!\be\.g)(?<!\bi\.e)(?<!\bviz)(?<!\betc)(?<!\bvs)(?<!\bno)(?<!\b[A-Z])\.\s+(?=[A-Z(])")


def topics_from_text(body: str) -> List[str]:
    """Free text of one unit -> short topic strings."""
    body = re.sub(r"[ \t]+", " ", body).strip()
    if not body:
        return []
    segments: List[str] = []
    for part in re.split(r"\s*[;•]\s*|\s*\n\s*", body):
        segments.extend(p for p in _SENTENCE_SPLIT.split(part) if p.strip())
    topics: List[str] = []
    for seg in segments:
        seg = seg.strip(" .,:;-|")
        if not seg:
            continue
        head_m = re.match(r"^([^,:()]{2,60}?)\s*(?:\s-\s|:)\s*(.+)$", seg)
        if head_m and len(head_m.group(1).split()) <= 7:
            head, tail = head_m.group(1).strip(), head_m.group(2).strip()
            items = _split_commas(tail)
            if len(tail) <= 70 or len(items) <= 1:
                topics.append(f"{head} - {tail}" if head else tail)
            else:
                topics.append(head)
                topics.extend(items)
            continue
        items = _split_commas(seg)
        # "Nature, scope and objectives of financial management" reads as one topic
        joined = (len(items) > 1 and len(seg) <= 90 and re.search(r"\b(?:of|in|for)\b", items[-1])
                  and all(len(i.split()) <= 2 for i in items[:-1]))
        if len(items) > 1 and not joined and all(len(i.split()) <= 9 for i in items):
            # "Marketing mix, 4Ps and 7Ps" style lists
            topics.extend(items)
        else:
            topics.append(seg)
    return _clean_topics(topics)


def _clean_topics(items: List[Any]) -> List[str]:
    out, seen = [], set()
    for t in items:
        s = re.sub(r"\s+", " ", str(t or "")).strip(" .,:;-|•*\"'")
        s = re.sub(r"^(?:and|or)\s+", "", s, flags=re.I)
        if len(s) < 2 or re.fullmatch(r"[\d\W]+", s):
            continue
        s = _cap_first(clip(s, TOPIC_CHARS))
        key = s.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
        if len(out) >= MAX_TOPICS:
            break
    return out


def _programme_in(s: str) -> str:
    for p in PROGRAMMES:
        rx = r"(?<![A-Za-z.])" + re.escape(p).replace(r"\.", r"\.?\s?") + r"(?![A-Za-z])"
        if re.search(rx, s):
            return p
    return ""


def _header_fields(lines: List[str]) -> Dict[str, str]:
    head = [ln.strip() for ln in lines[:40] if ln.strip()]
    blob = "\n".join(head)
    out = {"subject": "", "code": "", "programme": "", "semester": ""}
    stop = r"(?=\s{2,}|\s*\||\s+(?:course|subject|paper)\s*code\b|\s+code\s*[:\-]|\s+semester\b|\s+credits?\b|\s+programme\b|$)"

    cands = [re.search(r"(?:course|subject|paper)\s*(?:title|name)\s*[:\-]\s*(.+?)" + stop, blob, re.I | re.M),
             re.search(r"(?:^|\s{2,}|\|\s*)(?:subject|paper)\s*[:\-]\s*(.+?)" + stop, blob, re.I | re.M),
             re.search(r"(?:^|\s{2,}|\|\s*)course\s*[:\-]\s*(.+?)" + stop, blob, re.I | re.M)]
    for m in cands:
        if not m:
            continue
        val = m.group(1).strip(" :-|")
        if _programme_in(val) and len(val) <= 12:
            out["programme"] = out["programme"] or _programme_in(val)
            continue
        out["subject"] = val
        break

    m = re.search(r"(?:course|subject|paper)\s*code\s*[:\-]?\s*([A-Z0-9][A-Z0-9 ./\-]{1,18}[A-Z0-9])", blob, re.I)
    if m:
        out["code"] = m.group(1).split("  ")[0].strip()
    else:
        m = re.search(r"\b([A-Z]{2,6}\s?-?\s?\d{1,4}(?:\.\d{1,2})?[A-Z]?)(?![\w.])", blob)
        if m and not re.match(r"^(?:CO|PO|PSO|UNIT|SEM)\s?\d", m.group(1), re.I):
            out["code"] = m.group(1).strip()

    m = re.search(r"\bsem(?:ester)?\s*[:\-]?\s*([IVX]{1,4}|\d{1,2})\b", blob, re.I) or \
        re.search(r"\b([IVX]{1,4}|\d{1,2})\s*(?:st|nd|rd|th)?\s+sem(?:ester)?\b", blob, re.I)
    if m:
        out["semester"] = m.group(1).upper()

    m = re.search(r"\b(?:programme|program|class|degree)\s*(?:name)?\s*[:\-]\s*(.+?)" + stop, blob, re.I | re.M)
    if m:
        out["programme"] = m.group(1).strip(" :-|")[:60]
    elif not out["programme"]:
        out["programme"] = _programme_in(blob)

    if not out["subject"]:
        for ln in head[:10]:
            if UNIT_RE.match(ln.strip()):
                break  # the course title comes before the units; below them are topics
            # "FINANCIAL MANAGEMENT (BBA Semester IV) Course Code: BBA401" -> "FINANCIAL MANAGEMENT"
            s = re.split(r"\s*[(\[|]|\s+(?:course|subject|paper)\s*code\b|\s+code\s*[:\-]|\s+sem(?:ester)?\b|\s+credits?\b",
                         ln, maxsplit=1, flags=re.I)[0].strip(" :-|–—")
            if _programme_in(s) and len(s) <= 14:
                continue  # "B.Com (Hons) – Semester 4" is the programme line, not the course title
            if (5 <= len(s) <= 90 and not UNIT_RE.match(s) and not CO_RE.match(s) and not _section_of(s)
                    and not re.search(r"universit|college|institute|school of|department|syllabus|semester|credits|"
                                      r"code|scheme|curriculum|regulation|programme|batch|academic year|marks", s, re.I)):
                out["subject"] = s
                break
    if out["code"] and out["subject"]:
        out["subject"] = out["subject"].replace(out["code"], "").strip(" :-|()")
    out["subject"] = smart_title(out["subject"])
    return out


def _book_items(lines: List[str]) -> List[str]:
    items: List[str] = []
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        starts_new = bool(BULLET_RE.match(s)) or not items
        s = BULLET_RE.sub("", s).strip()
        if not s:
            continue
        if starts_new or (s[:1].isupper() and items and items[-1].endswith((".", ")"))):
            items.append(s)
        else:
            items[-1] = f"{items[-1]} {s}"
    return items


def _join_wrapped(body: List[str]) -> str:
    """Unit body lines -> text where each item is on its own line. A line that continues a sentence
    (previous line ends mid-phrase, or this one starts in lower case) is joined to the previous line;
    blank lines and bullets always start a new item."""
    out: List[str] = []
    for ln in body:
        if ln == "":
            if out and out[-1] != "":
                out.append("")
            continue
        bullet = ln.startswith("\n")
        ln = ln.strip()
        if not ln:
            continue
        prev = out[-1] if out else ""
        if (not bullet and prev and (ln[:1].islower() or prev.endswith((",", "-", "&")) or
                                     re.search(r"\b(?:and|or|of|the|to|in|for|with)$", prev, re.I))):
            out[-1] = f"{prev} {ln}"
        else:
            out.append(ln)
    return "\n".join(x for x in out if x)


def heuristic_parse(text: str) -> Dict[str, Any]:
    """Code-only reader for Unit/Module/Chapter syllabi with CO lines and book lists."""
    t = normalize_text(text)
    lines = t.split("\n")
    header = _header_fields(lines)

    units: List[Dict[str, Any]] = []
    outcomes: List[Dict[str, str]] = []
    books: Dict[str, List[str]] = {"textbooks": [], "references": []}
    section = "header"
    cur: Optional[Dict[str, Any]] = None
    loose: List[str] = []  # content lines when the syllabus has no unit headings

    def close_unit():
        nonlocal cur
        if cur is None:
            return
        title = cur["title"]
        topics = topics_from_text(_join_wrapped(cur["body"]))
        if not title and topics:
            title = topics[0]
        cur_out = {"number": cur["number"], "title": smart_title(title) or f"Unit {cur['number']}",
                   "hours": cur["hours"], "topics": topics}
        units.append(cur_out)
        cur = None

    for raw in lines:
        line = raw.strip()
        if not line:
            if cur is not None:
                cur["body"].append("")
            continue

        um = UNIT_RE.match(line)
        if um and not re.match(r"^\s*(?:unit|module)s?\s+(?:wise|test|plan)", line, re.I):
            close_unit()
            rest, hours = _pull_hours(um.group("rest"))
            title, content = _split_title(rest)
            cur = {"number": norm_number(um.group("num"), len(units) + 1), "title": title, "hours": hours,
                   "body": [content] if content else []}
            section = "unit"
            continue

        sec = _section_of(line)
        if sec and not (section == "unit" and sec[0] == "outcomes" and CO_RE.match(line)):
            close_unit()
            section, rest = sec
            if rest:
                if section in books:
                    books[section].append(rest)
                elif section == "outcomes" and CO_RE.match(rest):
                    line = rest
                    section = "outcomes"
                else:
                    continue
            if not rest or section in books:
                continue

        com = CO_RE.match(line)
        if com and section != "references" and section != "textbooks":
            txt = re.split(r"\s+\|\s+", com.group("text"))[0].strip(" :-|")
            # skip CO-PO mapping rows ("CO1 3 2 1 - 2")
            if txt and not re.fullmatch(r"[\d\s\-|,.()PSOCOLKHM]*", txt, re.I) and len(txt) > 8:
                outcomes.append({"code": f"CO{int(com.group('n'))}", "text": txt})
            if section != "unit":
                section = "outcomes"
            continue

        if section == "outcomes":
            if re.search(r"(?:able to|will be able|students? (?:will|should|can)|on (?:successful )?completion|at the end of)", line, re.I) and line.endswith(":"):
                continue
            if BULLET_RE.match(line) or not outcomes or line[:1].isupper():
                txt = BULLET_RE.sub("", line).strip()
                if len(txt) > 8:
                    outcomes.append({"code": f"CO{len(outcomes) + 1}", "text": txt})
            else:
                outcomes[-1]["text"] = f"{outcomes[-1]['text']} {line}"
            continue

        if section in books:
            books[section].append(line)
            continue

        if section == "unit" and cur is not None:
            if TOTAL_HOURS_RE.match(line):
                continue
            stripped, hrs = _pull_hours(line)
            if hrs and (len(stripped) < 4 or re.fullmatch(r"(?:teaching|contact|no\.? of)?\s*", stripped, re.I)):
                if cur["hours"] is None:
                    cur["hours"] = hrs
                continue
            if hrs and cur["hours"] is None and re.search(r"[(\[]\s*\d{1,3}\s*(?:hrs?|hours|periods|l)\b", line, re.I):
                cur["hours"] = hrs
                line = stripped
            if BULLET_RE.match(line):
                cur["body"].append("\n" + BULLET_RE.sub("", line))
            else:
                cur["body"].append(line)
            continue

        if section == "header":
            loose.append(line)

    close_unit()

    # Join unit body lines: blank lines and bullets separate items, wrapped lines are joined.
    # (Done inside close_unit via topics_from_text on "\n".join; bullets were prefixed with "\n".)

    if not units and loose:
        body = [ln for ln in loose[3:] if not re.search(r"universit|college|syllabus|semester|credits|code", ln, re.I)]
        topics = topics_from_text("\n".join(body))
        if topics:
            units.append({"number": "1", "title": topics[0], "hours": None, "topics": topics})

    return clean_syllabus({
        **header,
        "outcomes": outcomes,
        "units": units,
        "textbooks": _book_items(books["textbooks"]),
        "references": _book_items(books["references"]),
    })


# ---------------------------------------------------------------- the AI reader

def build_instruction() -> str:
    """The system instruction for AI extraction. Tune wording here; the output keys must stay the same
    because clean_syllabus() and the page read exactly these."""
    return (
        "You read university course syllabi (mostly Indian universities: MBA, BBA, B.Com, BCA, B.Tech and similar) "
        "and turn them into structured data for a teacher's planning tool.\n\n"
        "Return ONLY one JSON object, with no other text, using exactly these keys:\n"
        '{"subject": "course title", "code": "course code or empty", "programme": "e.g. MBA, B.Com, or empty", '
        '"semester": "e.g. II or 2, or empty",\n'
        ' "outcomes": [{"code": "CO1", "text": "outcome text"}],\n'
        ' "units": [{"number": "1", "title": "short unit title", "hours": 10, "topics": ["topic", "topic"]}],\n'
        ' "textbooks": ["author, title, publisher, edition"], "references": ["..."]}\n\n'
        "Rules:\n"
        "- Copy the syllabus's own wording. Never invent units, topics, outcomes or books. Use \"\" or [] when absent.\n"
        "- One entry per unit / module / chapter, in the order given. number uses Arabic numerals as text "
        "(\"Unit III\" -> \"3\").\n"
        "- title: the unit's heading, in normal title case (not ALL CAPS), under 80 characters. If the unit has no "
        "heading, use a short name for its first topic.\n"
        "- topics: the teachable topics of that unit, each 2 to 12 words, split at commas, semicolons, dashes and "
        "line breaks. Keep a heading with its sub-points when they only make sense together "
        "(\"Marketing environment - micro and macro\"). No numbering, no trailing full stops. At most 40 per unit.\n"
        "- hours: the unit's teaching hours / periods / lectures as a whole number, or null if not stated.\n"
        "- outcomes: course outcomes (CO1, CO2 ...) only, not objectives and not CO-PO mapping tables. "
        "If outcomes are listed without codes, number them CO1, CO2 ... in order.\n"
        "- textbooks and references: one book or source per item, as written.\n"
        "- Ignore page headers, university names, exam patterns, marks schemes and credit tables."
    )


def ai_parse(text: str) -> Dict[str, Any]:
    t = normalize_text(text)[:AI_TEXT_CHARS]
    data = ask_ai_json(build_instruction(), [{"role": "user", "content": "Syllabus text:\n<<<\n" + t + "\n>>>"}],
                       temperature=0.1)
    if not isinstance(data, dict):
        raise AINotReady("provider_error", "The AI's answer wasn't in the expected format. Please try again.")
    return clean_syllabus(data)


def read_syllabus(text: str) -> Tuple[Dict[str, Any], str, Optional[str]]:
    """AI when available, else the heuristic. Returns (syllabus, "ai" | "basic", ai_status_or_None)."""
    basic = heuristic_parse(text)
    try:
        ai = ai_parse(text)
    except AINotReady as exc:
        return basic, "basic", exc.code
    if not ai["units"]:
        return basic, "basic", None
    for k in ("subject", "code", "programme", "semester"):
        if not ai[k] and basic[k]:
            ai[k] = basic[k]
    for k in ("outcomes", "textbooks", "references"):
        if not ai[k] and basic[k]:
            ai[k] = basic[k]
    return ai, "ai", None


# ---------------------------------------------------------------- validation

def _hours(v: Any) -> Optional[int]:
    if v is None or v == "" or isinstance(v, bool):
        return None
    try:
        n = int(round(float(str(v).strip().split()[0])))
    except (ValueError, IndexError):
        return None
    return n if 0 < n <= 200 else None


def _str_list(v: Any, limit: int, chars: int) -> List[str]:
    if isinstance(v, str):
        v = [x for x in v.split("\n")]
    if not isinstance(v, list):
        return []
    out, seen = [], set()
    for x in v:
        if isinstance(x, dict):
            x = x.get("text") or x.get("title") or ""
        s = clip(x, chars)
        if s and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
        if len(out) >= limit:
            break
    return out


def clean_syllabus(d: Any) -> Dict[str, Any]:
    """Any dict-ish input -> the exact validated syllabus shape (caps every list and string)."""
    d = d if isinstance(d, dict) else {}
    units = []
    raw_units = d.get("units") if isinstance(d.get("units"), list) else []
    for i, u in enumerate(raw_units[:MAX_UNITS]):
        if not isinstance(u, dict):
            continue
        topics = u.get("topics")
        if isinstance(topics, str):
            topics = re.split(r"\s*[\n;]\s*", topics)
        topics = _clean_topics(topics if isinstance(topics, list) else [])
        title = smart_title(clip(u.get("title"), TITLE_CHARS))
        if not title and not topics:
            continue
        units.append({"number": norm_number(u.get("number"), len(units) + 1),
                      "title": title or (topics[0] if topics else f"Unit {len(units) + 1}"),
                      "hours": _hours(u.get("hours")), "topics": topics})
    outcomes = []
    raw_out = d.get("outcomes") if isinstance(d.get("outcomes"), list) else []
    for o in raw_out[:MAX_OUTCOMES]:
        if isinstance(o, str):
            o = {"code": "", "text": o}
        if not isinstance(o, dict):
            continue
        txt = clip(o.get("text"), OUTCOME_CHARS)
        if not txt:
            continue
        code = clip(o.get("code"), 12).upper().replace(" ", "") or f"CO{len(outcomes) + 1}"
        outcomes.append({"code": code, "text": _cap_first(txt)})
    return {
        "subject": smart_title(clip(d.get("subject"), 200)),
        "code": clip(d.get("code"), 40),
        "programme": clip(d.get("programme"), 160),
        "semester": clip(d.get("semester"), 20),
        "outcomes": outcomes,
        "units": units,
        "textbooks": _str_list(d.get("textbooks"), MAX_BOOKS, BOOK_CHARS),
        "references": _str_list(d.get("references"), MAX_BOOKS, BOOK_CHARS),
    }


# ---------------------------------------------------------------- semester plan

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DEFAULT_UNIT_HOURS = 10
MAX_SESSIONS = 400


def parse_iso(s: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(s or "")[:10])
    except ValueError:
        return None


def clean_plan_settings(p: Any) -> Dict[str, Any]:
    p = p if isinstance(p, dict) else {}
    start = parse_iso(p.get("start")) or date.today()
    days = sorted({int(x) for x in (p.get("days") or []) if str(x).lstrip("-").isdigit() and 0 <= int(x) <= 5})
    if not days:
        days = [0, 1, 2, 3, 4]
    try:
        minutes = int(p.get("minutes") or 60)
    except (TypeError, ValueError):
        minutes = 60
    minutes = min(max(minutes, 20), 240)
    holidays = sorted({h.isoformat() for h in (parse_iso(x) for x in (p.get("holidays") or [])[:120]) if h})
    end = parse_iso(p.get("end"))
    return {"start": start.isoformat(), "days": days, "minutes": minutes, "holidays": holidays,
            "end": end.isoformat() if end else ""}


def build_plan(data: Dict[str, Any], settings: Dict[str, Any], coverage: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Session-by-session plan. Each unit gets sessions in proportion to its hours (a unit with no hours
    counts as the average of the others, or 10 h); its topics are spread evenly over those sessions.
    Dates walk forward from the start date over the chosen weekdays, skipping holidays."""
    s = clean_plan_settings(settings)
    units = data.get("units") or []
    coverage = coverage or {}
    known = [u.get("hours") for u in units if u.get("hours")]
    fallback = round(sum(known) / len(known)) if known else DEFAULT_UNIT_HOURS
    minutes = s["minutes"]

    sessions_per_unit = []
    for u in units:
        hrs = u.get("hours") or fallback
        sessions_per_unit.append(max(1, round(hrs * 60 / minutes)))
    while sum(sessions_per_unit) > MAX_SESSIONS:
        sessions_per_unit = [max(1, n - 1) for n in sessions_per_unit]

    holidays = set(s["holidays"])
    days = set(s["days"])
    cur = parse_iso(s["start"])

    def next_day(d: date) -> date:
        for _ in range(800):
            if d.weekday() in days and d.isoformat() not in holidays:
                return d
            d += timedelta(days=1)
        return d

    out_sessions: List[Dict[str, Any]] = []
    out_units: List[Dict[str, Any]] = []
    no = 0
    for ui, (u, n) in enumerate(zip(units, sessions_per_unit)):
        topics = list(u.get("topics") or [])
        idx = list(range(len(topics)))
        chunks: List[List[int]] = []
        if not topics:
            chunks = [[] for _ in range(n)]
        elif len(topics) >= n:
            per = len(topics) / n
            chunks = [idx[math.floor(k * per):math.floor((k + 1) * per)] for k in range(n)]
        else:
            # fewer topics than classes: each topic gets one or more classes in turn
            per = n / len(topics)
            chunks = [[min(int(k / per), len(topics) - 1)] for k in range(n)]
        first_date = None
        prev: List[int] = []
        for chunk in chunks:
            cur = next_day(cur)
            no += 1
            first_date = first_date or cur
            names = [topics[i] for i in chunk]
            cont = bool(chunk) and chunk == prev
            out_sessions.append({
                "no": no, "date": cur.isoformat(), "day": WEEKDAYS[cur.weekday()],
                "unitIndex": ui, "unit": u.get("number") or str(ui + 1), "unitTitle": u.get("title") or "",
                "topics": names or [f"{u.get('title') or 'Unit'}: revision and practice"],
                "topicIndexes": chunk, "continued": cont,
                "taught": all(coverage.get(f"{ui}:{i}") for i in chunk) if chunk else False,
            })
            prev = chunk
            last_date = cur
            cur = cur + timedelta(days=1)
        out_units.append({"index": ui, "number": u.get("number") or str(ui + 1), "title": u.get("title") or "",
                          "sessions": len(chunks), "start": first_date.isoformat() if first_date else "",
                          "end": last_date.isoformat() if chunks else ""})
    end_date = out_sessions[-1]["date"] if out_sessions else ""
    overrun = bool(s["end"] and end_date and end_date > s["end"])
    return {"settings": s, "sessions": out_sessions, "units": out_units, "totalSessions": len(out_sessions),
            "endDate": end_date, "overrun": overrun}


# ---------------------------------------------------------------- exports

def _fmt_date(iso: str) -> str:
    d = parse_iso(iso)
    return d.strftime("%d %b %Y") if d else ""


def plan_docx(syl: Dict[str, Any], plan: Dict[str, Any], college: str = "") -> bytes:
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)
    if college:
        p = doc.add_paragraph()
        r = p.add_run(college)
        r.bold = True
        r.font.size = Pt(12)
    doc.add_heading(f"Teaching plan: {syl.get('subject') or 'Syllabus'}", level=1)
    meta = " · ".join(x for x in [syl.get("code"), syl.get("programme"),
                                  f"Semester {syl['semester']}" if syl.get("semester") else ""] if x)
    s = plan["settings"]
    days = ", ".join(WEEKDAYS[d] for d in s["days"])
    info = doc.add_paragraph()
    if meta:
        info.add_run(meta + "\n")
    info.add_run(f"{plan['totalSessions']} classes of {s['minutes']} min · {days} · "
                 f"{_fmt_date(s['start'])} to {_fmt_date(plan['endDate'])}")
    if s["holidays"]:
        doc.add_paragraph("Holidays: " + ", ".join(_fmt_date(h) for h in s["holidays"]))

    tbl = doc.add_table(rows=1, cols=5)
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for cell, label in zip(tbl.rows[0].cells, ["No.", "Date", "Unit", "Topics", "Done"]):
        cell.text = ""
        run = cell.paragraphs[0].add_run(label)
        run.bold = True
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:fill"), "E8EDFB")
        cell._tc.get_or_add_tcPr().append(shd)
    for row in plan["sessions"]:
        cells = tbl.add_row().cells
        cells[0].text = str(row["no"])
        cells[1].text = f"{row['day']} {_fmt_date(row['date'])}"
        cells[2].text = f"Unit {row['unit']}"
        cells[3].text = "; ".join(row["topics"]) + (" (contd.)" if row.get("continued") else "")
        cells[4].text = "✓" if row.get("taught") else ""
    widths = [0.45, 1.25, 0.7, 3.6, 0.5]
    for r_ in tbl.rows:
        for c, w in zip(r_.cells, widths):
            c.width = Inches(w)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def plan_xlsx(syl: Dict[str, Any], plan: Dict[str, Any], college: str = "") -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Teaching plan"
    row = 1
    if college:
        ws.cell(row=row, column=1, value=college).font = Font(bold=True, size=12)
        row += 1
    ws.cell(row=row, column=1, value=f"Teaching plan: {syl.get('subject') or 'Syllabus'}").font = Font(bold=True, size=14)
    row += 1
    meta = " · ".join(x for x in [syl.get("code"), syl.get("programme"),
                                  f"Semester {syl['semester']}" if syl.get("semester") else ""] if x)
    s = plan["settings"]
    ws.cell(row=row, column=1, value=(meta + "  |  " if meta else "") +
            f"{plan['totalSessions']} classes of {s['minutes']} min, {', '.join(WEEKDAYS[d] for d in s['days'])}")
    row += 2
    headers = ["No.", "Date", "Day", "Unit", "Unit title", "Topics", "Done"]
    fill = PatternFill("solid", fgColor="E8EDFB")
    for c, h in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=c, value=h)
        cell.font = Font(bold=True)
        cell.fill = fill
    head_row = row
    for srow in plan["sessions"]:
        row += 1
        d = parse_iso(srow["date"])
        ws.cell(row=row, column=1, value=srow["no"])
        dc = ws.cell(row=row, column=2, value=d)
        dc.number_format = "dd-mmm-yyyy"
        ws.cell(row=row, column=3, value=srow["day"])
        ws.cell(row=row, column=4, value=f"Unit {srow['unit']}")
        ws.cell(row=row, column=5, value=srow["unitTitle"])
        tc = ws.cell(row=row, column=6, value="; ".join(srow["topics"]) + (" (contd.)" if srow.get("continued") else ""))
        tc.alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(row=row, column=7, value="Yes" if srow.get("taught") else "")
    for i, w in enumerate([6, 14, 7, 9, 30, 70, 8], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = ws.cell(row=head_row + 1, column=1)
    if s["holidays"]:
        hs = wb.create_sheet("Holidays")
        hs.cell(row=1, column=1, value="Holiday").font = Font(bold=True)
        for i, h in enumerate(s["holidays"], start=2):
            c = hs.cell(row=i, column=1, value=parse_iso(h))
            c.number_format = "dd-mmm-yyyy"
        hs.column_dimensions["A"].width = 16
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
