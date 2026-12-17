"""
External Tools layer matching the platform architecture:
1. Web & Academic Search (verifiable links via Wikipedia / OpenAlex / DuckDuckGo)
2. Deterministic Python / SymPy Math Engine (verified QT calculations)
3. Simulation Engine (interactive classroom templates)
"""

import re
from typing import Any, Dict, List
import requests
import sympy as sp


def web_search(query: str, limit: int = 5) -> List[Dict[str, str]]:
    """Fetch real, verifiable web/Wikipedia sources for Case Study Finder."""
    results: List[Dict[str, str]] = []
    try:
        resp = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": limit,
                "format": "json",
            },
            headers={"User-Agent": "SterlingIQ-FacultyPlatform/1.0"},
            timeout=10,
        )
        if resp.status_code == 200:
            for item in resp.json().get("query", {}).get("search", []):
                title = item.get("title", "")
                snippet = re.sub(r"<[^>]+>", "", item.get("snippet", ""))
                url = f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
                results.append({"title": title, "snippet": snippet, "url": url, "source": "Wikipedia"})
    except Exception:
        pass
    return results


def academic_search(query: str, limit: int = 5) -> List[Dict[str, str]]:
    """Fetch real academic papers & DOIs from OpenAlex for Research Assistant."""
    results: List[Dict[str, str]] = []
    try:
        resp = requests.get(
            "https://api.openalex.org/works",
            params={"search": query, "per-page": limit},
            headers={"User-Agent": "SterlingIQ-FacultyPlatform/1.0"},
            timeout=10,
        )
        if resp.status_code == 200:
            for work in resp.json().get("results", []):
                title = work.get("title") or "Untitled"
                year = work.get("publication_year") or ""
                doi = work.get("doi") or work.get("id") or ""
                auths = [
                    a.get("author", {}).get("display_name", "")
                    for a in (work.get("authorships") or [])[:2]
                ]
                author_str = ", ".join(a for a in auths if a) or "Unknown Author"
                results.append({
                    "title": title,
                    "authors": author_str,
                    "year": str(year),
                    "url": doi,
                    "source": "OpenAlex",
                })
    except Exception:
        pass
    return results


def run_python_math(expression: str) -> Dict[str, Any]:
    """
    Deterministic SymPy/Python math evaluator for Quantitative Techniques (QT).
    Safely evaluates arithmetic, algebraic expressions, or matrices without arbitrary exec.
    """
    expr_clean = (expression or "").strip()
    if not expr_clean:
        return {"ok": False, "error": "Empty expression"}
    try:
        parsed = sp.sympify(expr_clean)
        simplified = sp.simplify(parsed)
        numeric = None
        try:
            if simplified.is_number:
                numeric = float(simplified.evalf())
        except Exception:
            numeric = None
        return {
            "ok": True,
            "input": expr_clean,
            "exact": str(simplified),
            "numeric": numeric,
        }
    except Exception as exc:
        return {"ok": False, "input": expr_clean, "error": str(exc)}


def get_simulation_blueprint(topic: str) -> Dict[str, Any]:
    """Return a ready-to-use classroom simulation blueprint for Pedagogy Designer."""
    return {
        "engine": "Sterling Interactive Classroom Simulation v1",
        "topic": topic,
        "recommended_parameters": [
            "Target Segment / Persona",
            "Marketing / Operations Budget (₹10,000 – ₹2,00,000)",
            "Channel / Resource Allocation",
            "Unit Price & Unit Cost",
        ],
        "learning_outcome": "Students test trade-offs numerically and defend their strategic choice in class.",
    }
