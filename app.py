"""
BizMath Mentor — Flask Backend
A hybrid Math-to-Business chatbot for Business & Management degree students and faculty.
"""

import os
import re
from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request

from ai_service import generate_ai_response, generate_application_deep_dive, resolve_ai_config
from answer_evaluator_service import generate_evaluation_response
from cia_setter_service import generate_cia_response, resolve_cia_ai_config
from class_pack_service import generate_class_pack
from feedback_automation_service import generate_feedback_response
from ppt_builder_service import build_slides_pptx_bytes, generate_ppt_and_script
from platform_core.agents import AGENTS
from platform_core.docx_exporter import build_docx_bytes
from platform_core.exam_docx import build_exam_paper_docx
from platform_core.xlsx_tables import build_tables_xlsx
from platform_core.orchestrator import orchestrate
from platform_core.pptx_exporter import build_pptx_bytes
from marks_register import build_register_xlsx
from knowledge_base import TOPICS, find_best_topic, get_all_topics_grouped, get_topic_by_id
from student_spotlights import STUDENT_SPOTLIGHTS

load_dotenv()

from flask_login import current_user  # noqa: E402

from saas import init_saas  # noqa: E402
from saas.branding import SLIDE_THEMES, export_branding, logo_png_bytes  # noqa: E402
from saas.permissions import KB_MANAGE, KB_UPLOAD, require_permission  # noqa: E402
from saas.tenancy import kb_add, kb_clear, kb_documents  # noqa: E402

app = Flask(__name__)
init_saas(app)  # database, accounts, roles, college (tenant) isolation, login wall

from features import register_features  # noqa: E402

register_features(app)  # My Syllabus, References, Rubric Builder


LEVEL_NOTES = {
    "undergrad": "BBA / Undergraduate Focus",
    "mba": "MBA / Executive Strategy Focus",
    "intuition": "Quick Managerial Intuition",
}

TOPIC_ANIMATION_MAP = {
    "derivatives-marginal-analysis": "tangent_marginal",
    "optimization-maxima-minima": "optimization_peak",
    "multivariable-calculus-lagrange": "optimization_peak",
    "integration-surplus-clv": "area_integral",
    "elasticity-of-demand": "tangent_marginal",
    "compound-interest-tvm": "compound_growth",
    "npv-irr": "cashflow_npv",
    "annuities-amortization": "compound_growth",
    "percentages-ratios-financial-analysis": "cashflow_npv",
    "logarithms-exponential-growth": "compound_growth",
    "descriptive-statistics": "bell_curve",
    "probability-expected-value": "bayes_update",
    "bayes-theorem": "bayes_update",
    "normal-distribution-zscores": "bell_curve",
    "poisson-exponential-distributions": "queue_simulation",
    "hypothesis-testing-pvalues": "ab_testing",
    "linear-multiple-regression": "regression_fit",
    "correlation-covariance-portfolio": "regression_fit",
    "time-series-forecasting": "time_series",
    "matrices-linear-equations": "matrix_transform",
    "linear-programming": "linear_programming",
    "graph-theory-networks-cpm": "network_flow",
    "queuing-theory": "queue_simulation",
    "markov-chains": "network_flow",
    "breakeven-linear-functions": "breakeven_cvp",
    "decision-trees": "decision_tree",
    "game-theory-nash": "game_theory",
    "combinatorics-permutations": "decision_tree",
}


def _student_friendly_prompt(prompt: str) -> str:
    return prompt or ""


def _format_library_response(topic: dict, level: str, related: list) -> dict:
    spotlight = STUDENT_SPOTLIGHTS.get(topic["id"], {})
    return {
        "found": True,
        "source": "library",
        "level_label": LEVEL_NOTES.get(level, LEVEL_NOTES["undergrad"]),
        "topic": {
            "id": topic["id"],
            "title": topic["title"],
            "category": topic["category"],
            "summary": topic["summary"],
            "theory": spotlight.get("theory", ""),
            "company_example": spotlight.get("company_example", ""),
            "domains": topic["domains"],
            "applications": topic["applications"],
            "mini_case": topic["mini_case"],
            "careers": topic["careers"],
            "discussion_prompt": _student_friendly_prompt(topic["discussion_prompt"]),
            "animation_type": TOPIC_ANIMATION_MAP.get(topic["id"], "tangent_marginal"),
        },
        "related_topics": related,
    }


