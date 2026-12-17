"""
One-Click Full Class Pack Service:
Generates Lesson Plan (.docx) + Class PPT (.pptx) + Teacher Script (.pdf) + 5-Question Exit Quiz (.pdf)
from a single Subject / Topic / Duration / CO input.
"""

import json
import re
from typing import Any, Dict, Optional
from platform_core.llm_client import call_llm


CLASS_PACK_SYSTEM_PROMPT = """You are STERLING IQ's All-in-One Teaching Pack Generator for college faculty in any programme (management, commerce, computer science, engineering, sciences, arts). Pitch the depth at the programme's level (UG or PG).
Given a Programme, Subject, Topic, Class Duration, and optional Course Outcomes, generate a complete, ready-to-teach 4-in-1 Class Pack.

CRITICAL RULES:
- Use clean Unicode math symbols (×, Σ, ·, ᵀ, ⁻¹) instead of raw LaTeX backslashes.
- Keep slide content substantive and at the right level for the programme (no vague placeholders).
- Do NOT mention minutes/duration on PPT slides (keep timings only in lesson_plan_markdown and teacher_script).
- Segment times in `lesson_plan_markdown` must add up exactly to the given class duration.
- Respond with ONLY a valid JSON object (no markdown fences) using this exact schema:
{
  "lesson_plan_markdown": "Complete Markdown lesson plan with Syllabus Mapping, Learning Outcomes, a Markdown table (Segment | Activity | Resources | Time) whose times sum to the duration, and Evaluation.",
  "deck": {
    "deck_title": "Presentation Title",
    "deck_subtitle": "Programme · Subject",
    "slides": [
      {
        "slide_no": 1,
        "title": "Slide Title",
        "layout": "cards | split | flow",
        "cards": [
          {"heading": "Card 1", "body": "2-3 substantive sentences."},
          {"heading": "Card 2", "body": "2-3 substantive sentences."},
          {"heading": "Card 3", "body": "2-3 substantive sentences."}
        ],
        "bullets": ["Detailed point 1", "Detailed point 2", "Detailed point 3", "Detailed point 4"],
        "formula": "Exact formula if applicable or empty string",
        "diagram_steps": ["Step 1", "Step 2", "Step 3", "Step 4"],
        "table": {"headers": ["Col 1", "Col 2"], "rows": [["A", "B"]]},
        "case_summary": "Only on Case Study slide, else empty string",
        "time_minutes": 8,
        "teacher_script": "3-4 spoken sentences telling the teacher how to teach this slide.",
        "real_world_example": "A real-world Indian/global company story for the teacher to share verbally.",
        "board_cue": "What to write on the board.",
        "ask_class": "One question to ask students."
      }
    ]
  },
  "exit_quiz": {
    "title": "5-Minute Exit Quiz",
    "questions": [
      {
        "q_no": 1,
        "question": "Clear MCQ question",
        "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
        "correct_answer": "B) ...",
        "explanation": "One-line explanation for the faculty answer key."
      }
    ]
  }
}"""


def generate_class_pack(
    programme: str,
    subject: str,
    topic: str,
    duration: str = "60",
    cos: str = "",
    indian_context: bool = True,
) -> Dict[str, Any]:
    if not subject.strip() or not topic.strip():
        raise ValueError("Please enter both Subject and Topic.")

    user_prompt = (
        f"Programme: {programme}\n"
        f"Subject: {subject}\n"
        f"Topic: {topic}\n"
        f"Class Duration: {duration} minutes\n"
        f"Course Outcomes: {cos or 'Align with standard outcomes for this programme and subject'}\n"
        f"Regional Context: {'Prioritize Indian companies and ₹ figures.' if indian_context else 'Global examples.'}\n\n"
        "Generate the complete 4-in-1 Class Pack (6-7 rich slides, lesson plan, teacher script, and 5-question exit quiz)."
    )

    res = call_llm(
        system_prompt=CLASS_PACK_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
        temperature=0.35,
    )
    raw = res["reply"].strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if fence:
        raw = fence.group(1)
    else:
        brace = re.search(r"(\{.*\})", raw, re.DOTALL)
        if brace:
            raw = brace.group(1)

    pack = json.loads(raw)
    return {"pack": pack, "provider": res["provider"]}
