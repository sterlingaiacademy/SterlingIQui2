"""
Dedicated backend service for the CIA Question Paper Setter app.
Loads skills/cia-question-setter/SKILL.md and runs multi-turn generation
via Anthropic Claude, Google Gemini, or OpenAI.
"""

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
import requests


SKILL_PATH = Path(__file__).resolve().parent / "skills" / "cia-question-setter" / "SKILL.md"
SUPPORTED_PROVIDERS = ("anthropic", "gemini", "openai")


def load_skill_prompt() -> str:
    """Read SKILL.md and strip optional YAML frontmatter."""
    raw = SKILL_PATH.read_text(encoding="utf-8")
    return re.sub(r"^---\s*\n.*?\n---\s*\n", "", raw, count=1, flags=re.DOTALL).strip()


def resolve_cia_ai_config(
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Optional[str]]:
    """Resolve provider and API key from request overrides or environment."""
    req_provider = (provider or "").strip().lower()
    req_key = (api_key or "").strip()

    if req_key:
        chosen = req_provider if req_provider in SUPPORTED_PROVIDERS else "anthropic"
        return {"provider": chosen, "api_key": req_key}

    env_keys = {
        "anthropic": os.getenv("ANTHROPIC_API_KEY", "").strip(),
        "gemini": os.getenv("GEMINI_API_KEY", "").strip(),
        "openai": os.getenv("OPENAI_API_KEY", "").strip(),
    }

    if req_provider in SUPPORTED_PROVIDERS and env_keys.get(req_provider):
        return {"provider": req_provider, "api_key": env_keys[req_provider]}

    for name in SUPPORTED_PROVIDERS:
        if env_keys[name]:
            return {"provider": name, "api_key": env_keys[name]}

    return {"provider": None, "api_key": None}