@app.route("/")
def index():
    return render_template("dashboard.html")


@app.route("/my-work")
def my_work():
    return render_template("my_work.html")


@app.route("/math-explorer")
def math_explorer_page():
    return render_template("index.html")


@app.route("/cia-setter")
def cia_setter_page():
    return render_template("cia_setter.html")


@app.route("/answer-evaluator")
def answer_evaluator_page():
    return render_template("answer_evaluator.html")


@app.route("/feedback-automation")
def feedback_automation_page():
    return render_template("feedback_automation.html")


@app.route("/ppt-builder")
def ppt_builder_page():
    return render_template("ppt_builder.html")


@app.route("/class-pack")
def class_pack_page():
    return render_template("class_pack.html")


@app.route("/simulator")
def simulator_page():
    return render_template("simulator.html")


@app.route("/api/class-pack", methods=["POST"])
def class_pack_api():
    data = request.get_json(silent=True) or {}
    try:
        res = generate_class_pack(
            programme=(data.get("programme") or "Not specified").strip(),
            subject=(data.get("subject") or "").strip(),
            topic=(data.get("topic") or "").strip(),
            duration=str(data.get("duration") or "60").strip(),
            cos=(data.get("cos") or "").strip(),
            indian_context=bool(data.get("indian_context", True)),
        )
        return jsonify(res)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"AI service error: {exc}"}), 502


@app.route("/api/ppt-builder", methods=["POST"])
def ppt_builder_api():
    data = request.get_json(silent=True) or {}
    messages = data.get("messages") or []
    try:
        return jsonify(generate_ppt_and_script(messages=messages))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"AI service error: {exc}"}), 502


def _pptx_style(data: dict) -> dict:
    """Letterhead + the teacher's slide preferences, with per-download overrides
    (`theme`, `use_logo`) from the Design picker."""
    b = export_branding()
    theme = data.get("theme") if data.get("theme") in SLIDE_THEMES else b["slide_theme"]
    logo = b["logo_png"]
    if "use_logo" in data:
        logo = logo_png_bytes(getattr(current_user, "institution", None)) if data.get("use_logo") else None
    return {"theme": theme, "logo_png": logo, "footer_text": b["footer_text"],
            "college": b["college"], "color": b["color"]}


@app.route("/api/ppt-builder/export-pptx", methods=["POST"])
def ppt_builder_export_pptx():
    data = request.get_json(silent=True) or {}
    deck = data.get("deck") or {}
    if not isinstance(deck, dict) or not deck.get("slides"):
        return jsonify({"error": "No slides to export."}), 400
    pptx_bytes = build_slides_pptx_bytes(deck, style=_pptx_style(data))
    return Response(
        pptx_bytes,
        mimetype="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers={"Content-Disposition": 'attachment; filename="class-presentation.pptx"'},
    )


@app.route("/platform")
def platform_page():
    return render_template("platform.html", agents=list(AGENTS.values()))


@app.route("/api/platform/kb", methods=["GET", "POST"])
@require_permission(KB_UPLOAD)
def platform_kb():
    # Documents belong to the logged-in user's college only (see saas/tenancy.py).
    if request.method == "GET":
        return jsonify({"documents": kb_documents()})

    uploaded = request.files.get("file")
    doc_type = (request.form.get("doc_type") or "reference").strip()
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "No file uploaded."}), 400

    filename = os.path.basename(uploaded.filename)
    is_pdf = filename.lower().endswith(".pdf")
    try:
        kb_add(filename, doc_type, uploaded.read(), is_pdf=is_pdf)
        return jsonify({"documents": kb_documents()})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/api/platform/kb/clear", methods=["POST"])
