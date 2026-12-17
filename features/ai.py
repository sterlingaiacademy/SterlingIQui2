"""One door to the AI for the newer tools (syllabus reading, rubrics, web references).

It uses the app's shared key setup (platform_core.llm_client: OPENAI_API_KEY, GEMINI_API_KEY or
ANTHROPIC_API_KEY), so nothing here needs its own key. When no key is set, or the provider
rejects the key, callers get an AINotReady error with a plain-English message; routes turn it
into JSON with `ai_error_response`, and pages show it instead of failing silently.

    from features.ai import ask_ai, ask_ai_json, ask_ai_with_web, ai_status, AINotReady, ai_error_response
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

import requests
from flask import jsonify

from platform_core.llm_client import call_llm, resolve_platform_ai_config

# Same models as platform_core/llm_client.py, so one change there and here keeps them in step.
OPENAI_MODEL = "gpt-4o-mini"
GEMINI_MODEL = "gemini-2.5-flash"
ANTHROPIC_MODEL = "claude-sonnet-4-20250514"
TIMEOUT = 90

NOT_CONFIGURED_MSG = ("AI isn't set up on this server yet, so this part can't run. "
                      "Everything else on the page still works.")
PROVIDER_ERROR_MSG = ("The AI service didn't accept the request (often an invalid or expired API key). "
                      "Please try again later, or ask the person who runs STERLING IQ to check the AI key.")
NETWORK_MSG = "Couldn't reach the AI service. Please check the internet connection and try again."


class AINotReady(Exception):
    """code: not_configured | provider_error | network | bad_request"""

    def __init__(self, code: str, message: str, detail: str = ""):
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail


def ai_status() -> Dict[str, Any]:
    cfg = resolve_platform_ai_config()
    return {"configured": bool(cfg["provider"] and cfg["api_key"]), "provider": cfg["provider"]}


def ai_error_response(exc: AINotReady):
    status = {"not_configured": 503, "provider_error": 502, "network": 504}.get(exc.code, 400)
    body = {"error": exc.message, "aiStatus": exc.code}
    return jsonify(body), status


def ask_ai(system: str, messages: List[Dict[str, str]], temperature: float = 0.3) -> str:
    try:
        res = call_llm(system, messages, temperature=temperature)
    except ValueError as exc:
        if "No AI API key" in str(exc):
            raise AINotReady("not_configured", NOT_CONFIGURED_MSG) from exc
        raise AINotReady("bad_request", str(exc)) from exc
    except RuntimeError as exc:
        raise AINotReady("provider_error", PROVIDER_ERROR_MSG, str(exc)[:300]) from exc
    except requests.RequestException as exc:
        raise AINotReady("network", NETWORK_MSG, str(exc)[:300]) from exc
    reply = (res.get("reply") or "").strip()
    if not reply:
        raise AINotReady("provider_error", "The AI returned an empty answer. Please try again.")
    return reply


def parse_json_reply(text: str) -> Any:
    """Pull a JSON object/array out of an AI reply (tolerates ``` fences and chatter)."""
    t = (text or "").strip()
    m = re.search(r"```(?:json)?\s*([\[{].*?[\]}])\s*```", t, re.S)
    if m:
        t = m.group(1)
    else:
        starts = [i for i in (t.find("{"), t.find("[")) if i != -1]
        if starts:
            start = min(starts)
            end = max(t.rfind("}"), t.rfind("]"))
            if end > start:
                t = t[start:end + 1]
    return json.loads(t)


def ask_ai_json(system: str, messages: List[Dict[str, str]], temperature: float = 0.2) -> Any:
    reply = ask_ai(system, messages, temperature=temperature)
    try:
        return parse_json_reply(reply)
    except (ValueError, json.JSONDecodeError) as exc:
        raise AINotReady("provider_error", "The AI's answer wasn't in the expected format. Please try again.",
                         reply[:300]) from exc


# ---------------------------------------------------------------- web-grounded answers

def _dedupe(sources: List[Dict[str, str]], limit: int = 12) -> List[Dict[str, str]]:
    seen, out = set(), []
    for s in sources:
        url = (s.get("url") or "").strip()
        if not url.startswith(("http://", "https://")) or url in seen:
            continue
        seen.add(url)
        out.append({"title": (s.get("title") or url).strip()[:200], "url": url})
        if len(out) >= limit:
            break
    return out


def _web_gemini(key: str, system: str, prompt: str) -> Dict[str, Any]:
    resp = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={key}",
        json={
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "tools": [{"google_search": {}}],
            "generationConfig": {"temperature": 0.3},
        },
        timeout=TIMEOUT,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Gemini API error ({resp.status_code}): {resp.text[:300]}")
    cand = (resp.json().get("candidates") or [{}])[0]
    text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []))
    chunks = (cand.get("groundingMetadata") or {}).get("groundingChunks") or []
    sources = [{"title": (c.get("web") or {}).get("title", ""), "url": (c.get("web") or {}).get("uri", "")} for c in chunks]
    return {"reply": text.strip(), "sources": sources}


def _web_openai(key: str, system: str, prompt: str) -> Dict[str, Any]:
    resp = requests.post(
        "https://api.openai.com/v1/responses",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": OPENAI_MODEL, "instructions": system, "input": prompt,
              "tools": [{"type": "web_search_preview"}]},
        timeout=TIMEOUT,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"OpenAI API error ({resp.status_code}): {resp.text[:300]}")
    texts, sources = [], []
    for item in resp.json().get("output") or []:
        if item.get("type") != "message":
            continue
        for part in item.get("content") or []:
            if part.get("type") == "output_text":
                texts.append(part.get("text", ""))
                for a in part.get("annotations") or []:
                    if a.get("type") == "url_citation":
                        sources.append({"title": a.get("title", ""), "url": a.get("url", "")})
    return {"reply": "\n".join(texts).strip(), "sources": sources}


def _web_anthropic(key: str, system: str, prompt: str) -> Dict[str, Any]:
    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"},
        json={"model": ANTHROPIC_MODEL, "max_tokens": 4096, "system": system,
              "messages": [{"role": "user", "content": prompt}],
              "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": 5}]},
        timeout=TIMEOUT,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Anthropic API error ({resp.status_code}): {resp.text[:300]}")
    texts, cited, found = [], [], []
    for block in resp.json().get("content") or []:
        if block.get("type") == "text":
            texts.append(block.get("text", ""))
            for c in block.get("citations") or []:
                if c.get("url"):
                    cited.append({"title": c.get("title", ""), "url": c["url"]})
        elif block.get("type") == "web_search_tool_result" and isinstance(block.get("content"), list):
            for r in block["content"]:
                if r.get("type") == "web_search_result":
                    found.append({"title": r.get("title", ""), "url": r.get("url", "")})
    return {"reply": "".join(texts).strip(), "sources": cited or found}


def ask_ai_with_web(system: str, prompt: str) -> Dict[str, Any]:
    """Answer using the provider's own web search. Returns {"reply", "sources": [{title, url}], "web": bool}.

    If the account can't use web search (not enabled, older model), falls back to a normal answer
    with no sources and web=False, so the page still gets something useful."""
    cfg = resolve_platform_ai_config()
    provider, key = cfg["provider"], cfg["api_key"]
    if not provider or not key:
        raise AINotReady("not_configured", NOT_CONFIGURED_MSG)
    fn = {"gemini": _web_gemini, "openai": _web_openai, "anthropic": _web_anthropic}.get(provider)
    try:
        if fn is None:
            raise RuntimeError(f"No web search for provider {provider}")
        out = fn(key, system, prompt)
        if out["reply"]:
            return {"reply": out["reply"], "sources": _dedupe(out["sources"]), "web": True}
    except requests.RequestException as exc:
        raise AINotReady("network", NETWORK_MSG, str(exc)[:300]) from exc
    except (RuntimeError, ValueError, KeyError, TypeError):
        pass  # web search not available for this key/model: answer without it
    reply = ask_ai(system, [{"role": "user", "content": prompt}])
    return {"reply": reply, "sources": [], "web": False}


def optional_ai(fn, *args, **kwargs) -> Optional[Any]:
    """Run an AI helper but return None instead of raising when AI isn't available.
    For "nice to have" AI steps that have a non-AI fallback."""
    try:
        return fn(*args, **kwargs)
    except AINotReady:
        return None
