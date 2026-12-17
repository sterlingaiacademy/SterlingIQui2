"""
Optional AI Service supporting Google Gemini and OpenAI APIs.
Returns structured Business & Management math explanations matching the offline card schema.
"""

import json
import os
import re
from typing import Any, Dict, Optional
import requests


LEVEL_INSTRUCTIONS = {
    "undergrad": (
        "Target audience: Undergraduate Business & Management degree students (BBA/BCom). "
        "Keep math intuitive, connect directly to core business courses (Finance, Marketing, "
        "Operations, Accounting), and avoid unnecessary proof jargon."
    ),
    "mba": (
        "Target audience: MBA & Executive Management students. Emphasize strategic trade-offs, "
        "executive decision-making, financial impact, and real corporate case contexts."
    ),
    "intuition": (
        "Target audience: First-year business students seeking quick intuition. Use plain "
        "language, everyday business analogies, and a very simple numerical illustration."
    ),
}


def _build_system_prompt(level: str) -> str:
    level_guide = LEVEL_INSTRUCTIONS.get(level, LEVEL_INSTRUCTIONS["undergrad"])
    return f"""You are STERLING IQ, an expert Business & Management Mathematics teaching assistant built for faculty and educators.
When a teacher asks about ANY mathematics topic, explain it from a teacher's perspective so it is ready to teach in class: clear intuition, exact mathematical theory, SPECIFIC real-life companies (such as Tata Motors, Reliance, Apple, Netflix, Amazon, Uber, Zomato, FedEx, Tesla) that apply it, a worked numerical example, and a classroom discussion prompt.
{level_guide}

You MUST respond with ONLY a valid JSON object (no markdown fences, no extra text) using this exact schema:
{{
  "title": "Clear name of the math topic",
  "category": "One of: Calculus & Optimization | Financial Mathematics | Statistics & Business Analytics | Linear Algebra & Operations Research | Decision Science & Game Theory | Applied Business Math",
  "summary": "2-3 friendly, clear sentences explaining what this math concept is in plain language and why it matters to business students.",
  "theory": "The core mathematical theory or formula in clean notation (e.g., MR = MC (dR/dq = dC/dq)).",
  "company_example": "A specific, named real-life company (e.g., Netflix, Uber, Walmart, Tesla) and 2-3 sentences explaining exactly how it uses the stated theory/formula in practice.",
  "domains": ["Business Domain 1", "Business Domain 2", "Business Domain 3"],
  "applications": [
    {{
      "area": "Specific Business Use Case 1",
      "detail": "2 clear, student-friendly sentences explaining how real companies apply this theory."
    }},
    {{
      "area": "Specific Business Use Case 2",
      "detail": "2 clear, student-friendly sentences explaining how real companies apply this theory."
    }},
    {{
      "area": "Specific Business Use Case 3",
      "detail": "2 clear, student-friendly sentences explaining how real companies apply this theory."
    }}
  ],
  "mini_case": "A short, concrete step-by-step numerical business example (2-4 sentences) showing the math in action.",
  "careers": ["Role 1", "Role 2", "Role 3"],
  "discussion_prompt": "One engaging 'Think about this:' reflection question addressed directly to the student.",
  "animation_type": "Pick the closest visual from: tangent_marginal | optimization_peak | area_integral | compound_growth | cashflow_npv | bell_curve | bayes_update | ab_testing | regression_fit | time_series | linear_programming | matrix_transform | network_flow | queue_simulation | breakeven_cvp | decision_tree | game_theory | harmonic_flow"
}}"""


