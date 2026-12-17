"""Google-style query bar: suggestions as you type, and a short query -> the tool's form fields.

Teachers type a few plain words ("unit 2 marketing paper, 20 marks"); this module works out
which tool they mean and what to put in each field, completing the rest from their saved
syllabus (unit title, topics, course outcomes).

    GET  /api/ask/suggest?q=&tool=   -> {"suggestions": [{label, detail, query, tool, fields, type, href}]}
    POST /api/ask/parse {query, tool} -> {tool, toolDetected, fields, assumed, readBy}
    GET  /ask?q=                      -> redirect to the right tool page with ?q= (home box without JS)

The parser (`parse_query`) is deterministic and fast (no AI) so suggestions and the basic path work
without a key. When AI is available, `POST /api/ask/parse` also asks it (`AI_PARSE_SYSTEM`) and merges
its answer over the basic one (`merge_ai`); on any AI problem the basic parse is used silently.
"""

from __future__ import annotations

import re
import time
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

from flask import Blueprint, jsonify, redirect, request
from flask_login import current_user

from features.ai import AINotReady, ask_ai_json, optional_ai

bp = Blueprint("ask", __name__)

# ---------------------------------------------------------------- tools

TOOL_URLS = {
    "cia": "/cia-setter", "ppt": "/ppt-builder", "classpack": "/class-pack", "platform": "/platform",
    "evaluator": "/answer-evaluator", "feedback": "/feedback-automation", "rubric": "/rubric-builder",
    "references": "/references", "syllabus": "/syllabus",
}
TOOL_NAMES = {
    "cia": "Question Paper", "ppt": "Slides & Teaching Script", "classpack": "Class Pack",
    "platform": "Teaching Assistant", "evaluator": "Mark Answer Sheets", "feedback": "Assignment Feedback",
    "rubric": "Rubric Builder", "references": "References", "syllabus": "My Syllabus",
}
# What a request for each tool is called inside a sentence ("<topic> question paper").
TOOL_NOUNS = {
    "cia": "question paper", "ppt": "slides", "classpack": "class pack", "platform": "case study",
    "evaluator": "answer sheets", "feedback": "assignment feedback", "rubric": "rubric",
    "references": "references", "syllabus": "syllabus",
}
VALID_TOOLS = set(TOOL_URLS)

# Words that name a tool. When several appear, the head noun wins: the last tool word before the
# first connector ("rubric for presentation" -> rubric), or the last one overall
# ("marketing presentation rubric" -> rubric). PRIORITY breaks exact ties.
TOOL_TERMS: List[Tuple[str, str]] = [
    ("references", r"\breferences?\b|\breadings?\b|\bbibliography\b|\bcitations?\b|\bjournal\s+articles?\b"
                   r"|\barticles?\s+(?:on|about)\b|\bresearch\s+papers?\b|\bpapers\s+(?:on|about|for)\b"),
    ("rubric", r"\brubrics?\b|\bmarking\s+scheme\b|\bgrading\s+criteria\b"),
    ("feedback", r"\bfeedback\b|\bcomments?\s+(?:on|for)\s+(?:the\s+)?(?:assignment|essay|answer)s?\b"),
    ("evaluator", r"\bmark(?:ing)?\b|\bevaluat\w*|\banswer\s*[- ]?sheets?\b|\bgrad(?:e|ing)\b(?!\s+criteria)"
                  r"|\bcorrect(?:ion|ing)?\s+(?:the\s+)?(?:papers?|answers?|scripts?)\b|\bvaluation\b"),
    ("syllabus", r"\bsyllabus\b|\bsyllabi\b|\bcurriculum\b"),
    ("classpack", r"\bclass\s*[- ]?pack\b|\blesson\s*plans?\b|\blessons?\b|\bexit\s+quiz\b"
                  r"|\bprepare\s+(?:a\s+|my\s+)?class\b|\bclass\s+(?:on|about)\b"),
    ("cia", r"\bquestion\s*[- ]?papers?\b|\bpaper\b|\btests?\b|\bcia\s*\d?\b|\binternals?\b|\bexams?\b"
            r"|\bquiz(?:zes)?\b|\bmcqs?\b|\bmultiple\s+choice\b|\bquestion\s+bank\b"),
    ("platform", r"\bcase\s*[- ]?stud(?:y|ies)\b|\bactivit(?:y|ies)\b|\bassignments?\b|\brole\s*[- ]?plays?\b"
                 r"|\bdebates?\b|\bcourse\s+plan\b|\bunit\s+plan\b|\bsession\s+plan\b|\bteaching\s+plan\b"
                 r"|\bliterature\s+review\b|\bgroup\s+work\b|\bice\s*-?breakers?\b|\bclassroom\s+games?\b"
                 r"|\bsolve\b|\bworked\s+problems?\b|\bnumericals?\b"),
    ("ppt", r"\bslides?\b|\bppts?\b|\bdecks?\b|\bpresentations?\b|\bpower\s*point\b|\bteaching\s+script\b"),
]
# On a tool page, words of these other tools are read as part of the request, not as a wish to switch.
COMPATIBLE = {
    "feedback": {"platform", "cia"}, "evaluator": {"cia", "platform"}, "rubric": {"platform", "ppt", "cia"},
    "classpack": {"ppt", "cia"}, "cia": {"platform"}, "references": {"cia"}, "platform": {"cia", "references"},
    "ppt": {"platform"},
}
PRIORITY = ["rubric", "feedback", "evaluator", "references", "syllabus", "classpack", "cia", "platform", "ppt"]
_TOOL_RES = [(tool, re.compile(pat, re.I)) for tool, pat in TOOL_TERMS]

CONNECTORS = r"for|on|about|regarding|covering|with|from|using|based|per|of|in|to|that|including"
_CONN_RE = re.compile(rf"\b(?:{CONNECTORS})\b", re.I)
TOPIC_CONNECTORS = {"on", "about", "regarding", "covering", "of", "in"}

# Teaching Assistant task (the page's agent pills).
PLATFORM_KINDS: List[Tuple[str, str, str]] = [
    ("case_study_finder", "Case study", r"\bcase\s*[- ]?stud(?:y|ies)\b|\bcase\b"),
    ("pedagogy_designer", "Class activity", r"\bactivit(?:y|ies)\b|\brole\s*[- ]?plays?\b|\bdebates?\b|\bgames?\b"
                                            r"|\bsimulations?\b|\bgroup\s+work\b|\bice\s*-?breakers?\b"),
    ("assignment_designer", "Assignment", r"\bassignments?\b|\bprojects?\b|\bfield\s*work\b"),
    ("course_planner", "Lesson plan", r"\bcourse\s+plan\b|\bunit\s+plan\b|\bsession\s+plan\b|\bteaching\s+plan\b|\blesson\s*plans?\b"),
    ("research_assistant", "Literature review", r"\bliterature\s+review\b|\bresearch\s+gaps?\b"),
    ("qt_teaching_agent", "Maths problem", r"\bsolve\b|\bworked\s+problems?\b|\bnumericals?\b|\blinear\s+programming\b"
                                          r"|\btransportation\s+problem\b|\bmaths?\b|\bmathematics\b"),
]
KIND_LABELS = {k: label for k, label, _ in PLATFORM_KINDS}

# ---------------------------------------------------------------- vocabulary

DEFAULT_PROGRAMMES = ["MBA", "BBA", "B.Com", "M.Com", "BCA", "MCA", "B.Sc", "B.Tech", "BA",
                      "Retail Management", "Logistics Management", "Travel & Tourism Management"]