def generate_cia_response(
    messages: List[Dict[str, str]],
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate a CIA paper, then re-check its marks and Bloom's totals in code."""
    result = _generate_cia_raw(messages, provider, api_key)
    result["reply"] = verify_cia_paper(result["reply"], _stated_total(messages))
    return result


def _generate_cia_raw(
    messages: List[Dict[str, str]],
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Run the CIA Question Setter skill against Anthropic, Gemini, or OpenAI."""
    cfg = resolve_cia_ai_config(provider, api_key)
    active_provider = cfg["provider"]
    active_key = cfg["api_key"]

    if not active_provider or not active_key:
        raise ValueError(
            "No AI API key configured. Add an Anthropic, Gemini, or OpenAI key in the CIA Setter settings."
        )

    cleaned_messages = [
        {
            "role": "assistant" if m.get("role") == "assistant" else "user",
            "content": str(m.get("content") or "").strip(),
        }
        for m in messages
        if str(m.get("content") or "").strip()
    ]
    if not cleaned_messages:
        raise ValueError("Please provide a message or paper details.")

    system_prompt = load_skill_prompt()

    if active_provider == "anthropic":
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": active_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        payload = {
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 4096,
            "system": system_prompt,
            "messages": cleaned_messages,
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=60)
        if resp.status_code != 200:
            raise RuntimeError(f"Anthropic API error ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        blocks = data.get("content", [])
        reply_text = "\n".join(
            b.get("text", "") for b in blocks if b.get("type") == "text"
        ).strip()
        return {"reply": reply_text, "provider": "anthropic"}

    if active_provider == "gemini":
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={active_key}"
        )
        contents = [
            {
                "role": "model" if m["role"] == "assistant" else "user",
                "parts": [{"text": m["content"]}],
            }
            for m in cleaned_messages
        ]
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.4},
        }
        resp = requests.post(url, json=payload, timeout=60)
        if resp.status_code != 200:
            raise RuntimeError(f"Gemini API error ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        reply_text = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        )
        return {"reply": reply_text, "provider": "gemini"}

    if active_provider == "openai":
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {active_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": "gpt-4o-mini",
            "temperature": 0.4,
            "messages": [{"role": "system", "content": system_prompt}, *cleaned_messages],
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=60)
        if resp.status_code != 200:
            raise RuntimeError(f"OpenAI API error ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        reply_text = data["choices"][0]["message"]["content"].strip()
        return {"reply": reply_text, "provider": "openai"}

    raise ValueError(f"Unsupported AI provider: {active_provider}")


# ---------------------------------------------------------------------------
# Marks verification. The AI's own "Marks check" and "Bloom's mix" lines are
# not trusted: they are recomputed here from the [COx | Lx | n marks] tags.
# ---------------------------------------------------------------------------

_TAG_RE = re.compile(r"\[\s*CO[^|\]]*\|\s*L([1-6])\s*\|\s*(\d+(?:\.\d+)?)\s*marks?\s*\]", re.I)
_Q_START_RE = re.compile(r"^\s*\**\s*Q?\s*(\d+)\s*[.):]", re.I)
_SUB_RE = re.compile(r"^\s*\(?([a-h])\)\s")
_FACULTY_RE = re.compile(r"^.*FACULTY ONLY.*$", re.I | re.M)
_SPLIT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*marks?\b", re.I)


def _num(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else f"{x:g}"


def _stated_total(messages: List[Dict[str, str]]) -> Optional[float]:
    for m in reversed(messages or []):
        if m.get("role") == "assistant":
            continue
        hit = re.search(r"total(?:\s*marks)?\s*[:=-]?\s*(\d+(?:\.\d+)?)", str(m.get("content") or ""), re.I)
        if hit:
            return float(hit.group(1))
    return None


def _parse_questions(student_part: str) -> List[Dict[str, Any]]:
    """Return [{label, marks, levels:[(level, marks)], subs:{'a': marks}}] in paper order."""
    questions: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None
    sub_letter: Optional[str] = None
    for line in student_part.splitlines():
        qm = _Q_START_RE.match(line)
        if qm:
            current = {"label": qm.group(1), "tags": [], "subs": {}}
            questions.append(current)
            sub_letter = None
        sm = _SUB_RE.match(line)
        if sm:
            sub_letter = sm.group(1).lower()
        if current is None:
            continue
        for lvl, mk in _TAG_RE.findall(line):
            current["tags"].append((int(lvl), float(mk), sub_letter))
    for q in questions:
        tags = q.pop("tags")
        subs = [t for t in tags if t[2]]
        whole = [t for t in tags if not t[2]]
        # A parent tag that merely repeats the sum of its parts is not counted twice.
        if subs and whole and abs(sum(t[1] for t in whole) - sum(t[1] for t in subs)) < 1e-9:
            tags = subs
        q["levels"] = [(t[0], t[1]) for t in tags]
        q["marks"] = sum(t[1] for t in tags)
        q["subs"] = {t[2]: t[1] for t in subs}
    return [q for q in questions if q["levels"]]


def _check_answer_key(faculty_part: str, questions: List[Dict[str, Any]]) -> List[str]:
    """Flag answer-key mark splits that do not add up to the question's marks.

    Splits are read from brackets, e.g. "(1 mark for X, 1 mark for Y)", and added
    up over all lines of a question (or sub-part) before comparing.
    """
    by_label = {q["label"]: q for q in questions}
    found: Dict[Any, float] = {}
    uncheckable = set()
    order: List[Any] = []
    current: Optional[Dict[str, Any]] = None
    sub: Optional[str] = None
    for line in faculty_part.splitlines():
        qm = _Q_START_RE.match(line)
        if qm:
            current = by_label.get(qm.group(1))
            sub = None
            rest = line[qm.end():]
        else:
            rest = line
        if current is None:
            continue
        sm = re.match(r"\s*\(?([a-h])\)\s", rest)
        if sm and sm.group(1).lower() in current["subs"]:
            sub = sm.group(1).lower()
        key = (current["label"], sub if current["subs"] else None)
        for text in re.findall(r"\(([^()]*\bmarks?\b[^()]*)\)", rest, re.I):
            if key not in found:
                found[key] = 0.0
                order.append(key)
            if re.search(r"\b(each|per|every)\b|×|\bx\s*\d", text, re.I):
                uncheckable.add(key)  # "2 marks for each point" needs the count
            found[key] += sum(float(n) for n in _SPLIT_RE.findall(text))

    problems: List[str] = []
    for key in order:
        label, sub = key
        if key in uncheckable or not found[key]:
            continue
        q = by_label[label]
        target = q["subs"].get(sub) if sub else (None if q["subs"] else q["marks"])
        if target is None or abs(found[key] - target) < 1e-9:
            continue
        name = f"Q{label}" + (f"({sub})" if sub else "")
        unit = "mark" if found[key] == 1 else "marks"
        problems.append(
            f"CHECK: the answer-key split for {name} adds up to {_num(found[key])} {unit}, "
            f"but the question carries {_num(target)}. Fix the split before using this key."
        )
    return problems


def verify_cia_paper(reply: str, stated_total: Optional[float]) -> str:
    if not reply:
        return reply
    fac = _FACULTY_RE.search(reply)
    student_part = reply[: fac.start()] if fac else reply
    questions = _parse_questions(student_part)
    if not questions:
        return reply  # not a paper (a question back to the faculty, a short answer, etc.)

    paper_total = sum(q["marks"] for q in questions)
    parts = " + ".join(_num(q["marks"]) for q in questions)
    if stated_total is None or abs(paper_total - stated_total) < 1e-9:
        marks_line = f"Marks check: {parts} = {_num(paper_total)} ✔"
    else:
        marks_line = (
            f"Marks check: {parts} = {_num(paper_total)} ✘ CHECK: the questions add up to "
            f"{_num(paper_total)} marks, but the paper should total {_num(stated_total)}."
        )
    buckets = [0.0, 0.0, 0.0]
    for q in questions:
        for lvl, mk in q["levels"]:
            buckets[0 if lvl <= 2 else 1 if lvl <= 4 else 2] += mk
    pct = [round(100 * b / paper_total) if paper_total else 0 for b in buckets]
    bloom_line = (
        f"Bloom's mix: Remember/Understand {_num(buckets[0])} marks ({pct[0]}%) | "
        f"Apply/Analyse {_num(buckets[1])} marks ({pct[1]}%) | "
        f"Evaluate/Create {_num(buckets[2])} marks ({pct[2]}%)"
    )

    if not fac:
        # Student-only copy: never add faculty lines; only warn when the total is wrong.
        if "✘" in marks_line:
            return reply.rstrip() + "\n\n" + marks_line
        return reply

    faculty_part = reply[fac.start():]
    lines = faculty_part.splitlines()
    out, seen_marks, seen_bloom = [], False, False
    for line in lines:
        bare = line.strip().lstrip("*").strip().lower()
        if bare.startswith("marks check"):
            out.append(marks_line); seen_marks = True
        elif bare.startswith("bloom"):
            out.append(bloom_line); seen_bloom = True
        else:
            out.append(line)
    insert = [l for l, seen in ((marks_line, seen_marks), (bloom_line, seen_bloom)) if not seen]
    if insert:
        out[1:1] = insert
    faculty_part = "\n".join(out)
    problems = _check_answer_key(faculty_part, questions)
    if problems:
        faculty_part = faculty_part.rstrip() + "\n\n" + "\n".join(problems)
    return student_part + faculty_part