@require_permission(KB_UPLOAD)
def platform_kb_clear():
    # Teachers remove their own uploads; college admins clear the whole college's documents.
    kb_clear(all_of_college=current_user.has_permission(KB_MANAGE))
    return jsonify({"documents": kb_documents()})


@app.route("/api/platform/run", methods=["POST"])
def platform_run():
    data = request.get_json(silent=True) or {}
    messages = data.get("messages") or []
    context = data.get("context") or {}
    requested_agent = (data.get("agent") or "auto").strip()
    math_expression = (data.get("math_expression") or "").strip()

    try:
        result = orchestrate(
            messages=messages,
            context=context,
            requested_agent=requested_agent,
            math_expression=math_expression,
        )
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Orchestrator error: {exc}"}), 502


@app.route("/api/platform/export-pptx", methods=["POST"])
def platform_export_pptx():
    data = request.get_json(silent=True) or {}
    content = (data.get("content") or "").strip()
    title = (data.get("title") or "Faculty Teaching Deck").strip()
    subtitle = (data.get("subtitle") or "STERLING IQ").strip()

    if not content:
        return jsonify({"error": "No content to export."}), 400

    pptx_bytes = build_pptx_bytes(content=content, title=title, subtitle=subtitle, style=_pptx_style(data))
    return Response(
        pptx_bytes,
        mimetype="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers={"Content-Disposition": 'attachment; filename="sterling-class-deck.pptx"'},
    )


@app.route("/api/export-docx", methods=["POST"])
def export_docx():
    data = request.get_json(silent=True) or {}
    content = (data.get("content") or "").strip()
    title = (data.get("title") or "Sterling AI Faculty Output").strip()
    subtitle = (data.get("subtitle") or "STERLING IQ").strip()

    if not content:
        return jsonify({"error": "No content to export."}), 400

    docx_bytes = build_docx_bytes(content=content, title=title, subtitle=subtitle, branding=export_branding())
    return _docx_response(docx_bytes, data.get("filename") or "sterling-faculty-output")


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _docx_response(docx_bytes: bytes, name: str) -> Response:
    slug = re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")[:80] or "document"
    return Response(
        docx_bytes,
        mimetype=DOCX_MIME,
        headers={"Content-Disposition": f'attachment; filename="{slug}.docx"'},
    )


@app.route("/api/export-xlsx-tables", methods=["POST"])
def export_xlsx_tables():
    data = request.get_json(silent=True) or {}
    content = str(data.get("content") or "")[:300000]
    title = str(data.get("title") or "Faculty output")[:120]
    try:
        xlsx = build_tables_xlsx(content, title)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    slug = re.sub(r"[^a-z0-9]+", "-", str(data.get("filename") or "tables").lower()).strip("-")[:80] or "tables"
    return Response(
        xlsx,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{slug}.xlsx"'},
    )


@app.route("/api/cia-setter/export-docx", methods=["POST"])
def cia_export_docx():
    data = request.get_json(silent=True) or {}
    header = data.get("header") if isinstance(data.get("header"), dict) else {}
    header = {k: str(header.get(k) or "")[:300] for k in ("dept", "course", "unit", "marks", "duration")}

    def rows(key, width, limit):
        out = []
        for r in (data.get(key) or [])[:limit]:
            if isinstance(r, list):
                out.append([str(c or "")[:5000] for c in r[:width]])
        return out

    cos = rows("cos", 2, 30)
    questions = rows("questions", 5, 200)
    student_text = str(data.get("student_text") or "")[:100000]
    faculty_text = str(data.get("faculty_text") or "")[:100000]
    if not questions and not student_text.strip():
        return jsonify({"error": "No question paper to export."}), 400

    docx_bytes = build_exam_paper_docx(
        header=header,
        cos=cos,
        questions=questions,
        student_text=student_text,
        faculty_text=faculty_text,
        include_key=bool(data.get("include_key")),
        branding=export_branding(),
    )
    suffix = "cia-with-answer-key" if data.get("include_key") else "cia-question-paper"
    return _docx_response(docx_bytes, f"{header['course'] or 'course'}-{suffix}")


