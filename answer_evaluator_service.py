"""
Dedicated backend service for the Student Answer Sheet Evaluator app.
Loads skills/answer-sheet-evaluator/SKILL.md and evaluates typed or imaged
student answer sheets via OpenAI, Google Gemini, or Anthropic Claude.
"""

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
import requests

from reply_cleanup import clean_document_reply


SKILL_PATH = Path(__file__).resolve().parent / "skills" / "answer-sheet-evaluator" / "SKILL.md"
SUPPORTED_PROVIDERS = ("anthropic", "gemini", "openai")


def load_evaluator_skill_prompt() -> str:
    """Read SKILL.md and strip YAML frontmatter."""
    raw = SKILL_PATH.read_text(encoding="utf-8")
    return re.sub(r"^---\s*\n.*?\n---\s*\n", "", raw, count=1, flags=re.DOTALL).strip()


def resolve_evaluator_ai_config(
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Optional[str]]:
    """Resolve active AI provider and key from overrides or environment."""
    req_provider = (provider or "").strip().lower()
    req_key = (api_key or "").strip()

    if req_key:
        chosen = req_provider if req_provider in SUPPORTED_PROVIDERS else "openai"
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


def _parse_data_url(data_url: str) -> Optional[Dict[str, str]]:
    """Extract media_type and base64 payload from a data URL."""
    m = re.match(r"^data:(image/[a-zA-Z0-9.+-]+);base64,(.+)$", data_url.strip(), re.DOTALL)
    if not m:
        return None
    return {"media_type": m.group(1), "data": m.group(2)}


