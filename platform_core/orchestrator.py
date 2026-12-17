"""
Agent Orchestrator:
1. Captures Programme Context (Programme, Subject, Unit, Topic, Indian Context).
2. Selects the appropriate specialized agent (or honors explicit user selection).
3. Attaches Knowledge Base (RAG) chunks and External Tools (Web Search, Academic Search, Python Math, Simulation Engine).
4. Calls the LLM and returns a structured trace + Faculty Review output.
"""

import re
from typing import Any, Dict, List, Optional

import json

from platform_core.agents import AGENTS
from platform_core.llm_client import call_llm
from platform_core.qt_solver import SPEC_GUIDE, check_reply, solve_spec
from platform_core.rag_store import retrieve_relevant_chunks
from platform_core.tools import (
    academic_search,
    get_simulation_blueprint,
    run_python_math,
    web_search,
)


def select_agent(user_query: str, requested_agent: str = "auto") -> str:
    """Route a faculty request to one of the 6 specialized agents."""
    if requested_agent and requested_agent != "auto" and requested_agent in AGENTS:
        return requested_agent

    q = user_query.lower()
    if any(k in q for k in ("assignment problem", "transportation problem", "linear programming", "hungarian")):
        return "qt_teaching_agent"
    if any(k in q for k in ("case study", "case studies", "failed", "company example", "brand reposition")):
        return "case_study_finder"
    if any(k in q for k in ("pedagogy", "teach this", "role-play", "role play", "simulation", "game", "activity")):
        return "pedagogy_designer"
    if any(k in q for k in ("assignment", "anti-copy", "rubric", "viva", "field research", "project")):
        return "assignment_designer"
    if any(k in q for k in ("lesson plan", "course plan", "syllabus", "session plan", "schedule")):
        return "course_planner"
    if any(k in q for k in ("literature", "research gap", "paper", "doi", "journal", "systematic review")):
        return "research_assistant"
    if any(k in q for k in (
        "matrix", "matrices", "linear programming", "simplex", "probability", "regression",
        "correlation", "time series", "transportation", "assignment problem", "npv", "irr",
        "derivative", "calculate", "solve", "equation", "queuing", "quantitative", "qt"
    )):
        return "qt_teaching_agent"

    return "pedagogy_designer"


# ---------- QT: let Python do the arithmetic ----------

def _extract_qt_spec(messages: List[Dict[str, str]], context_line: str) -> Dict[str, Any]:
    """Ask the model to turn the request into a JSON problem spec (no arithmetic)."""
    recent = [m for m in messages if str(m.get("content") or "").strip()][-6:]
    transcript = "\n\n".join(
        f"{'FACULTY' if m.get('role') != 'assistant' else 'ASSISTANT'}: {str(m['content'])[:3000]}" for m in recent
    )
    system = (
        "You convert a quantitative (maths, statistics or operations research) request from college faculty into a problem specification "
        "that a Python solver will compute. Do NOT calculate anything yourself.\n"
        "If the faculty gave numbers, copy them exactly. If they want a concept explained with a business "
        "example but gave no numbers, design one realistic Indian business problem (₹, small round numbers "
        "suited to a classroom) for that concept. For a follow-up such as 'now change the price to 600', "
        "reuse the previous problem with that change.\n" + context_line + "\n\n" + SPEC_GUIDE
    )
    try:
        raw = call_llm(system_prompt=system, messages=[{"role": "user", "content": transcript}], temperature=0)["reply"]
    except Exception:
        return {"type": "none"}
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return {"type": "none"}
    try:
        spec = json.loads(m.group(0))
        return spec if isinstance(spec, dict) else {"type": "none"}
    except ValueError:
        return {"type": "none"}


def _verified_block(res: Dict[str, Any]) -> str:
    lines = [f"- {a}: {b}" for a, b in res["rows"]]
    notes = "\n".join(f"- Note: {n}" for n in res.get("notes") or [])
    return (
        "=== VERIFIED BY PYTHON (exact figures) ===\n"
        f"Problem type: {res['title']}\n"
        f"Problem used: {res.get('problem_statement') or 'as given by the faculty'}\n"
        + "\n".join(lines) + ("\n" + notes if notes else "") +
        "\n\nUse exactly this problem and these numbers. Show the working steps with these figures and do not "
        "change, re-round or recompute any result. State that the calculations were verified with Python."
    )


# ---------- Lesson plans: segment times must add up ----------

def _minutes_in(text: str) -> Optional[int]:
    t = (text or "").lower()
    m = re.search(r"(\d+(?:\.\d+)?)\s*-?\s*(?:hours?|hrs?)\b", t)
    if m:
        mins = int(round(float(m.group(1)) * 60))
        m2 = re.search(r"(?:hours?|hrs?)\s*(?:and\s*)?(\d+)\s*-?\s*(?:minutes?|mins?)\b", t)
        return mins + (int(m2.group(1)) if m2 else 0)
    m = re.search(r"(\d+)\s*-?\s*(?:minutes?|mins?)\b", t)
    return int(m.group(1)) if m else None