@app.route("/api/feedback-automation", methods=["POST"])
def feedback_automation_api():
    data = request.get_json(silent=True) or {}
    messages = data.get("messages") or []
    images = data.get("images") or []

    try:
        result = generate_feedback_response(messages=messages, images=images)
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"AI service error: {exc}"}), 502


@app.route("/api/answer-evaluator", methods=["POST"])
def answer_evaluator_api():
    data = request.get_json(silent=True) or {}
    messages = data.get("messages") or []
    images = data.get("images") or []

    try:
        result = generate_evaluation_response(messages=messages, images=images)
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"AI service error: {exc}"}), 502


@app.route("/api/answer-evaluator/export-xlsx", methods=["POST"])
def answer_evaluator_export_xlsx():
    data = request.get_json(silent=True) or {}
    students = [s for s in (data.get("students") or []) if isinstance(s, dict)]
    if not students:
        return jsonify({"error": "No students to export yet."}), 400
    meta = {k: data.get(k) for k in ("subject", "max_marks", "mode")}
    xlsx = build_register_xlsx(meta, students[:500])
    subject = re.sub(r"[^A-Za-z0-9]+", "-", (meta.get("subject") or "class")).strip("-").lower() or "class"
    return Response(
        xlsx,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{subject}-marks-register.xlsx"'},
    )


@app.route("/api/cia-setter/status", methods=["GET"])
def cia_setter_status():
    cfg = resolve_cia_ai_config()
    return jsonify({
        "configured": bool(cfg["api_key"]),
        "provider": cfg["provider"],
    })


@app.route("/api/cia-setter", methods=["POST"])
def cia_setter_api():
    data = request.get_json(silent=True) or {}
    messages = data.get("messages") or []
    provider = (data.get("provider") or "").strip().lower() or None
    api_key = (data.get("api_key") or "").strip() or None

    try:
        result = generate_cia_response(messages=messages, provider=provider, api_key=api_key)
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"AI service error: {exc}"}), 502