def _parse_json_response(raw_text: str, fallback_query: str) -> Dict[str, Any]:
    """Parse JSON from LLM output, stripping markdown fences if present."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"(\{.*\})", cleaned, re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(1)

    try:
        data = json.loads(cleaned)
        if isinstance(data, dict) and "summary" in data and "applications" in data:
            return {
                "title": data.get("title", fallback_query.title()),
                "category": data.get("category", "Applied Business Math"),
                "summary": data.get("summary", ""),
                "theory": data.get("theory", ""),
                "company_example": data.get("company_example", ""),
                "domains": data.get("domains", ["Business & Management"]),
                "applications": data.get("applications", []),
                "mini_case": data.get("mini_case", ""),
                "careers": data.get("careers", []),
                "discussion_prompt": data.get("discussion_prompt", ""),
                "animation_type": data.get("animation_type", ""),
            }
    except json.JSONDecodeError:
        pass

    # Fallback if the model replied with plain prose
    return {
        "title": fallback_query.title(),
        "category": "Applied Business Math",
        "summary": raw_text.strip(),
        "domains": ["Business & Management"],
        "applications": [],
        "mini_case": "",
        "careers": [],
        "discussion_prompt": "",
    }


def resolve_ai_config(
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Optional[str]]:
    """Resolve active AI provider and key from request overrides or environment."""
    req_provider = (provider or "").strip().lower()
    req_key = (api_key or "").strip()

    if req_key:
        chosen_provider = req_provider if req_provider in ("gemini", "openai") else "gemini"
        return {"provider": chosen_provider, "api_key": req_key}

    env_gemini = os.getenv("GEMINI_API_KEY", "").strip()
    env_openai = os.getenv("OPENAI_API_KEY", "").strip()

    if req_provider == "openai" and env_openai:
        return {"provider": "openai", "api_key": env_openai}
    if req_provider == "gemini" and env_gemini:
        return {"provider": "gemini", "api_key": env_gemini}

    if env_gemini:
        return {"provider": "gemini", "api_key": env_gemini}
    if env_openai:
        return {"provider": "openai", "api_key": env_openai}

    return {"provider": None, "api_key": None}


def generate_ai_response(
    query: str,
    level: str = "undergrad",
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Call Gemini or OpenAI to explain a math topic's real-life business applications."""
    cfg = resolve_ai_config(provider, api_key)
    active_provider = cfg["provider"]
    active_key = cfg["api_key"]

    if not active_provider or not active_key:
        raise ValueError("No AI API key configured.")

    system_prompt = _build_system_prompt(level)
    user_prompt = f"Explain where this math topic is used in real-life business and management: {query}"

    if active_provider == "gemini":
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={active_key}"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.4,
                "responseMimeType": "application/json",
            },
        }
        resp = requests.post(url, json=payload, timeout=25)
        if resp.status_code != 200:
            err_msg = resp.text[:250]
            raise RuntimeError(f"Gemini API error ({resp.status_code}): {err_msg}")
        data = resp.json()
        raw_text = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
        )
        parsed = _parse_json_response(raw_text, query)
        parsed["source"] = "ai_gemini"
        return parsed

    if active_provider == "openai":
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {active_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": "gpt-4o-mini",
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=25)
        if resp.status_code != 200:
            err_msg = resp.text[:250]
            raise RuntimeError(f"OpenAI API error ({resp.status_code}): {err_msg}")
        data = resp.json()
        raw_text = data["choices"][0]["message"]["content"]
        parsed = _parse_json_response(raw_text, query)
        parsed["source"] = "ai_openai"
        return parsed

    raise ValueError(f"Unsupported AI provider: {active_provider}")


def generate_application_deep_dive(
    topic_title: str,
    area: str,
    detail: str = "",
    level: str = "undergrad",
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate a teacher-perspective deep dive for a 'More Business Uses' item."""
    cfg = resolve_ai_config(provider, api_key)
    active_provider = cfg["provider"]
    active_key = cfg["api_key"]

    if not active_provider or not active_key:
        raise ValueError("No AI API key configured in .env.")

    level_guide = LEVEL_INSTRUCTIONS.get(level, LEVEL_INSTRUCTIONS["undergrad"])
    system_prompt = f"""You are STERLING IQ, an expert Business & Management teaching assistant helping faculty prepare impressive classroom explanations.
{level_guide}

Respond with ONLY a valid JSON object (no markdown fences) using this exact schema:
{{
  "real_companies": [
    {{
      "name": "Real Company Name (e.g. Tata Motors, Maruti Suzuki, Amazon, Zomato, HDFC Bank)",
      "how_they_use_it": "2-3 specific sentences explaining how this company actually uses this concept in operations, finance, or strategy."
    }},
    {{
      "name": "Second Real Company Name",
      "how_they_use_it": "2-3 specific sentences explaining their real-world use."
    }}
  ],
  "math_model": "Clean formula or mathematical representation (e.g. BOM Matrix × Demand Vector = Material Requirement Vector)",
  "worked_example": "A concrete classroom numerical example (3-5 sentences with real numbers, ₹ where appropriate, and the managerial decision).",
  "teacher_tip": "How to explain this intuitively on the board in 2 minutes and one common student mistake to warn about.",
  "classroom_question": "One engaging 'Ask the class:' question to spark discussion."
}}"""

    user_prompt = (
        f"Topic: {topic_title}\n"
        f"Business Application: {area}\n"
        f"Context: {detail}\n\n"
        "Create a complete, teacher-ready classroom deep dive with real-life companies, worked numbers, and a board teaching tip."
    )

    if active_provider == "gemini":
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={active_key}"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.35, "responseMimeType": "application/json"},
        }
        resp = requests.post(url, json=payload, timeout=30)
        if resp.status_code != 200:
            raise RuntimeError(f"Gemini API error ({resp.status_code}): {resp.text[:250]}")
        raw_text = (
            resp.json().get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
        )
    elif active_provider == "openai":
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {active_key}", "Content-Type": "application/json"}
        payload = {
            "model": "gpt-4o-mini",
            "temperature": 0.35,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=30)
        if resp.status_code != 200:
            raise RuntimeError(f"OpenAI API error ({resp.status_code}): {resp.text[:250]}")
        raw_text = resp.json()["choices"][0]["message"]["content"]
    else:
        raise ValueError(f"Unsupported AI provider: {active_provider}")

    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    data = json.loads(cleaned)
    return {
        "real_companies": data.get("real_companies", []),
        "math_model": data.get("math_model", ""),
        "worked_example": data.get("worked_example", ""),
        "teacher_tip": data.get("teacher_tip", ""),
        "classroom_question": data.get("classroom_question", ""),
    }