# Common course names (Indian UG/PG). Used only to tell a subject from a topic when there is no syllabus.
KNOWN_SUBJECTS = [
    "Marketing Management", "Digital Marketing", "Consumer Behaviour", "Retail Management", "Sales Management",
    "Brand Management", "Services Marketing", "International Business", "Strategic Management",
    "Principles of Management", "Organisational Behaviour", "Human Resource Management", "Business Economics",
    "Managerial Economics", "Financial Accounting", "Cost Accounting", "Management Accounting",
    "Corporate Accounting", "Financial Management", "Corporate Finance", "Investment Management",
    "Income Tax", "Taxation", "Auditing", "Banking", "Business Law", "Company Law", "Business Statistics",
    "Operations Research", "Operations Management", "Supply Chain Management", "Logistics Management",
    "Entrepreneurship", "Business Communication", "Business Ethics", "Research Methodology",
    "Data Structures", "Programming in C", "Python Programming", "Java Programming",
    "Database Management Systems", "Computer Networks", "Operating Systems", "Cloud Computing",
    "Software Engineering", "Web Technology", "Data Analytics", "Business Analytics", "Microeconomics",
    "Macroeconomics", "Environmental Studies", "Travel and Tourism", "Hospitality Management",
]
SUBJECT_ABBREVIATIONS = {
    "hrm": "Human Resource Management", "hr": "Human Resource Management", "ob": "Organisational Behaviour",
    "scm": "Supply Chain Management", "dbms": "Database Management Systems", "oops": "Object Oriented Programming",
    "mis": "Management Information Systems", "crm": "Customer Relationship Management",
    "fm": "Financial Management", "sm": "Strategic Management", "ib": "International Business",
    "om": "Operations Management", "rm": "Research Methodology", "pom": "Principles of Management",
}
# Single words that are almost always a course rather than a topic.
SUBJECT_WORDS = {
    "marketing", "accounting", "accountancy", "finance", "economics", "statistics", "taxation", "auditing",
    "banking", "law", "management", "hrm", "entrepreneurship", "communication", "ethics", "programming",
    "python", "java", "networks", "analytics", "logistics", "retail", "tourism", "commerce", "mathematics",
}

STOP = {
    "a", "an", "the", "and", "or", "of", "for", "on", "in", "to", "with", "about", "my", "me", "i", "we", "our",
    "please", "make", "create", "generate", "prepare", "set", "setup", "give", "write", "build", "need", "want",
    "some", "this", "that", "from", "by", "at", "is", "are", "be", "it", "its", "as", "per", "using", "based",
    "into", "up", "new", "can", "you", "get", "do", "help", "kindly", "pls", "plz", "covering", "regarding",
    "including", "include", "also", "just", "only", "one", "draft", "type", "show", "find", "few", "short",
    "upload", "open", "add", "read", "save", "start", "let", "lets", "us",
}
FILLER = STOP | {
    "class", "classes", "lecture", "lectures", "session", "sessions", "period", "students", "student", "today",
    "tomorrow", "next", "week", "total", "long", "duration", "time", "each", "simple", "good", "nice",
    "quick", "detailed", "full", "complete", "ready", "proper", "standard", "sample", "example", "examples",
    "answer", "answers", "sheet", "sheets", "script", "scripts", "copies", "it", "them", "these", "those",
}
# Generic words that should not, on their own, make a syllabus match.
GENERIC = {
    "management", "business", "introduction", "intro", "concept", "concepts", "basic", "basics", "principles",
    "theory", "theories", "analysis", "study", "studies", "overview", "fundamentals", "unit", "module", "part",
    "applications", "application", "meaning", "nature", "scope", "types", "importance", "features", "process",
    "methods", "method", "system", "systems", "role", "functions", "function", "elements", "approach",
}

NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "twenty five": 25, "twenty-five": 25,
    "thirty": 30, "forty": 40, "forty five": 45, "forty-five": 45, "fifty": 50, "sixty": 60, "seventy": 70,
    "seventy five": 75, "eighty": 80, "ninety": 90, "hundred": 100, "a hundred": 100,
}
ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8}
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}

DIFFICULTY = [
    ("easy", r"\b(?:easy|simple|beginners?|lower[\s-]order|basic\s+(?:level|questions?))\b"),
    ("moderate", r"\b(?:moderate|medium|average|balanced\s+difficulty)\b"),
    ("hard", r"\b(?:hard|tough|difficult|challenging|advanced\s+(?:level|questions?)|higher[\s-]order|hots|analytical)\b"),
]
DIFFICULTY_TEXT = {
    "easy": "Keep it simple: mostly recall and understanding.",
    "moderate": "Moderate difficulty.",
    "hard": "Make it challenging: more application and analysis.",
}


# ---------------------------------------------------------------- small helpers