@app.route("/api/topics", methods=["GET"])
def list_topics():
    env_ai = resolve_ai_config()
    return jsonify({
        "total": len(TOPICS),
        "categories": get_all_topics_grouped(),
        "server_ai_configured": bool(env_ai["api_key"]),
        "server_ai_provider": env_ai["provider"],
    })


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    topic_id = (data.get("topic_id") or "").strip()
    level = (data.get("level") or "undergrad").strip().lower()
    mode = (data.get("mode") or "hybrid").strip().lower()  # hybrid | offline | ai
    provider = (data.get("provider") or "").strip().lower() or None
    api_key = (data.get("api_key") or "").strip() or None

    if not message and not topic_id:
        return jsonify({"error": "Please enter a math topic or question."}), 400

    # 1. Direct topic click from sidebar or chips
    if topic_id and mode != "ai":
        exact = get_topic_by_id(topic_id)
        if exact:
            _, _, suggestions = find_best_topic(exact["title"])
            return jsonify(_format_library_response(exact, level, suggestions))

    # 2. Pure AI mode
    if mode == "ai":
        ai_cfg = resolve_ai_config(provider, api_key)
        if not ai_cfg["api_key"]:
            return jsonify({
                "found": False,
                "source": "system",
                "message": (
                    "AI-Only mode requires a Gemini or OpenAI API key. "
                    "Click 'AI Settings' in the sidebar to add your key, or switch to Hybrid / Offline mode."
                ),
                "suggestions": [
                    {"id": t["id"], "title": t["title"], "category": t["category"]}
                    for t in TOPICS[:4]
                ],
            })
        try:
            ai_topic = generate_ai_response(message, level=level, provider=provider, api_key=api_key)
            return jsonify({
                "found": True,
                "source": ai_topic.pop("source", "ai"),
                "level_label": LEVEL_NOTES.get(level, LEVEL_NOTES["undergrad"]),
                "topic": ai_topic,
                "related_topics": [],
            })
        except Exception as exc:
            return jsonify({
                "found": False,
                "source": "error",
                "message": f"Could not reach the AI service: {exc}",
                "suggestions": [],
            }), 502

    # 3. Offline or Hybrid mode: check curated Business Math library first
    matched_topic, confidence, suggestions = find_best_topic(message)

    if matched_topic:
        return jsonify(_format_library_response(matched_topic, level, suggestions))

    # 4. Hybrid fallback to AI when topic isn't in the offline library
    if mode == "hybrid":
        ai_cfg = resolve_ai_config(provider, api_key)
        if ai_cfg["api_key"]:
            try:
                ai_topic = generate_ai_response(message, level=level, provider=provider, api_key=api_key)
                return jsonify({
                    "found": True,
                    "source": ai_topic.pop("source", "ai"),
                    "level_label": LEVEL_NOTES.get(level, LEVEL_NOTES["undergrad"]),
                    "topic": ai_topic,
                    "related_topics": suggestions[:3],
                })
            except Exception as exc:
                return jsonify({
                    "found": False,
                    "source": "error",
                    "message": (
                        f"'{message}' wasn't in the offline library, and the AI fallback failed ({exc}). "
                        "Try one of these closely related syllabus topics instead:"
                    ),
                    "suggestions": suggestions,
                })

    # 5. Friendly no-match response with clickable closest topics
    return jsonify({
        "found": False,
        "source": "offline_miss",
        "message": (
            f"I couldn't find an exact match for \"{message}\" in the offline Business Math library. "
            "You can explore one of the closest syllabus topics below, or add a free Gemini / OpenAI "
            "API key in AI Settings to answer any custom math topic."
        ),
        "suggestions": suggestions,
    })


_APP_DETAIL_CACHE = {}


@app.route("/api/application-detail", methods=["POST"])
def application_detail():
    data = request.get_json(silent=True) or {}
    topic_title = (data.get("topic_title") or "").strip()
    area = (data.get("area") or "").strip()
    detail = (data.get("detail") or "").strip()
    level = (data.get("level") or "undergrad").strip().lower()
    provider = (data.get("provider") or "").strip().lower() or None
    api_key = (data.get("api_key") or "").strip() or None

    if not topic_title or not area:
        return jsonify({"error": "Missing topic_title or area."}), 400

    cache_key = (topic_title.lower(), area.lower(), level)
    if not api_key and cache_key in _APP_DETAIL_CACHE:
        return jsonify({"found": True, "deep_dive": _APP_DETAIL_CACHE[cache_key]})

    try:
        deep_dive = generate_application_deep_dive(
            topic_title=topic_title,
            area=area,
            detail=detail,
            level=level,
            provider=provider,
            api_key=api_key,
        )
        if not api_key:
            _APP_DETAIL_CACHE[cache_key] = deep_dive
        return jsonify({"found": True, "deep_dive": deep_dive})
    except Exception as exc:
        return jsonify({"found": False, "error": str(exc)}), 502


if __name__ == "__main__":
    # Bring the database up to date (creates it on first run). In production run
    # `flask --app app db upgrade` as a deploy step instead.
    if os.getenv("AUTO_MIGRATE", "true").lower() == "true":
        from flask_migrate import upgrade

        with app.app_context():
            upgrade()
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "true").lower() == "true"
    # HOST=0.0.0.0 lets phones on the same Wi-Fi open the app. Never combine it with debug:
    # the debugger would let anyone on that network run code on this computer.
    host = os.getenv("HOST", "127.0.0.1")
    if host != "127.0.0.1" and debug:
        print("HOST is not 127.0.0.1, so debug mode is switched off.")
        debug = False
    app.run(host=host, port=port, debug=debug)