def _plan_table_totals(reply: str) -> List[int]:
    """Sum the time column of every Markdown table that has one."""
    totals: List[int] = []
    rows: List[List[str]] = []

    def flush():
        if len(rows) >= 3:
            head = [h.lower() for h in rows[0]]
            col = next((i for i, h in enumerate(head) if "time" in h or "min" in h or "duration" in h), None)
            if col is not None:
                total, seen = 0, 0
                for r in rows[2:]:
                    if col >= len(r) or re.search(r"\btotal\b", " ".join(r).lower()):
                        continue
                    mins = _minutes_in(r[col])
                    if mins is None:
                        num = re.fullmatch(r"\s*(\d+)\s*", r[col] or "")
                        mins = int(num.group(1)) if num else None
                    if mins is not None:
                        total += mins
                        seen += 1
                if seen >= 2:
                    totals.append(total)
        rows.clear()

    for line in (reply or "").splitlines():
        ln = line.strip()
        if ln.startswith("|") and ln.endswith("|"):
            rows.append([c.strip() for c in ln[1:-1].split("|")])
        else:
            flush()
    flush()
    return totals


def orchestrate(
    messages: List[Dict[str, str]],
    context: Optional[Dict[str, Any]] = None,
    requested_agent: str = "auto",
    math_expression: str = "",
) -> Dict[str, Any]:
    """Execute the full Orchestrator pipeline shown in the architecture diagram."""
    ctx = context or {}
    programme = (ctx.get("programme") or "Not specified").strip()
    subject = (ctx.get("subject") or "").strip()
    unit = (ctx.get("unit") or "").strip()
    topic = (ctx.get("topic") or "").strip()
    indian_context = bool(ctx.get("indian_context", True))
    try:
        duration = int(float(ctx.get("duration_minutes") or 0)) or None
    except (TypeError, ValueError):
        duration = None
    try:
        class_size = int(float(ctx.get("class_size") or 0)) or None
    except (TypeError, ValueError):
        class_size = None

    latest_user = ""
    for m in reversed(messages):
        if m.get("role") != "assistant" and m.get("content"):
            latest_user = str(m["content"]).strip()
            break

    agent_id = select_agent(f"{subject} {unit} {topic} {latest_user}", requested_agent)
    agent = AGENTS[agent_id]

    tools_used: List[str] = []
    tool_context_parts: List[str] = []
    verified: Optional[Dict[str, Any]] = None
    timing: Optional[Dict[str, Any]] = None

    # 1. Knowledge Base (RAG) lookup
    rag_query = f"{subject} {unit} {topic} {latest_user}".strip()
    rag_chunks = retrieve_relevant_chunks(rag_query, top_k=4)
    if rag_chunks:
        tools_used.append(f"Knowledge Base (RAG: {len(rag_chunks)} chunks)")
        formatted_chunks = "\n\n".join(
            f"[{c['chunk_id']}]\n{c['text']}" for c in rag_chunks
        )
        tool_context_parts.append(f"=== UPLOADED KNOWLEDGE BASE (RAG) ===\n{formatted_chunks}")

    # 2. External Tools per agent
    search_query = " ".join(p for p in [topic, subject, latest_user[:100]] if p).strip()

    if agent_id == "case_study_finder" and search_query:
        web_hits = web_search(search_query + (" India" if indian_context else ""), limit=5)
        if web_hits:
            tools_used.append(f"Web Search ({len(web_hits)} sources)")
            lines = [f"- {h['title']}: {h['snippet']} (URL: {h['url']})" for h in web_hits]
            tool_context_parts.append("=== VERIFIABLE WEB SEARCH RESULTS ===\n" + "\n".join(lines))

    elif agent_id == "research_assistant" and search_query:
        acad_hits = academic_search(search_query, limit=5)
        if acad_hits:
            tools_used.append(f"Academic Search / OpenAlex ({len(acad_hits)} papers)")
            lines = [
                f"- {h['authors']} ({h['year']}). {h['title']}. URL/DOI: {h['url']}"
                for h in acad_hits
            ]
            tool_context_parts.append("=== VERIFIABLE ACADEMIC SEARCH (OPENALEX) ===\n" + "\n".join(lines))

    elif agent_id == "pedagogy_designer":
        bp = get_simulation_blueprint(topic or subject or latest_user[:60])
        tools_used.append("Simulation Engine")
        tool_context_parts.append(
            f"=== SIMULATION ENGINE BLUEPRINT ===\n"
            f"Recommended parameters: {', '.join(bp['recommended_parameters'])}"
        )

    elif agent_id == "qt_teaching_agent":
        expr = math_expression.strip()
        if expr:
            math_res = run_python_math(expr)
            if math_res.get("ok"):
                tools_used.append("Python / SymPy Math Engine")
                tool_context_parts.append(
                    f"=== PYTHON / SYMPY VERIFIED CALCULATION ===\n"
                    f"Expression: {math_res['input']}\n"
                    f"Exact: {math_res['exact']}\n"
                    f"Numeric: {math_res['numeric']}"
                )
        spec = _extract_qt_spec(
            messages,
            f"Programme: {programme}; Subject: {subject or '-'}; Unit: {unit or '-'}; Topic: {topic or '-'}",
        )
        solved = solve_spec(spec)
        if solved.get("ok"):
            tools_used.append(f"Python QT Solver ({solved['title']})")
            tool_context_parts.append(_verified_block(solved))
            verified = solved
        elif solved.get("type") not in (None, "none"):
            verified = {"ok": False, "type": solved.get("type"), "error": solved.get("error")}
            tool_context_parts.append(
                "=== PYTHON CHECK FAILED ===\nThe Python solver could not verify this problem "
                f"({solved.get('error')}). Show your working carefully and tell the faculty to re-check the numbers."
            )

    # 3. Build unified System Prompt with Programme Context
    context_block = (
        f"Programme Context:\n"
        f"- Programme: {programme}\n"
        f"- Subject: {subject or 'Not specified'}\n"
        f"- Unit: {unit or 'Not specified'}\n"
        f"- Topic: {topic or 'Not specified'}\n"
        f"- Class duration: {str(duration) + ' minutes' if duration else 'Not specified (use the duration in the request, if any)'}\n"
        f"- Class size: {str(class_size) + ' students' if class_size else 'Not specified'}\n"
        f"- Regional Focus: {'Prioritize Indian companies, ₹ (lakhs/crores), and Indian market examples.' if indian_context else 'Global / international business examples.'}"
    )

    full_system = f"{agent['system_prompt']}\n\n{context_block}"
    if tool_context_parts:
        full_system += "\n\n" + "\n\n".join(tool_context_parts)

    llm_res = call_llm(system_prompt=full_system, messages=messages)
    reply = llm_res["reply"]

    # Lesson plans: the segment times must add up to the class duration.
    if agent_id == "course_planner":
        expected = _minutes_in(latest_user) or duration
        if expected:
            totals = _plan_table_totals(reply)
            if totals and expected not in totals:
                nudge = (
                    f"The time column in your session plan adds up to {totals[0]} minutes, but the class is "
                    f"{expected} minutes. Rewrite the complete answer so the segment times add up to exactly "
                    f"{expected} minutes, and add a final line 'Timing check: ... = {expected} min'."
                )
                try:
                    retry = call_llm(
                        system_prompt=full_system,
                        messages=[*messages, {"role": "assistant", "content": reply}, {"role": "user", "content": nudge}],
                    )["reply"]
                    if expected in _plan_table_totals(retry):
                        reply = retry
                        totals = _plan_table_totals(reply)
                except Exception:
                    pass
            if totals:
                timing = {"expected": expected, "total": totals[0] if expected not in totals else expected,
                          "ok": expected in totals}

    # Assignments: one variation row per student (or per group for big classes).
    if agent_id == "assignment_designer" and class_size:
        target = class_size if class_size <= 60 else -(-class_size // 5)
        unit_word = "student" if class_size <= 60 else "group (of about 5 students)"

        def variation_rows(text: str) -> int:
            nums = set()
            for ln in text.splitlines():
                mm = re.match(r"\s*\|\s*(?:Student|Group|S|G)?\s*-?\s*(\d{1,3})\s*\|", ln, re.I)
                if mm:
                    nums.add(int(mm.group(1)))
            return len(nums)

        have = variation_rows(reply)
        if have < target:
            nudge = (
                f"The Individualised Variations table has {have} rows, but it needs exactly {target} rows, one per "
                f"{unit_word}, numbered 1 to {target}, with no two rows the same. Give the complete answer again "
                f"with the full table."
            )
            try:
                retry = call_llm(
                    system_prompt=full_system,
                    messages=[*messages, {"role": "assistant", "content": reply}, {"role": "user", "content": nudge}],
                )["reply"]
                if variation_rows(retry) > have:
                    reply = retry
                    have = variation_rows(reply)
            except Exception:
                pass
        tools_used.append(f"Variation check ({have}/{target} {unit_word.split(' ')[0]}s)")

    if verified and verified.get("ok"):
        verified["check"] = check_reply(reply, verified.get("key_values") or [])

    return {
        "reply": reply,
        "verified": verified,
        "timing": timing,
        "provider": llm_res["provider"],
        "agent": {
            "id": agent["id"],
            "name": agent["name"],
            "module": agent["module"],
        },
        "tools_used": tools_used or ["LLM Reasoning"],
        "rag_docs_count": len(rag_chunks),
    }
