"""
Dedicated backend service for the Assessment & Feedback Automation app.
Loads skills/assessment-feedback-automation/SKILL.md and handles both
rubric-based feedback drafting (text or images) and Make.com workflow guidance.
"""

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
import requests

from reply_cleanup import clean_document_reply


SKILL_PATH = (
    Path(__file__).resolve().parent
    / "skills"
    / "assessment-feedback-automation"
    / "SKILL.md"
)
SUPPORTED_PROVIDERS = ("anthropic", "gemini", "openai")


def load_feedback_skill_prompt() -> str:
    """Read SKILL.md and strip YAML frontmatter."""
    raw = SKILL_PATH.read_text(encoding="utf-8")
    return re.sub(r"^---\s*\n.*?\n---\s*\n", "", raw, count=1, flags=re.DOTALL).strip()


def resolve_feedback_ai_config(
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


def generate_feedback_response(
    messages: List[Dict[str, Any]],
    images: Optional[List[str]] = None,
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    result = _generate_feedback_raw(messages=messages, images=images, provider=provider, api_key=api_key)
    if result.get("reply"):
        result["reply"] = clean_document_reply(result["reply"])
    return result


def _generate_feedback_raw(
    messages: List[Dict[str, Any]],
    images: Optional[List[str]] = None,
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Run the Assessment & Feedback Automation skill against Anthropic, Gemini, or OpenAI."""
    cfg = resolve_feedback_ai_config(provider, api_key)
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
        raise ValueError("Please provide a rubric and student answer, or a Make.com workflow question.")

    parsed_images = [p for p in (_parse_data_url(u) for u in (images or [])) if p]
    system_prompt = load_feedback_skill_prompt()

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
            "temperature": 0.3,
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
            "generationConfig": {"temperature": 0.3},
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
