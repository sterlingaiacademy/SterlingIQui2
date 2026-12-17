"""Shared LLM client for the Faculty Platform (reads keys from .env)."""

import os
from typing import Any, Dict, List, Optional
import requests


SUPPORTED_PROVIDERS = ("openai", "gemini", "anthropic")


def resolve_platform_ai_config(
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Optional[str]]:
    req_provider = (provider or "").strip().lower()
    req_key = (api_key or "").strip()

    if req_key:
        chosen = req_provider if req_provider in SUPPORTED_PROVIDERS else "openai"
        return {"provider": chosen, "api_key": req_key}

    env_keys = {
        "openai": os.getenv("OPENAI_API_KEY", "").strip(),
        "gemini": os.getenv("GEMINI_API_KEY", "").strip(),
        "anthropic": os.getenv("ANTHROPIC_API_KEY", "").strip(),
    }

    if req_provider in SUPPORTED_PROVIDERS and env_keys.get(req_provider):
        return {"provider": req_provider, "api_key": env_keys[req_provider]}

    for name in SUPPORTED_PROVIDERS:
        if env_keys[name]:
            return {"provider": name, "api_key": env_keys[name]}

    return {"provider": None, "api_key": None}


def call_llm(
    system_prompt: str,
    messages: List[Dict[str, str]],
    temperature: float = 0.3,
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    cfg = resolve_platform_ai_config(provider, api_key)
    active_provider = cfg["provider"]
    active_key = cfg["api_key"]

    if not active_provider or not active_key:
        raise ValueError(
            "No AI API key configured in .env. Add OPENAI_API_KEY, GEMINI_API_KEY, or ANTHROPIC_API_KEY."
        )

    cleaned = [
        {
            "role": "assistant" if m.get("role") == "assistant" else "user",
            "content": str(m.get("content") or "").strip(),
        }
        for m in messages
        if str(m.get("content") or "").strip()
    ]
    if not cleaned:
        raise ValueError("Please enter a prompt or topic.")

    if active_provider == "openai":
        resp = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {active_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "gpt-4o-mini",
                "temperature": temperature,
                "messages": [{"role": "system", "content": system_prompt}, *cleaned],
            },
            timeout=90,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"OpenAI API error ({resp.status_code}): {resp.text[:300]}")
        reply = resp.json()["choices"][0]["message"]["content"].strip()
        return {"reply": reply, "provider": "openai"}

    if active_provider == "gemini":
        contents = [
            {
                "role": "model" if m["role"] == "assistant" else "user",
                "parts": [{"text": m["content"]}],
            }
            for m in cleaned
        ]
        resp = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={active_key}",
            json={
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": contents,
                "generationConfig": {"temperature": temperature},
            },
            timeout=90,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Gemini API error ({resp.status_code}): {resp.text[:300]}")
        reply = (
            resp.json()
            .get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        )
        return {"reply": reply, "provider": "gemini"}

    if active_provider == "anthropic":
        resp = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": active_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json={
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 4096,
                "system": system_prompt,
                "messages": cleaned,
            },
            timeout=90,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Anthropic API error ({resp.status_code}): {resp.text[:300]}")
        blocks = resp.json().get("content", [])
        reply = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
        return {"reply": reply, "provider": "anthropic"}

    raise ValueError(f"Unsupported provider: {active_provider}")