def _words(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def _content_tokens(text: str) -> List[str]:
    return [w for w in _words(text) if w not in STOP and not w.isdigit() and len(w) > 1]


def _tok_match(a: str, b: str, partial: bool = False) -> bool:
    """Loose token equality: same word, or one is a prefix of the other (market ~ marketing)."""
    if a == b:
        return True
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    if partial and len(a) >= 2 and b.startswith(a):  # typing in progress: "seg" -> "segmentation"
        return True
    return len(short) >= 5 and long_.startswith(short)


def _num(text: str) -> Optional[int]:
    t = (text or "").strip().lower()
    if t.isdigit():
        return int(t)
    return NUMBER_WORDS.get(t)


def _roman_or_int(text: str) -> Optional[int]:
    t = (text or "").strip().lower()
    if t.isdigit():
        return int(t)
    return ROMAN.get(t) or ORDINALS.get(t)


def _clean_phrase(text: str) -> str:
    """Trim filler words and punctuation from both ends of a leftover phrase."""
    t = re.sub(r"\s+", " ", re.sub(r"[,;:!?()\[\]\"|]+", " ", text or "")).strip(" -.'")
    parts = t.split(" ")
    while parts and (parts[0].lower().strip(".'") in FILLER or not parts[0].strip(".-'")):
        parts.pop(0)
    while parts and (parts[-1].lower().strip(".'") in FILLER or not parts[-1].strip(".-'")):
        parts.pop()
    return " ".join(parts).strip(" -.'")


SMALL_WORDS = {"and", "of", "in", "the", "for", "to", "a", "an", "on", "with", "&"}


def _title(text: str) -> str:
    out = []
    for i, w in enumerate((text or "").split()):
        if any(c.isupper() for c in w[1:]) or "." in w or w.isupper() and len(w) > 1:
            out.append(w)  # MBA, B.Com, iPhone: keep as typed
        elif i and w.lower() in SMALL_WORDS:
            out.append(w.lower())
        else:
            out.append(w[:1].upper() + w[1:])
    return " ".join(out)


def _sentence(text: str) -> str:
    t = (text or "").strip()
    return t[:1].upper() + t[1:] if t else t


# ---------------------------------------------------------------- tool detection

def _mask(text: str, spans: Iterable[Tuple[int, int]], ch: str = " ") -> str:
    chars = list(text)
    for s, e in spans:
        for i in range(s, min(e, len(chars))):
            chars[i] = ch
    return "".join(chars)


_QUANTITY_RE = re.compile(
    r"\b\d{1,3}\s*-?\s*(?:marks?|mks)\b|\bmarks?\s*[:=]?\s*\d{1,3}\b|\bout\s+of\s+\d{1,3}\b"
    r"|\b(?:one|two|three|four|five|ten|twenty|thirty|forty|fifty|hundred)\s+marks?\b"
    r"|\bmarks?\s+each\b|\bmarks?\s+per\b|\btotal\s+marks?\b", re.I)


def detect_tool(text: str) -> Tuple[Optional[str], List[Tuple[int, int]]]:
    """Return (tool or None, spans of the chosen tool's words)."""
    masked = _mask(text, [m.span() for m in _QUANTITY_RE.finditer(text)])
    found: List[Tuple[int, int, str]] = []
    taken: List[Tuple[int, int]] = []
    # References/rubric patterns first so "papers on" never reads as a question paper.
    for tool, rx in _TOOL_RES:
        for m in rx.finditer(masked):
            s, e = m.span()
            if any(s < te and e > ts for ts, te in taken):
                continue
            taken.append((s, e))
            found.append((s, e, tool))
    if not found:
        return None, []
    found.sort()
    first_tool_pos = found[0][0]
    conn = next((m.start() for m in _CONN_RE.finditer(masked) if m.start() > first_tool_pos), None)
    head = [f for f in found if conn is None or f[0] < conn]
    last_pos = max(f[0] for f in head)
    candidates = [f[2] for f in head if f[0] == last_pos]
    tool = sorted(candidates, key=PRIORITY.index)[0]
    # "assignment feedback", "mark ... answer sheets": the head noun is the last tool word; but a more
    # specific tool anywhere in the head (rubric/feedback/evaluator) beats a generic one (paper/slides).
    specific = [f[2] for f in head if PRIORITY.index(f[2]) < PRIORITY.index(tool) and f[2] in ("rubric", "feedback", "evaluator", "references")]
    if specific and tool in ("cia", "ppt", "platform", "classpack"):
        # ...unless the generic word is clearly the object ("question paper rubric" -> rubric is last anyway).
        tool = sorted(specific, key=PRIORITY.index)[0]
    # Only the chosen tool's words are "used up"; "presentation" in "rubric for presentation" is the topic.
    return tool, [(s, e) for s, e, t in found if t == tool]


# ---------------------------------------------------------------- field extraction

def _programme_patterns(programmes: Iterable[str]) -> List[Tuple[str, re.Pattern]]:
    out = []
    seen = set()
    for name in list(programmes) + DEFAULT_PROGRAMMES:
        key = _norm(name)
        if not key or key in seen:
            continue
        seen.add(key)
        parts = re.findall(r"[a-z0-9]+", name.lower())
        if not parts:
            continue
        pat = r"\b" + r"[\s.\-&]*(?:and\s+)?".join(re.escape(p) for p in parts) + r"\b"
        out.append((name, re.compile(pat, re.I)))
    # longest names first so "Retail Management" beats a shorter overlap
    out.sort(key=lambda x: -len(x[0]))
    return out


def extract_fields(query: str, programmes: Iterable[str] = ()) -> Tuple[Dict[str, Any], List[Tuple[int, int]]]:
    """Numbers, unit, programme, difficulty... Returns (fields, spans consumed)."""
    q = query
    f: Dict[str, Any] = {}
    spans: List[Tuple[int, int]] = []

    def take(m, group=0):
        spans.append(m.span(group))

    lower = q.lower()

    # duration (do this before marks so "45 min" never reads as marks)
    total = 0
    m = re.search(r"\b(?:an?\s+|one\s+)?hour\s+and\s+a\s+half\b|\b1\.5\s*(?:hours?|hrs?)\b|\bone\s+and\s+a\s+half\s+hours?\b", lower)
    if m:
        total = 90
        take(m)
    m = None if total else re.search(r"\bhalf\s+(?:an\s+)?hour\b", lower)
    if m:
        total = 30
        take(m)
    for m in ([] if total else re.finditer(r"\b(\d{1,2}(?:\.\d+)?|an?|one|two|three)(?:\s*-?\s*(?:hours?|hrs?|hr)|h)\b(?:\s*(?:and\s*)?(\d{1,2})(?:\s*(?:minutes?|mins?|min)|m)\b)?", lower)):
        n = m.group(1)
        hours = 1.0 if n in ("a", "an", "one") else 2.0 if n == "two" else 3.0 if n == "three" else float(n)
        total = int(round(hours * 60)) + (int(m.group(2)) if m.group(2) else 0)
        take(m)
        break
    if not total:
        m = re.search(r"\b(\d{1,3}|fifteen|twenty|thirty|forty|forty[\s-]five|fifty|sixty|ninety)(?:\s*-?\s*(?:minutes?|mins?|min)|m)\b", lower)
        if m:
            total = _num(m.group(1).replace("-", " ")) or 0
            take(m)
    if total:
        f["duration"] = max(5, min(total, 600))

    # unit(s)
    m = re.search(r"\b(?:units?|modules?|chapters?|ch\.?)\s*(?:no\.?\s*)?[-:#]?\s*(\d{1,2}|[ivx]{1,4}|one|two|three|four|five|six)\b"
                  r"(?:\s*(?:and|&|,|-|to)\s*(\d{1,2}|[ivx]{1,4})\b)?", lower)
    if m:
        a = _roman_or_int(m.group(1)) or _num(m.group(1))
        if a:
            f["unit"] = str(a)
            if m.group(2):
                b = _roman_or_int(m.group(2))
                if b and b != a:
                    f["units"] = [str(a), str(b)]
            take(m)
    else:
        m = re.search(r"\b(\d)(?:st|nd|rd|th)\s+(?:unit|module|chapter)\b|\b(first|second|third|fourth|fifth|sixth)\s+(?:unit|module|chapter)\b", lower)
        if m:
            f["unit"] = str(int(m.group(1)) if m.group(1) else ORDINALS[m.group(2)])
            take(m)

    # "5 questions of 2 marks each"
    per_q = None
    m = re.search(r"\b(\d{1,3})\s*(?:questions?|qs|mcqs?)\s*(?:of|x|×|\*)\s*(\d{1,2})\s*marks?\s*(?:each)?\b", lower)
    if m:
        f["questions"] = int(m.group(1))
        per_q = int(m.group(2))
        take(m)
    # total marks
    marks = None
    for m in re.finditer(r"\b(\d{1,3}|ten|fifteen|twenty|twenty[\s-]five|thirty|forty|fifty|hundred)\s*-?\s*(?:marks?|mks)\b(?!\s*(?:each|per))", lower):
        if any(s <= m.start() < e for s, e in spans):
            continue
        marks = _num(m.group(1).replace("-", " "))
        take(m)
        break
    if marks is None:
        m = re.search(r"\b(?:out\s+of|total(?:\s+marks)?|max(?:imum)?(?:\s+marks)?|marks)\s*[:=]?\s*(\d{1,3})\b", lower)
        if m:
            marks = int(m.group(1))
            take(m)
    if marks is None and per_q and f.get("questions"):
        marks = per_q * f["questions"]
    if marks:
        f["marks"] = max(1, min(marks, 300))
    if per_q:
        f["perQuestion"] = per_q

    # slides / questions / words / students
    m = re.search(r"\b(\d{1,2}|ten|fifteen|twenty|twelve|eight|five|six|seven|nine)\s*(?:-\s*)?(?:ppt\s+)?slides?\b", lower)
    if m:
        f["slides"] = _num(m.group(1))
        take(m)
    if "questions" not in f:
        m = re.search(r"\b(\d{1,3}|five|ten|fifteen|twenty|thirty|fifty)\s*(?:short\s+|long\s+)?(?:questions?|qs|mcqs?|multiple[\s-]choice(?:\s+questions?)?)\b", lower)
        if m:
            f["questions"] = _num(m.group(1))
            take(m)
    if re.search(r"\bmcqs?\b|\bmultiple[\s-]choice\b|\bobjective\b", lower):
        f["mcq"] = True
    if re.search(r"\bcase\b", lower):
        f["withCase"] = True
    m = re.search(r"\b(\d{2,3})\s*-?\s*words?\b", lower)
    if m:
        f["words"] = int(m.group(1))
        take(m)
    m = re.search(r"\b(?:class\s+(?:size\s+)?of\s+)?(\d{1,3})\s*(?:students|learners|pupils)\b|\bclass\s+size\s*[:=]?\s*(\d{1,3})\b", lower)
    if m:
        f["classSize"] = int(m.group(1) or m.group(2))
        take(m)
    m = re.search(r"\b(\d{1,3})\s*(?:answer\s*sheets|sheets|scripts|papers)\b", lower)
    if m:
        f["sheets"] = int(m.group(1))
        f["wholeClass"] = int(m.group(1)) > 1
        take(m)
    m = re.search(r"\b(?:whole|entire|full)\s+class\b|\ball\s+(?:the\s+)?students\b|\bin\s+bulk\b|\bbatch\b", lower)
    if m:
        f["wholeClass"] = True
        take(m)
    m = re.search(r"\broll\s*(?:no\.?|number)?\s*[:#-]?\s*([a-z0-9]{1,14})\b", lower)
    if m and m.group(1) not in ("no", "number"):
        f["roll"] = q[m.start(1):m.end(1)].upper()
        take(m)

    # semester
    m = re.search(r"\b(?:sem(?:ester)?\s*[-:]?\s*(\d|[ivx]{1,4})|(\d)(?:st|nd|rd|th)\s+sem(?:ester)?)\b", lower)
    if m:
        f["semester"] = str(_roman_or_int(m.group(1) or m.group(2)) or "")
        take(m)

    # programme
    for name, rx in _programme_patterns(programmes):
        pm = rx.search(q)
        if pm:
            # "Retail Management" is more often a course than a programme: only when it says programme/students
            if " " in name and not re.search(r"\b(?:programme|program|students|batch|course)\b", lower[pm.end():pm.end() + 20]):
                continue
            f["programme"] = name
            take(pm)
            break

    # difficulty
    for level, pat in DIFFICULTY:
        dm = re.search(pat, lower)
        if dm:
            f["difficulty"] = level
            take(dm)
            break

    # Indian context
    m = re.search(r"\b(?:with\s+)?(?:indian|india|desi|local)\s+(?:examples?|context|companies|cases?|brands?|firms?)\b"
                  r"|\bin\s+(?:the\s+)?indian\s+context\b|₹|\brupees?\b|\binr\b", lower)
    if m:
        f["indian"] = True
        take(m)
    elif re.search(r"\b(?:global|international|foreign)\s+(?:examples?|context|companies|cases?)\b|\bno\s+indian\b", lower):
        f["indian"] = False
        spans.append(re.search(r"\b(?:global|international|foreign)\s+(?:examples?|context|companies|cases?)\b|\bno\s+indian\b", lower).span())
    elif re.search(r"\bindian\b|\bindia\b", lower):
        f["indian"] = True

    # marking style
    m = re.search(r"\b(strict(?:ly)?|lenient(?:ly)?|liberal(?:ly)?|generous(?:ly)?)\b", lower)
    if m:
        f["strictness"] = "Strict" if m.group(1).startswith("strict") else "Lenient"
        take(m)

    # Teaching Assistant task
    for kind, _label, pat in PLATFORM_KINDS:
        km = re.search(pat, lower)
        if km:
            f["kind"] = kind
            break

    return f, spans


# ---------------------------------------------------------------- syllabus matching

def _syllabus_units(s: Dict[str, Any]) -> List[Dict[str, Any]]:
    units = []
    for i, u in enumerate(s.get("units") or []):
        if not isinstance(u, dict):
            continue
        num = u.get("number")
        n = _roman_or_int(str(num)) if num not in (None, "") else None
        topics = [str(t).strip() for t in (u.get("topics") or []) if str(t).strip()]
        units.append({"number": str(n or i + 1), "title": str(u.get("title") or "").strip(), "topics": topics})
    return units


def _overlap(q_tokens: List[str], target: str, partial_last: bool = False) -> Tuple[int, int]:
    """(# of query tokens found in target, # of distinct non-generic target tokens hit)."""
    t_tokens = [w for w in _content_tokens(target)]
    if not t_tokens or not q_tokens:
        return 0, 0
    hit_q = 0
    hit_t = set()
    for i, qt in enumerate(q_tokens):
        partial = partial_last and i == len(q_tokens) - 1
        matched = [tt for tt in t_tokens if _tok_match(qt, tt, partial)]
        if matched:
            hit_q += 1
            hit_t.update(m for m in matched if m not in GENERIC)
    return hit_q, len(hit_t)


def _outcomes_text(s: Dict[str, Any]) -> str:
    lines = []
    for i, o in enumerate(s.get("outcomes") or []):
        if isinstance(o, dict):
            code = str(o.get("code") or f"CO{i + 1}").strip()
            text = str(o.get("text") or "").strip()
        else:
            code, text = f"CO{i + 1}", str(o).strip()
        if text:
            lines.append(f"{code}: {text}")
    return "\n".join(lines)


def match_syllabus(query: str, syllabi: List[Dict[str, Any]], unit: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Find the syllabus (and unit/topic) a query is about. Case-insensitive token overlap:
    the subject (or course code) must match, or a real topic word must (e.g. "segmentation")."""
    if not syllabi:
        return None
    q_tokens = _content_tokens(query)
    best, best_score = None, 0.0
    for s in syllabi:
        subj = str(s.get("subject") or "")
        all_subj_tokens = _content_tokens(subj)
        subj_tokens = [w for w in all_subj_tokens if w not in GENERIC] or all_subj_tokens
        subj_hits = sum(1 for st in subj_tokens if any(_tok_match(qt, st) for qt in q_tokens))
        subj_score = subj_hits / len(subj_tokens) if subj_tokens else 0.0
        code = _norm(str(s.get("code") or ""))
        code_hit = len(code) >= 3 and code in _norm(query)
        subject_ok = code_hit or subj_score >= 0.5
        # words used up by the subject don't also count towards a unit ("marketing" vs "Intro to Marketing")
        rest = [qt for qt in q_tokens if not any(_tok_match(qt, st) for st in all_subj_tokens)] if subject_ok else q_tokens

        pick, pick_score, pick_topic, pick_content = None, 0.0, None, 0.0
        for u in _syllabus_units(s):
            _, title_hits = _overlap(rest, u["title"])
            topic_pick, topic_hits = None, 0
            for t in u["topics"]:
                _, th = _overlap(rest, t)
                if th > topic_hits:
                    topic_pick, topic_hits = t, th
            content = 1.5 * max(title_hits, topic_hits) + 0.5 * min(title_hits, topic_hits)
            if topic_hits <= title_hits:
                topic_pick = None  # the words name the whole unit, not one topic in it
            score = content + (3.0 if unit and u["number"] == unit else 0.0)
            if score > pick_score:
                pick, pick_score, pick_topic, pick_content = u, score, topic_pick, content
        if not subject_ok and pick_content < 1.5:
            continue
        total = 3.0 * subj_score + (3.0 if code_hit else 0.0) + pick_score
        if total <= best_score:
            continue
        best_score = total
        best = {
            "syllabusId": s.get("id"), "subject": subj, "code": s.get("code") or "",
            "programme": s.get("programme") or "", "semester": s.get("semester") or "",
            "unit": pick["number"] if pick else None, "unitTitle": pick["title"] if pick else "",
            "topics": pick["topics"] if pick else [], "topic": pick_topic if pick else None,
            "cos": _outcomes_text(s), "score": round(total, 2), "subjectMatched": subject_ok,
        }
    return best


# ---------------------------------------------------------------- the parser

def _known_subject(text: str, extra: Iterable[str] = ()) -> Optional[Tuple[str, Tuple[int, int]]]:
    lower = text.lower()
    names = sorted(set(list(extra) + KNOWN_SUBJECTS), key=len, reverse=True)
    for name in names:
        parts = re.findall(r"[a-z0-9]+", name.lower())
        if not parts:
            continue
        m = re.search(r"\b" + r"\W+".join(re.escape(p) for p in parts) + r"\b", lower)
        if m:
            return name, m.span()
    for abbr, name in SUBJECT_ABBREVIATIONS.items():
        m = re.search(rf"\b{abbr}\b", lower)
        if m:
            return name, m.span()
    return None


def _segments(text: str, removed: List[Tuple[int, int]]) -> List[Tuple[Optional[str], str]]:
    """Leftover phrases after the recognised parts are removed, each with the connector before it."""
    masked = _mask(text, removed, "|")
    pieces = re.split(r"[,;|]+", masked)
    out: List[Tuple[Optional[str], str]] = []
    for piece in pieces:
        last = 0
        conn = None
        for m in _CONN_RE.finditer(piece):
            chunk = _clean_phrase(piece[last:m.start()])
            if chunk:
                out.append((conn, chunk))
            conn = m.group(0).lower()
            last = m.end()
        chunk = _clean_phrase(piece[last:])
        if chunk:
            out.append((conn, chunk))
    # a leftover of only generic words ("management", "basics") is not a topic
    return [(c, t) for c, t in out if any(w not in FILLER and w not in GENERIC for w in _words(t))]


def default_duration(marks: int) -> int:
    if marks <= 10:
        return 20
    if marks <= 20:
        return 45
    if marks <= 30:
        return 60
    if marks <= 50:
        return 90
    if marks <= 75:
        return 150
    return 180


def default_pattern(marks: int, questions: Optional[int] = None, mcq: bool = False,
                    per_q: Optional[int] = None, with_case: bool = False) -> str:
    """A sensible question pattern that adds up to `marks`."""
    if per_q and questions:
        return f"{questions} questions of {per_q} mark{'s' if per_q != 1 else ''} each"
    if mcq:
        if questions and marks % questions == 0:
            each = marks // questions
            return f"{questions} MCQs of {each} mark{'s' if each != 1 else ''} each"
        if marks <= 50:
            return f"{marks} MCQs of 1 mark each"
    if questions and marks % questions == 0:
        each = marks // questions
        return f"{questions} questions of {each} mark{'s' if each != 1 else ''} each"
    if marks < 15:
        n2, rest = divmod(marks, 2)
        out = f"{n2} short questions of 2 marks each"
        return out + (" + 1 question of 1 mark" if rest else "")
    short = 10 if marks < 60 else 20
    parts = [f"{short // 2} short questions of 2 marks each"]
    remaining = marks - short
    if with_case and remaining >= 10:
        parts.append("1 case question of 10 marks split into sub-parts")
        remaining -= 10
    n10, rem = divmod(remaining, 10)
    if n10:
        parts.append(f"{n10} long question{'s' if n10 > 1 else ''} of 10 marks{' each' if n10 > 1 else ''}")
    if rem:
        parts.append(f"1 question of {rem} marks")
    return " + ".join(parts)


def parse_query(query: str, tool: Optional[str] = None, programmes: Iterable[str] = (),
                syllabi: Optional[List[Dict[str, Any]]] = None, subjects: Iterable[str] = ()) -> Dict[str, Any]:
    """Turn a short teacher query into the target tool and its fields (deterministic, no AI).

    Returns {"tool", "toolDetected", "fields", "assumed"}: `assumed` lists fields filled from the
    syllabus or usual defaults rather than typed (so the page only fills them if empty)."""
    query = re.sub(r"\s+", " ", (query or "").strip())[:500]
    current = tool if tool in VALID_TOOLS else None
    detected, tool_spans = detect_tool(query)
    if detected and current and detected != current and detected in COMPATIBLE.get(current, ()):
        detected = current  # "marketing assignment" on Assignment Feedback is still feedback
        tool_spans = []
    fields, spans = extract_fields(query, programmes)
    # Nothing names a tool: "20 marks" still means a paper; otherwise the Teaching Assistant takes anything.
    target = detected or current or ("cia" if fields.get("marks") else "platform")
    assumed: List[str] = []

    # Subject / topic from the teacher's syllabus first.
    removed = list(spans) + list(tool_spans)
    syl = match_syllabus(_mask(query, removed), syllabi or [], fields.get("unit"))
    if syl:
        fields["subject"] = syl["subject"]
        fields["syllabusId"] = syl["syllabusId"]
        if syl.get("code"):
            fields["code"] = syl["code"]
        if syl.get("unit") and not fields.get("unit"):
            fields["unit"] = syl["unit"]
            assumed.append("unit")
        if syl.get("unitTitle") and syl.get("unit") == fields.get("unit"):
            fields["unitTitle"] = syl["unitTitle"]
            assumed.append("unitTitle")
            if syl.get("topics"):
                fields["notes"] = "; ".join(syl["topics"])
                assumed.append("notes")
        if syl.get("topic"):
            fields["topic"] = syl["topic"]
        if syl.get("cos"):
            fields["cos"] = syl["cos"]
            assumed.append("cos")
        if syl.get("programme") and not fields.get("programme"):
            prog = next((p for p in list(programmes) + DEFAULT_PROGRAMMES if _norm(p) == _norm(syl["programme"])), None)
            if prog:
                fields["programme"] = prog
                assumed.append("programme")
        # Words that matched the syllabus subject should not become the topic too.
        for st in _content_tokens(syl["subject"]):
            for m in re.finditer(r"\b[a-z0-9]+\b", query.lower()):
                if _tok_match(m.group(0), st) and m.group(0) not in STOP:
                    removed.append(m.span())
        if syl.get("code"):
            cm = re.search(re.escape(str(syl["code"])), query, re.I)
            if cm:
                removed.append(cm.span())
    else:
        ks = _known_subject(query, subjects)
        if ks:
            fields["subject"] = ks[0]
            removed.append(ks[1])

    segs = _segments(query, removed)
    if fields.get("unitTitle"):
        # leftover words that only repeat the unit title ("stp" for "Unit 2: STP") are not a new topic
        segs = [(c, t) for c, t in segs
                if _overlap(_content_tokens(t), fields["unitTitle"])[0] < len(_content_tokens(t)) or not _content_tokens(t)]

    topic_seg = next((t for c, t in segs if c in TOPIC_CONNECTORS), None)
    for_seg = next((t for c, t in segs if c == "for"), None)
    plain = [t for c, t in segs if c is None]
    plain_seg = plain[0] if plain else None
    others = [t for c, t in segs if c not in TOPIC_CONNECTORS and c not in (None, "for")]

    if not fields.get("subject"):
        if target == "cia":
            cand = plain_seg or for_seg
            if cand and (fields.get("unit") or topic_seg or set(_words(cand)) & SUBJECT_WORDS or cand == for_seg):
                fields["subject"] = _title(cand)
                if cand == plain_seg:
                    plain_seg = plain[1] if len(plain) > 1 else None
                else:
                    for_seg = None
        else:
            if for_seg and (topic_seg or plain_seg):
                fields["subject"] = _title(for_seg)
                for_seg = None
            elif plain_seg and topic_seg:
                fields["subject"] = _title(plain_seg)
                plain_seg = plain[1] if len(plain) > 1 else None
            else:
                cand = plain_seg or for_seg
                if cand and len(_words(cand)) <= 3 and set(_words(cand)) & SUBJECT_WORDS:
                    fields["subject"] = _title(cand)
    if not fields.get("topic"):
        cand = topic_seg or plain_seg or (for_seg if target != "cia" else None) or (others[0] if others else None)
        if cand and _norm(cand) != _norm(fields.get("subject", "")):
            fields["topic"] = _sentence(cand)
        elif cand and target in ("ppt", "classpack", "platform") and not fields.get("unitTitle"):
            fields["topic"] = _sentence(cand)
    if not fields.get("topic") and fields.get("unitTitle") and target in ("ppt", "classpack", "platform", "references", "rubric"):
        fields["topic"] = fields["unitTitle"]
        assumed.append("topic")

    # Question paper: usual duration and pattern when only the marks were given.
    if target == "cia" and fields.get("marks"):
        if not fields.get("duration"):
            fields["duration"] = default_duration(fields["marks"])
            assumed.append("duration")
        fields["format"] = default_pattern(fields["marks"], fields.get("questions"), bool(fields.get("mcq")),
                                           fields.get("perQuestion"), bool(fields.get("withCase")))
        if not (fields.get("questions") or fields.get("perQuestion") or fields.get("mcq")):
            assumed.append("format")

    fields["instructions"] = build_instructions(fields, target)
    if not fields["instructions"]:
        fields.pop("instructions")
    fields = {k: v for k, v in fields.items() if v not in (None, "", [])}
    return {"tool": target, "toolDetected": bool(detected), "fields": fields,
            "assumed": sorted(set(a for a in assumed if a in fields))}


def build_instructions(fields: Dict[str, Any], tool: str) -> str:
    """Extra wishes as plain sentences (for the pages' notes / "Notes for the AI" boxes)."""
    out = []
    if tool == "ppt" and fields.get("slides"):
        out.append(f"About {fields['slides']} slides.")
    if tool in ("cia",) and fields.get("questions") and not fields.get("format"):
        out.append(f"{fields['questions']} questions.")
    if fields.get("difficulty"):
        out.append(DIFFICULTY_TEXT[fields["difficulty"]])
    if fields.get("indian") is True and tool in ("ppt", "cia"):
        out.append("Use Indian examples (₹).")
    if fields.get("indian") is False and tool in ("ppt", "cia"):
        out.append("Use global examples.")
    return " ".join(out)


# ---------------------------------------------------------------- AI parsing (optional)

AI_PARSE_SYSTEM = """You read a teacher's short request for STERLING IQ, a toolkit for college teachers in India,
and turn it into form fields. Reply with JSON only, no prose:
{"tool": "cia|ppt|classpack|platform|evaluator|feedback|rubric|references|syllabus",
 "fields": {"subject": str, "unit": str (number only, e.g. "2"), "topic": str, "marks": int, "duration": int (minutes),
            "slides": int, "questions": int, "programme": str, "difficulty": "easy|moderate|hard",
            "indian": bool, "kind": "case_study_finder|pedagogy_designer|assignment_designer|course_planner|qt_teaching_agent|research_assistant",
            "words": int, "classSize": int, "strictness": "Strict|Lenient|Balanced"}}
Tools: cia = question paper / internal test; ppt = slides; classpack = lesson plan + slides + quiz for one class;
platform = case study, class activity, assignment, course plan, maths problem; evaluator = mark answer sheets;
feedback = feedback on an assignment; rubric = marking rubric; references = papers and readings; syllabus = the course syllabus.
Leave out any field the teacher did not say or clearly imply. Never invent course outcomes, marks or numbers.
"subject" is the course name (e.g. "Marketing Management"); "topic" is the specific topic inside it.
Correct obvious spelling mistakes and expand common abbreviations (HRM, OB, STP) in subject and topic."""

_ai_backoff_until = 0.0  # after a provider/network failure, skip AI parsing for a minute to keep Enter fast


def _ai_parse(query: str, tool: Optional[str], basic: Dict[str, Any], programmes: List[str], subjects: List[str]) -> Any:
    global _ai_backoff_until
    context = [f"Current page: {tool or 'home'}."]
    if programmes:
        context.append("Programmes at this college: " + ", ".join(programmes[:20]) + ".")
    if subjects:
        context.append("Courses this teacher has a syllabus for: " + "; ".join(subjects[:20]) + ".")
    prompt = "\n".join(context) + f"\nTeacher typed: {query}"
    try:
        return ask_ai_json(AI_PARSE_SYSTEM, [{"role": "user", "content": prompt}], temperature=0)
    except AINotReady as exc:
        if exc.code in ("provider_error", "network"):
            _ai_backoff_until = time.time() + 60
        raise


_INT_RANGES = {"marks": (1, 300), "duration": (5, 600), "slides": (1, 60), "questions": (1, 200),
               "words": (20, 1000), "classSize": (1, 1000)}
_STR_FIELDS = ("subject", "topic", "programme")


def merge_ai(basic: Dict[str, Any], ai: Any, query: str, tool: Optional[str], programmes: Iterable[str] = (),
             syllabi: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Merge the AI's reading over the basic parse. Numbers the basic parser read stay (they come from
    the teacher's own digits); text fields and anything the basic parser missed come from the AI;
    the syllabus is then re-matched with the AI's subject/unit/topic to complete the rest."""
    if not isinstance(ai, dict):
        return basic
    raw = ai.get("fields") if isinstance(ai.get("fields"), dict) else ai
    clean: Dict[str, Any] = {}
    for key, (lo, hi) in _INT_RANGES.items():
        try:
            v = int(float(raw.get(key)))
            if lo <= v <= hi:
                clean[key] = v
        except (TypeError, ValueError):
            pass
    for key in _STR_FIELDS:
        v = raw.get(key)
        if isinstance(v, str) and v.strip():
            clean[key] = v.strip()[:160]
    unit = raw.get("unit")
    if unit not in (None, ""):
        n = _roman_or_int(re.sub(r"(?i)^\s*(unit|module)\s*", "", str(unit)))
        if n:
            clean["unit"] = str(n)
    if raw.get("difficulty") in ("easy", "moderate", "hard"):
        clean["difficulty"] = raw["difficulty"]
    if isinstance(raw.get("indian"), bool):
        clean["indian"] = raw["indian"]
    if raw.get("kind") in KIND_LABELS:
        clean["kind"] = raw["kind"]
    if raw.get("strictness") in ("Strict", "Lenient", "Balanced"):
        clean["strictness"] = raw["strictness"]
    if "programme" in clean:
        prog = next((p for p in list(programmes) + DEFAULT_PROGRAMMES if _norm(p) == _norm(clean["programme"])), None)
        if prog:
            clean["programme"] = prog
        else:
            clean.pop("programme")

    out = {"tool": basic["tool"], "toolDetected": basic["toolDetected"],
           "fields": dict(basic["fields"]), "assumed": list(basic.get("assumed", []))}
    ai_tool = ai.get("tool")
    if not basic["toolDetected"] and ai_tool in VALID_TOOLS:
        out["tool"] = ai_tool
        out["toolDetected"] = True
    f = out["fields"]
    from_syllabus = "syllabusId" in f
    for key, value in clean.items():
        if key in _INT_RANGES and key in f and key not in out["assumed"]:
            continue  # the teacher typed this number
        if key in ("subject", "topic") and from_syllabus and key in f:
            continue  # their own syllabus wording wins
        if key == "unit" and "unit" in f and "unit" not in out["assumed"]:
            continue
        f[key] = value
        if key in out["assumed"]:
            out["assumed"].remove(key)

    # Complete from the syllabus using the AI's cleaner subject/unit/topic.
    if syllabi and not from_syllabus:
        hint = " ".join(str(f.get(k, "")) for k in ("subject", "topic")) + (f" unit {f['unit']}" if f.get("unit") else "")
        syl = match_syllabus(hint, syllabi, f.get("unit"))
        if syl and syl.get("subjectMatched"):
            f["subject"] = syl["subject"]
            f["syllabusId"] = syl["syllabusId"]
            if syl.get("unit") and syl["unit"] == f.get("unit", syl["unit"]):
                f.setdefault("unit", syl["unit"])
                if syl.get("unitTitle"):
                    f["unitTitle"] = syl["unitTitle"]
                    out["assumed"].append("unitTitle")
                if syl.get("topics"):
                    f["notes"] = "; ".join(syl["topics"])
                    out["assumed"].append("notes")
            if syl.get("cos"):
                f["cos"] = syl["cos"]
                out["assumed"].append("cos")
    target = out["tool"]
    if target == "cia" and f.get("marks"):
        if not f.get("duration"):
            f["duration"] = default_duration(f["marks"])
            out["assumed"].append("duration")
        if not f.get("format") or "format" in out["assumed"]:
            f["format"] = default_pattern(f["marks"], f.get("questions"), bool(f.get("mcq")), f.get("perQuestion"),
                                          bool(f.get("withCase")))
    instr = build_instructions(f, target)
    if instr:
        f["instructions"] = instr
    out["assumed"] = sorted(set(a for a in out["assumed"] if a in f))
    return out


# ---------------------------------------------------------------- suggestions

def _when(dt: Optional[datetime]) -> str:
    if not dt:
        return ""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    d = (now.date() - dt.date()).days
    if d <= 0:
        return "today"
    if d == 1:
        return "yesterday"
    if d < 7:
        return f"{d} days ago"
    return dt.strftime("%d %b")


def _q_url(tool: str, query: str) -> str:
    from urllib.parse import quote
    return f"{TOOL_URLS.get(tool, '/platform')}?q={quote(query)}"


def _all_match(q_tokens: List[str], text: str, partial_last: bool) -> bool:
    """Every typed word appears (Google-style AND), the last one possibly half-typed."""
    t_tokens = _content_tokens(text) + [w for w in _words(text) if w.isdigit()]
    for i, qt in enumerate(q_tokens):
        partial = partial_last and i == len(q_tokens) - 1
        if not any(_tok_match(qt, tt, partial) for tt in t_tokens):
            return False
    return True


def _typed_bits(fields: Dict[str, Any], tool: str) -> List[str]:
    """The settings the teacher typed, written back as short phrases ("20 marks", "45 min", "MBA")."""
    bits = []
    if fields.get("marks") and tool in ("cia", "evaluator", "home"):
        bits.append(f"{fields['marks']} marks")
    if fields.get("duration"):
        d = fields["duration"]
        bits.append(f"{d // 60} hour{'s' if d >= 120 else ''}" if d % 60 == 0 and d >= 60 else f"{d} min")
    if fields.get("slides") and tool in ("ppt", "home"):
        bits.append(f"{fields['slides']} slides")
    if fields.get("words") and tool in ("feedback", "home"):
        bits.append(f"{fields['words']} words")
    if fields.get("programme"):
        bits.append(fields["programme"])
    if fields.get("difficulty"):
        bits.append(fields["difficulty"])
    if fields.get("strictness") and tool in ("evaluator", "home"):
        bits.append(fields["strictness"].lower())
    if fields.get("wholeClass") and tool in ("evaluator", "home"):
        bits.append("whole class")
    if fields.get("indian") is True:
        bits.append("Indian examples")
    return bits


def _join(base: str, bits: List[str]) -> str:
    bits = [b for b in bits if b]
    return base + (", " + ", ".join(bits) if bits else "")


def suggest(q: str, tool: str, syllabi: List[Dict[str, Any]], recent: List[Dict[str, Any]],
            programmes: Iterable[str] = (), hidden_tools: Iterable[str] = (), limit: int = 8,
            subjects: Iterable[str] = ()) -> List[Dict[str, Any]]:
    """Typeahead suggestions, best first: other-tool hand-off, syllabus units/topics, recent work,
    then completed requests built from the typed words. Pure function (no AI, no database)."""
    raw = q or ""
    text = re.sub(r"\s+", " ", raw).strip()[:200]
    page_tool = tool if tool in VALID_TOOLS else None
    hidden = set(hidden_tools or ())
    out: List[Dict[str, Any]] = []
    seen = set()

    def add(item: Dict[str, Any]) -> None:
        key = (item.get("tool"), item["query"].lower().strip())  # same title twice in My Work: show the latest once
        if key in seen or len(out) >= limit or item.get("tool") in hidden:
            return
        seen.add(key)
        out.append(item)

    # Empty box: the teacher's latest work, like Google's recent searches.
    if not text:
        for r in recent:
            if page_tool and _work_tool(r["tool"]) != page_tool:
                continue
            add(_recent_item(r))
            if len(out) >= 5:
                break
        return out

    words = _words(text)
    partial_last = not raw.endswith(" ") and bool(words)
    # A half-typed last word ("unit 2 mark" on the way to "marketing") must not pick a tool or a number yet.
    settled = text
    if partial_last and words:
        last = words[-1]
        vocab = _vocab(syllabi)
        if not last.isdigit() and any(v != last and v.startswith(last) for v in vocab):
            settled = text[: text.lower().rfind(last)].rstrip()
    _, tspans = detect_tool(settled)
    typed, fspans = extract_fields(settled, programmes)  # only what the teacher typed
    parsed = parse_query(settled or text, page_tool, programmes, syllabi)
    detected = parsed["tool"] if parsed["toolDetected"] and settled else None
    fields = dict(parsed["fields"], **{k: v for k, v in typed.items() if k not in parsed["fields"]})
    target = page_tool or detected

    # Content words: what the request is about (no tool words, numbers or settings).
    content_text = _mask(settled, list(fspans) + list(tspans)) + text[len(settled):]
    core = _clean_phrase(re.sub(r"\s+", " ", content_text))
    q_tokens = [w for w in _content_tokens(content_text) if w not in FILLER]
    partial_ok = bool(partial_last and q_tokens and words[-1] == q_tokens[-1])

    # (0) typed for another tool -> offer to open it with these words
    other = bool(page_tool and detected and detected != page_tool)
    if other:
        add({"type": "tool", "label": f"Open {TOOL_NAMES[detected]} with this", "detail": text,
             "query": text, "tool": detected, "fields": fields, "href": _q_url(detected, text)})

    # (a) syllabus units and topics that contain every typed word
    syl_hits: List[Tuple[float, int, Dict[str, Any]]] = []
    if q_tokens:
        for si, s in enumerate(syllabi):
            subj = str(s.get("subject") or "")
            for u in _syllabus_units(s):
                if fields.get("unit") and u["number"] != fields["unit"]:
                    continue
                unit_text = f"{subj} {s.get('code') or ''} {u['title']}"
                for topic in [None] + u["topics"]:
                    hay = f"{unit_text} {topic or ''}"
                    if not _all_match(q_tokens, hay, partial_ok):
                        continue
                    focus = _content_tokens(topic or u["title"])
                    score = sum(1 for qt in q_tokens if any(_tok_match(qt, w, partial_ok) for w in focus))
                    score += 0.5 if topic is None else 0.0  # a whole unit first, then its topics
                    syl_hits.append((score, -si, {"s": s, "u": u, "topic": topic}))
    syl_hits.sort(key=lambda x: (-x[0], -x[1]))
    tools_for_syl = [target] if target else [t for t in ("classpack", "cia", "ppt") if t not in hidden]
    max_syl = 5 if target else 3
    n_syl = 0
    for _, _, hit in syl_hits:
        if n_syl >= max_syl:
            break
        s, u, topic = hit["s"], hit["u"], hit["topic"]
        subj = s.get("subject") or ""
        unit_bit = f"Unit {u['number']}"
        label = topic or (f"{unit_bit}: {u['title']}" if u["title"] else unit_bit)
        f2: Dict[str, Any] = {"subject": subj, "unit": u["number"], "syllabusId": s.get("id")}
        if u["title"]:
            f2["unitTitle"] = u["title"]
        if topic or u["title"]:
            f2["topic"] = topic or u["title"]
        if u["topics"]:
            f2["notes"] = "; ".join(u["topics"])
        cos = _outcomes_text(s)
        if cos:
            f2["cos"] = cos
        if s.get("programme"):
            prog = next((p for p in list(programmes) + DEFAULT_PROGRAMMES if _norm(p) == _norm(s["programme"])), None)
            if prog:
                f2["programme"] = prog
        for k in ("marks", "duration", "slides", "programme", "questions", "difficulty", "indian", "kind",
                  "words", "strictness", "wholeClass"):
            if k in typed:
                f2[k] = typed[k]
        tools_here = tools_for_syl if (target or n_syl == 0) else tools_for_syl[:1]
        for t in tools_here:
            if t == "cia" and f2.get("marks"):
                f2 = dict(f2, duration=f2.get("duration") or default_duration(f2["marks"]),
                          format=default_pattern(f2["marks"], f2.get("questions"), bool(fields.get("mcq"))))
            core_q = f"{subj} unit {u['number']}" + (f" {topic}" if topic else "")
            query = _join(f"{core_q} {TOOL_NOUNS[t]}", _typed_bits(typed, t))
            detail = " · ".join(x for x in [unit_bit if topic else "", subj, "" if page_tool else TOOL_NAMES[t]] if x)
            add({"type": "syllabus", "label": label, "detail": detail, "query": query, "tool": t,
                 "fields": f2, "href": _q_url(t, query)})
        n_syl += 1

    # (b) recent work whose title has every typed word
    if q_tokens:
        n = 0
        for r in recent:
            if page_tool and _work_tool(r["tool"]) != page_tool:
                continue
            if _all_match(q_tokens, r["title"], partial_ok):
                add(_recent_item(r))
                n += 1
                if n >= 3:
                    break

    # (c) completed requests built from the typed words
    if core or typed:
        tpl_tools = [detected] if other else ([target] if target else ["classpack", "cia", "ppt", "platform"])
        phrases = list(subjects) + [str(s.get("subject") or "") for s in syllabi]
        for s in syllabi:  # also finish half-typed unit titles and topics ("seg" -> "Segmentation ...")
            for u in _syllabus_units(s):
                phrases.append(u["title"])
                phrases.extend(u["topics"])
        for r in recent:
            phrases.extend(p.strip() for p in str(r.get("title") or "").split("·"))
        done = _complete_subject(core, phrases) if partial_last else None
        last = (_content_tokens(core) or [""])[-1]
        vocab = _vocab(syllabi) | {w for r in recent for w in _words(str(r.get("title") or ""))}
        if partial_last and not done and last and len(last) < 5 and last not in vocab:
            return out[:limit]  # don't build requests around a half-typed fragment like "seg"
        for t, query in _templates(done or core, typed, tpl_tools, text if detected in tpl_tools and not page_tool and not done else ""):
            add({"type": "template", "label": query,
                 "detail": "" if page_tool and t == page_tool else TOOL_NAMES.get(t, ""),
                 "query": query, "tool": t, "fields": parse_query(query, t, programmes, syllabi)["fields"],
                 "href": _q_url(t, query)})
    return out[:limit]


def _complete_subject(core: str, extra: List[str]) -> Optional[str]:
    """"consumer beh" -> "Consumer Behaviour": finish a half-typed course name."""
    toks = _content_tokens(core)
    if not toks or len(toks[-1]) < 3:
        return None
    names = [n for n in dict.fromkeys(list(extra) + KNOWN_SUBJECTS) if n]
    hits = [n for n in names if len(_content_tokens(n)) >= len(toks) and _all_match(toks, n, True)
            and _tok_match(toks[0], _content_tokens(n)[0], True)]
    if not hits:
        return None
    best = min(hits, key=len)
    return None if _norm(best) == _norm(core) else best


def _vocab(syllabi: List[Dict[str, Any]]) -> set:
    v = set()
    for name in KNOWN_SUBJECTS:
        v.update(_words(name))
    for s in syllabi:
        v.update(_words(str(s.get("subject") or "")))
        for u in _syllabus_units(s):
            v.update(_words(u["title"]))
            for t in u["topics"]:
                v.update(_words(t))
    return v


def _work_tool(tool: str) -> str:
    return "evaluator" if tool == "batch" else tool


def _recent_item(r: Dict[str, Any]) -> Dict[str, Any]:
    from urllib.parse import quote
    tool = _work_tool(r["tool"])
    url = TOOL_URLS.get(tool, "/my-work")
    return {"type": "recent", "label": r["title"],
            "detail": " · ".join(x for x in [TOOL_NAMES.get(tool, ""), _when(r.get("updatedAt"))] if x),
            "query": r["title"], "tool": tool, "fields": {}, "href": f"{url}?open={quote(str(r['id']))}"}


def _templates(core: str, fields: Dict[str, Any], tools: List[str], typed: str = "") -> List[Tuple[str, str]]:
    """Complete the typed words into whole requests: "<words> question paper, 20 marks, 45 min".
    `typed` is the teacher's own text when it already names the tool (then it is completed, not reworded)."""
    out: List[Tuple[str, str]] = []
    unit = f"unit {fields['unit']} " if fields.get("unit") else ""
    subject = core or ""
    topic_words = (unit + subject).strip()
    if not topic_words:
        return out
    for t in tools:
        bits = _typed_bits(fields, t)
        if t == "cia":
            base = f"{topic_words} question paper"
            if not fields.get("marks"):
                out += [("cia", _join(base, ["20 marks", "45 min"] + bits)), ("cia", _join(base, ["50 marks", "2 hours"] + bits))]
                if not fields.get("mcq"):
                    out.append(("cia", _join(f"{topic_words} MCQ test", ["10 marks"] + bits)))
            elif not fields.get("duration") or "duration" in fields.get("_assumed", []):
                d = default_duration(fields["marks"])
                out.append(("cia", _join(base, [b for b in bits if not b.endswith("min")] + [f"{d} min"])))
            else:
                out.append(("cia", _join(base, bits)))
        elif t == "ppt":
            base = f"slides on {topic_words}"
            if not fields.get("duration"):
                out.append(("ppt", _join(base, bits + ["60 min"])))
            if fields.get("indian") is None:
                out.append(("ppt", _join(base + " with Indian examples", bits)))
            if not fields.get("slides"):
                out.append(("ppt", _join(base, bits + ["10 slides with a class activity"])))
            if fields.get("duration") and fields.get("indian") is not None and fields.get("slides"):
                out.append(("ppt", _join(base, bits)))
        elif t == "classpack":
            base = f"class pack on {topic_words}"
            if not fields.get("duration"):
                out += [("classpack", _join(base, bits + ["60 min"])), ("classpack", _join(base, bits + ["45 min"]))]
            else:
                out.append(("classpack", _join(base, bits)))
        elif t == "platform":
            kind = fields.get("kind")
            names = {"case_study_finder": "case study on", "pedagogy_designer": "class activity on",
                     "assignment_designer": "assignment on", "course_planner": "course plan for",
                     "research_assistant": "literature review on", "qt_teaching_agent": "solve a problem on"}
            order = [kind] if kind in names else ["case_study_finder", "pedagogy_designer", "assignment_designer"]
            for k in order:
                tail = " with rubric" if k == "assignment_designer" else ""
                out.append(("platform", _join(f"{names[k]} {topic_words}{tail}", bits)))
            if kind in names and fields.get("indian") is None:
                out.append(("platform", _join(f"{names[kind]} {topic_words} with Indian examples", bits)))
        elif t == "evaluator":
            base = f"mark {topic_words} answer sheets"
            if not fields.get("marks"):
                out.append(("evaluator", _join(base, bits + ["20 marks"])))
            if not fields.get("wholeClass"):
                out.append(("evaluator", _join(base + " for the whole class", [b for b in bits if b != "whole class"])))
            if not fields.get("strictness"):
                out.append(("evaluator", _join(base, bits + ["strict"])))
        elif t == "feedback":
            base = f"feedback on {topic_words} assignment"
            if not fields.get("words"):
                out += [("feedback", _join(base, bits + ["150 words"])), ("feedback", _join(base, bits + ["100 words"]))]
            else:
                out.append(("feedback", _join(base, bits)))
        elif t == "rubric":
            out += [("rubric", _join(f"rubric for {topic_words}", bits)), ("rubric", _join(f"rubric for {topic_words} with 4 levels", bits))]
        elif t == "references":
            out += [("references", f"references on {topic_words}"), ("references", f"recent research papers on {topic_words}")]
        elif t == "syllabus":
            out.append(("syllabus", f"{topic_words} syllabus"))
    if typed and tools and len(tools) == 1:
        out.insert(0, (tools[0], typed))
    return out


# ---------------------------------------------------------------- data for the current teacher

def _teacher_context() -> Dict[str, Any]:
    from saas import institution_programmes
    inst = current_user.institution
    settings = (inst.settings if inst else {}) or {}
    return {
        "programmes": institution_programmes(inst),
        "syllabi": visible_syllabi(),
        "subjects": [s.name for s in current_user.subjects],
        "hidden": [t for t in settings.get("hidden_tools", []) if t in VALID_TOOLS],
    }


def visible_syllabi() -> List[Dict[str, Any]]:
    """The teacher's own syllabi plus those shared in their college (never another college's)."""
    from sqlalchemy import or_

    from saas.models import Syllabus
    from saas.tenancy import scoped

    rows = (scoped(Syllabus)
            .filter(or_(Syllabus.owner_id == current_user.id, Syllabus.shared.is_(True)))
            .order_by(Syllabus.updated_at.desc()).limit(40).all())
    out = []
    for r in rows:
        data = r.data or {}
        out.append({"id": r.id, "subject": r.subject, "code": r.code or "", "programme": r.programme or "",
                    "semester": r.semester or "", "mine": r.owner_id == current_user.id,
                    "outcomes": data.get("outcomes") or [], "units": data.get("units") or []})
    return out


def _recent_work() -> List[Dict[str, Any]]:
    from saas.models import WorkItem
    from saas.tenancy import own_work

    rows = (own_work().with_entities(WorkItem.public_id, WorkItem.tool, WorkItem.title, WorkItem.updated_at)
            .order_by(WorkItem.updated_at.desc()).limit(80).all())
    return [{"id": r[0], "tool": r[1], "title": r[2] or "Untitled", "updatedAt": r[3]} for r in rows]


# ---------------------------------------------------------------- routes

@bp.get("/api/ask/suggest")
def api_suggest():
    q = request.args.get("q", "")[:200]
    tool = request.args.get("tool", "home")
    ctx = _teacher_context()
    items = suggest(q, tool, ctx["syllabi"], _recent_work(), ctx["programmes"], ctx["hidden"], subjects=ctx["subjects"])
    resp = jsonify({"suggestions": items})
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.post("/api/ask/parse")
def api_parse():
    data = request.get_json(silent=True) or {}
    query = str(data.get("query") or "").strip()[:500]
    tool = data.get("tool") if data.get("tool") in VALID_TOOLS else None
    if not query:
        return jsonify({"error": "Type what you need first."}), 400
    ctx = _teacher_context()
    result = parse_query(query, tool, ctx["programmes"], ctx["syllabi"], ctx["subjects"])
    read_by = "basic"
    if data.get("ai", True) is not False and time.time() >= _ai_backoff_until:
        subjects = [s["subject"] for s in ctx["syllabi"]] + ctx["subjects"]
        ai = optional_ai(_ai_parse, query, tool, result, ctx["programmes"], subjects)
        if isinstance(ai, dict):
            result = merge_ai(result, ai, query, tool, ctx["programmes"], ctx["syllabi"])
            read_by = "ai"
    result["readBy"] = read_by
    result["url"] = TOOL_URLS.get(result["tool"], "/platform")
    return jsonify(result)


@bp.get("/ask")
def ask_redirect():
    """Home query box without JavaScript (and the Ctrl K "Ask" item): send the query to the right tool."""
    query = request.args.get("q", "").strip()[:500]
    if not query:
        return redirect("/")
    ctx = _teacher_context()
    result = parse_query(query, None, ctx["programmes"], ctx["syllabi"], ctx["subjects"])
    tool = result["tool"] if result["tool"] not in ctx["hidden"] else "platform"
    return redirect(_q_url(tool, query))