def generate_evaluation_response(
    messages: List[Dict[str, Any]],
    images: Optional[List[str]] = None,
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    result = _generate_evaluation_raw(messages=messages, images=images, provider=provider, api_key=api_key)
    if _asked_instead_of_marking(messages, result.get("reply") or ""):
        # The teacher gave everything needed; ask once more for the report.
        nudge = list(messages) + [
            {"role": "assistant", "content": result["reply"]},
            {"role": "user", "content": _MARK_NOW},
        ]
        retry = _generate_evaluation_raw(messages=nudge, images=images, provider=provider, api_key=api_key)
        if retry.get("reply") and "Total Marks Awarded" in retry["reply"]:
            result = retry
    if result.get("reply"):
        result["reply"] = ensure_off_rubric_checks(clean_document_reply(result["reply"]))
    return result


_MARK_NOW = (
    "Everything you need is in my first message: the question paper, the answer key / rubric, "
    "the total marks (the line \"Total Marks:\") and the student's answer sheet. Please give the full "
    "report now. If part of an answer is unreadable, mark what you can and flag it with CHECK."
)


def _asked_instead_of_marking(messages: List[Dict[str, Any]], reply: str) -> bool:
    """True when a first-turn request had all four inputs but the reply is only a question."""
    users = [m for m in messages if m.get("role") == "user"]
    if len(users) != 1 or not reply or "Total Marks Awarded" in reply:
        return False
    first = str(users[0].get("content") or "")
    has_inputs = all(re.search(p, first, re.I) for p in (
        r"Total Marks:\s*\d", r"Question Paper:\s*\S", r"(Answer Key|Rubric)[^:\n]*:\s*\S", r"Answer Sheet:\s*\S",
    ))
    return has_inputs and len(reply) < 600 and "?" in reply


_OFF_RUBRIC_RE = re.compile(
    r"not (?:as )?(?:per|in|covered by|part of|listed in) (?:the )?(?:rubric|answer key|key|marking scheme)"
    r"|outside (?:the )?(?:rubric|key)|valid but not",
    re.I,
)


def ensure_off_rubric_checks(report: str) -> str:
    """If a justification says a point was not in the rubric, make sure the teacher is asked to review it."""
    flagged = []
    for line in report.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and _OFF_RUBRIC_RE.search(line) and "CHECK" not in line:
            flagged.append(cells[0])
    if not flagged:
        return report
    items = "\n".join(
        f"- Q{q.lstrip('Qq')}: the student made a point that is not in the answer key. "
        f"Decide whether it is valid and should earn marks."
        for q in dict.fromkeys(flagged)
    )
    lines = report.splitlines()
    for i, line in enumerate(lines):
        if "teacher review needed" in line.lower():
            head, _, tail = line.partition(":")
            tail_clean = tail.replace("*", "").strip().rstrip(".").lower()
            if tail_clean in ("none", "nil", "no items", "") :
                lines[i] = head + ":" if tail else line
                lines.insert(i + 1, items)
            else:
                # keep existing items, add ours after the heading block
                j = i + 1
                while j < len(lines) and lines[j].strip().startswith(("-", "*", "•")):
                    j += 1
                lines.insert(j, items)
            note = "Total is provisional until the teacher reviews the CHECK items."
            if note.lower() not in report.lower():
                lines.insert(i + 2 if tail_clean in ("none", "nil", "no items", "") else j + 1, note)
            # Drop a leftover "- None." bullet now that the section has items.
            lines = [l for l in lines if not re.fullmatch(r"\s*[-*•]\s*(none|nil)\.?\s*", l, re.I)]
            return "\n".join(lines)
    return report.rstrip() + "\n\n**Teacher Review Needed (`CHECK`)**:\n" + items


def _generate_evaluation_raw(
    messages: List[Dict[str, Any]],
    images: Optional[List[str]] = None,
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Run the Answer Sheet Evaluator skill against Anthropic, Gemini, or OpenAI."""
    cfg = resolve_evaluator_ai_config(provider, api_key)
    active_provider = cfg["provider"]
    active_key = cfg["api_key"]

    if not active_provider or not active_key:
        raise ValueError(
            "No AI API key configured in .env. Please set GEMINI_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY."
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
        raise ValueError("Please provide the question paper, rubric, total marks, and answer sheet.")

    parsed_images = [p for p in (_parse_data_url(u) for u in (images or [])) if p]
    system_prompt = load_evaluator_skill_prompt()

    if active_provider == "openai":
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {active_key}",
            "Content-Type": "application/json",
        }
        api_messages: List[Dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        for idx, msg in enumerate(cleaned_messages):
            if idx == 0 and msg["role"] == "user" and parsed_images:
                content_parts: List[Dict[str, Any]] = [{"type": "text", "text": msg["content"]}]
                for img in parsed_images:
                    content_parts.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:{img['media_type']};base64,{img['data']}"},
                    })
                api_messages.append({"role": "user", "content": content_parts})
            else:
                api_messages.append(msg)

        payload = {
            "model": "gpt-4o-mini",
            "temperature": 0.2,
            "messages": api_messages,
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=90)
        if resp.status_code != 200:
            raise RuntimeError(f"OpenAI API error ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        reply_text = data["choices"][0]["message"]["content"].strip()
        return {"reply": reply_text, "provider": "openai"}

    if active_provider == "gemini":
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={active_key}"
        )
        contents: List[Dict[str, Any]] = []
        for idx, msg in enumerate(cleaned_messages):
            parts: List[Dict[str, Any]] = [{"text": msg["content"]}]
            if idx == 0 and msg["role"] == "user" and parsed_images:
                for img in parsed_images:
                    parts.append({
                        "inline_data": {
                            "mime_type": img["media_type"],
                            "data": img["data"],
                        }
                    })
            contents.append({
                "role": "model" if msg["role"] == "assistant" else "user",
                "parts": parts,
            })

        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.2},
        }
        resp = requests.post(url, json=payload, timeout=90)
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

    if active_provider == "anthropic":
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": active_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        api_messages = []
        for idx, msg in enumerate(cleaned_messages):
            if idx == 0 and msg["role"] == "user" and parsed_images:
                content_blocks: List[Dict[str, Any]] = []
                for img in parsed_images:
                    content_blocks.append({
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": img["media_type"],
                            "data": img["data"],
                        },
                    })
                content_blocks.append({"type": "text", "text": msg["content"]})
                api_messages.append({"role": "user", "content": content_blocks})
            else:
                api_messages.append(msg)

        payload = {
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 4096,
            "system": system_prompt,
            "messages": api_messages,
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=90)
        if resp.status_code != 200:
            raise RuntimeError(f"Anthropic API error ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        blocks = data.get("content", [])
        reply_text = "\n".join(
            b.get("text", "") for b in blocks if b.get("type") == "text"
        ).strip()
        return {"reply": reply_text, "provider": "anthropic"}

    raise ValueError(f"Unsupported AI provider: {active_provider}")
