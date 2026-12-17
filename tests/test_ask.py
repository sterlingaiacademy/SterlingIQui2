"""Google-style query bar: the deterministic parser, suggestions (own/shared data only) and parse (AI optional).

Run:  .venv/Scripts/python -m unittest discover -s tests
"""

import json
import unittest
from unittest import mock

from test_saas import Base, app  # noqa: F401  (sets up the throwaway test database)

import features.ask as ask
from features.ask import default_pattern, parse_query, suggest
from saas.models import Syllabus, WorkItem, db

PROGRAMMES = ["MBA", "BBA", "B.Com", "BCA"]
MARKETING = {
    "id": 1, "subject": "Marketing Management", "code": "MBA201", "programme": "MBA", "semester": "2",
    "outcomes": [{"code": "CO1", "text": "Explain core marketing concepts"},
                 {"code": "CO2", "text": "Apply segmentation, targeting and positioning"}],
    "units": [
        {"number": "1", "title": "Introduction to Marketing", "topics": ["Core concepts", "Marketing environment"]},
        {"number": "2", "title": "Segmentation, Targeting and Positioning",
         "topics": ["Bases of segmentation", "Targeting strategies", "Positioning and perceptual maps"]},
        {"number": "III", "title": "Product and Pricing", "topics": ["Product life cycle", "Pricing strategies"]},
    ],
}


def p(query, tool=None, syllabi=None):
    return parse_query(query, tool, PROGRAMMES, syllabi if syllabi is not None else [])


class ParserTests(unittest.TestCase):
    """Realistic teacher queries -> tool + fields, with no AI."""

    def test_question_paper_marks_and_unit(self):
        r = p("unit 2 marketing question paper, 20 marks")
        self.assertEqual(r["tool"], "cia")
        self.assertTrue(r["toolDetected"])
        f = r["fields"]
        self.assertEqual((f["unit"], f["marks"], f["subject"]), ("2", 20, "Marketing"))
        self.assertEqual(f["duration"], 45)  # usual time for 20 marks
        self.assertIn("duration", r["assumed"])
        self.assertIn("2 marks each", f["format"])

    def test_roman_unit_and_hours(self):
        f = p("unit III cost accounting internal 25 marks 1 hour")["fields"]
        self.assertEqual((f["unit"], f["marks"], f["duration"]), ("3", 25, 60))
        self.assertEqual(f["subject"], "Cost Accounting")

    def test_minutes_and_half_hour(self):
        self.assertEqual(p("financial accounting test 45 min")["fields"]["duration"], 45)
        self.assertEqual(p("HRM internal half an hour")["fields"]["duration"], 30)
        self.assertEqual(p("business law exam 1.5 hours 50 marks")["fields"]["duration"], 90)

    def test_ordinal_unit(self):
        f = p("2nd unit marketing internal 30 marks")["fields"]
        self.assertEqual(f["unit"], "2")
        self.assertEqual(f["marks"], 30)

    def test_slides_count_topic_and_indian(self):
        r = p("slides on segmentation for marketing, 10 slides with Indian examples")
        self.assertEqual(r["tool"], "ppt")
        f = r["fields"]
        self.assertEqual((f["slides"], f["topic"], f["subject"], f["indian"]), (10, "Segmentation", "Marketing", True))
        self.assertIn("About 10 slides.", f["instructions"])

    def test_programme_detected(self):
        f = p("lesson plan on depreciation for b.com students, 45 minutes")["fields"]
        self.assertEqual((f["programme"], f["duration"], f["topic"]), ("B.Com", 45, "Depreciation"))
        self.assertEqual(p("class pack on retail store layout for BBA")["fields"]["programme"], "BBA")

    def test_class_pack_tool(self):
        self.assertEqual(p("class pack on visual merchandising, 60 min")["tool"], "classpack")
        self.assertEqual(p("lesson on break-even analysis")["tool"], "classpack")

    def test_platform_kinds(self):
        r = p("case study on Zomato for marketing")
        self.assertEqual((r["tool"], r["fields"]["kind"], r["fields"]["topic"]), ("platform", "case_study_finder", "Zomato"))
        r = p("role play on performance appraisal for 40 students")
        self.assertEqual((r["tool"], r["fields"]["kind"], r["fields"]["classSize"]), ("platform", "pedagogy_designer", 40))
        self.assertEqual(p("debate on GST")["fields"]["kind"], "pedagogy_designer")
        self.assertEqual(p("assignment on supply chain with rubric")["tool"], "platform")

    def test_evaluator_and_feedback(self):
        r = p("mark business economics answer sheets 20 marks strict")
        self.assertEqual(r["tool"], "evaluator")
        self.assertEqual((r["fields"]["marks"], r["fields"]["strictness"], r["fields"]["subject"]), (20, "Strict", "Business Economics"))
        self.assertTrue(p("evaluate answer sheets for the whole class")["fields"]["wholeClass"])
        r = p("feedback on marketing assignment, 100 words")
        self.assertEqual((r["tool"], r["fields"]["words"]), ("feedback", 100))

    def test_marks_never_mean_marking(self):
        # "20 marks" is a number of marks, not the Mark Answer Sheets tool
        self.assertEqual(p("marketing paper 20 marks")["tool"], "cia")
        self.assertEqual(p("5 questions of 2 marks each on cost accounting")["fields"]["marks"], 10)
        self.assertEqual(p("10 mcq quiz on python lists, 10 marks")["fields"]["format"], "10 MCQs of 1 mark each")

    def test_head_noun_routing(self):
        self.assertEqual(p("rubric for presentation")["tool"], "rubric")
        self.assertEqual(p("rubric for presentation")["fields"]["topic"], "Presentation")
        self.assertEqual(p("marketing presentation rubric")["tool"], "rubric")
        self.assertEqual(p("references on market segmentation")["tool"], "references")
        self.assertEqual(p("research papers on consumer behaviour")["tool"], "references")
        self.assertEqual(p("upload my syllabus")["tool"], "syllabus")

    def test_other_tool_vs_current_page(self):
        # On Slides, "rubric for presentation" is for another tool...
        r = p("rubric for presentation", tool="ppt")
        self.assertEqual((r["tool"], r["toolDetected"]), ("rubric", True))
        # ...but on Assignment Feedback, "marketing assignment" is still feedback
        self.assertEqual(p("marketing assignment 100 words", tool="feedback")["tool"], "feedback")
        # nothing names a tool: stay on the page
        r = p("segmentation, 45 min", tool="classpack")
        self.assertEqual((r["tool"], r["toolDetected"]), ("classpack", False))

    def test_difficulty(self):
        self.assertEqual(p("tough unit 1 economics test 20 marks")["fields"]["difficulty"], "hard")
        self.assertEqual(p("easy quiz on ratios")["fields"]["difficulty"], "easy")

    def test_syllabus_completes_fields(self):
        r = p("unit 2 marketing question paper, 20 marks", syllabi=[MARKETING])
        f = r["fields"]
        self.assertEqual(f["subject"], "Marketing Management")
        self.assertEqual(f["unitTitle"], "Segmentation, Targeting and Positioning")
        self.assertIn("CO2: Apply segmentation", f["cos"])
        self.assertIn("Bases of segmentation", f["notes"])
        self.assertEqual(f["programme"], "MBA")
        for k in ("cos", "unitTitle", "notes"):
            self.assertIn(k, r["assumed"])

    def test_syllabus_topic_only_and_roman_units(self):
        f = p("product life cycle ppt", syllabi=[MARKETING])["fields"]
        self.assertEqual((f["subject"], f["unit"], f["topic"]), ("Marketing Management", "3", "Product life cycle"))
        f = p("segmentation slides", syllabi=[MARKETING])["fields"]
        self.assertEqual((f["unit"], f["topic"]), ("2", "Segmentation, Targeting and Positioning"))

    def test_no_false_syllabus_match(self):
        # "mark" must not match "Marketing"; unrelated subjects stay unrelated
        f = p("mark business economics answer sheets", syllabi=[MARKETING])["fields"]
        self.assertNotIn("syllabusId", f)
        self.assertEqual(f["subject"], "Business Economics")

    def test_default_pattern_adds_up(self):
        for marks in (10, 15, 20, 25, 30, 40, 50, 75, 100):
            text = default_pattern(marks)
            total = 0
            for part in text.split(" + "):
                n = int(part.split()[0])
                each = int(part.split(" of ")[1].split()[0])
                total += n * each
            self.assertEqual(total, marks, text)

    def test_parse_is_fast(self):
        import time
        start = time.perf_counter()
        for _ in range(50):
            p("unit 2 marketing question paper, 20 marks, 45 min, MBA", syllabi=[MARKETING] * 10)
        self.assertLess((time.perf_counter() - start) / 50, 0.05)


class SuggestPureTests(unittest.TestCase):
    def test_syllabus_suggestions_complete_the_query(self):
        out = suggest("seg", "cia", [MARKETING], [], PROGRAMMES)
        syl = [s for s in out if s["type"] == "syllabus"]
        self.assertTrue(syl)
        self.assertEqual(syl[0]["label"], "Unit 2: Segmentation, Targeting and Positioning")
        self.assertIn("question paper", syl[0]["query"])
        self.assertEqual(syl[0]["fields"]["unit"], "2")
        self.assertIn("CO1", syl[0]["fields"]["cos"])
        self.assertLessEqual(len(out), 8)
        self.assertEqual(len({(s["tool"], s["query"].lower()) for s in out}), len(out))  # no duplicates

    def test_templates_from_typed_words(self):
        out = suggest("consumer beh", "ppt", [], [], PROGRAMMES)
        self.assertTrue(any(s["query"].startswith("slides on Consumer Behaviour") for s in out))
        out = suggest("pricing 20 marks", "cia", [], [], PROGRAMMES)
        self.assertTrue(any(s["query"] == "pricing question paper, 20 marks, 45 min" for s in out))

    def test_other_tool_offer_comes_first(self):
        out = suggest("rubric for presentation", "ppt", [], [], PROGRAMMES)
        self.assertEqual(out[0]["type"], "tool")
        self.assertEqual(out[0]["label"], "Open Rubric Builder with this")
        self.assertEqual(out[0]["href"], "/rubric-builder?q=rubric%20for%20presentation")

    def test_half_typed_word_does_not_pick_a_tool(self):
        out = suggest("unit 2 mark", "cia", [MARKETING], [], PROGRAMMES)
        self.assertFalse(any(s["type"] == "tool" for s in out))
        self.assertTrue(any(s["type"] == "syllabus" for s in out))

    def test_hidden_tools_are_not_suggested(self):
        out = suggest("rubric for presentation", "ppt", [], [], PROGRAMMES, hidden_tools=["rubric"])
        self.assertFalse(any(s["tool"] == "rubric" for s in out))


class AskApiTests(Base):
    def setUp(self):
        super().setUp()
        ask._ai_backoff_until = 0.0
        unit_data = lambda subject: {  # noqa: E731
            "outcomes": [{"code": "CO1", "text": f"Explain {subject}"}],
            "units": [{"number": "1", "title": f"Basics of {subject}", "topics": [f"{subject} overview"]}],
        }
        rows = [
            (self.a, self.a_teacher, "Marketing Management", False),  # mine
            (self.a, self.a_admin, "Business Statistics", True),      # shared in my college
            (self.a, self.a_admin, "Cost Accounting", False),         # colleague's private one
            (self.b, self.b_teacher, "Quantum Marketing", True),      # other college, even if shared
        ]
        self.syl_ids = {}
        for inst, owner, subject, shared in rows:
            row = Syllabus(institution_id=inst.id, owner_id=owner.id, subject=subject, code="",
                           programme="MBA", semester="1", data=unit_data(subject), shared=shared)
            db.session.add(row)
            db.session.flush()
            self.syl_ids[subject] = row.id
        for inst, user, title in [(self.a, self.a_teacher, "Marketing CIA alpha"),
                                  (self.a, self.a_admin, "Marketing admin paper"),
                                  (self.b, self.b_teacher, "Marketing beta paper")]:
            db.session.add(WorkItem(institution_id=inst.id, user_id=user.id, public_id=f"w-{user.id}", tool="cia",
                                    title=title, summary="", state={}))
        db.session.commit()

    def suggestions(self, c, q, tool="cia"):
        r = c.get(f"/api/ask/suggest?q={q}&tool={tool}")
        self.assertEqual(r.status_code, 200)
        return r.get_json()["suggestions"]

    def test_requires_login(self):
        c = app.test_client()
        self.assertEqual(c.get("/api/ask/suggest?q=x").status_code, 401)

    def test_suggest_own_and_shared_only(self):
        c = self.client_for("teacher@alpha.test")
        text = json.dumps(self.suggestions(c, "marketing"))
        self.assertIn("Marketing Management", text)
        self.assertIn("Marketing CIA alpha", text)
        self.assertNotIn("Marketing admin paper", text)   # colleague's work
        self.assertNotIn("Marketing beta paper", text)    # other college's work
        self.assertNotIn("Quantum", text)                 # other college's syllabus
        stats = self.suggestions(c, "statistics")
        self.assertTrue(any(s["type"] == "syllabus" and s["fields"].get("subject") == "Business Statistics" for s in stats))
        cost = self.suggestions(c, "cost")
        self.assertFalse(any(s["type"] == "syllabus" for s in cost))  # private to the admin
        recent = self.suggestions(c, "")
        self.assertEqual([s["label"] for s in recent], ["Marketing CIA alpha"])
        self.assertTrue(recent[0]["href"].startswith("/cia-setter?open="))

    def test_suggest_other_college_sees_nothing_of_alpha(self):
        c = self.client_for("teacher@beta.test")
        items = self.suggestions(c, "marketing")
        text = json.dumps(items)
        self.assertIn("Quantum Marketing", text)
        self.assertIn("Marketing beta paper", text)
        self.assertNotIn("alpha", text)
        used = {s["fields"].get("syllabusId") for s in items} - {None}
        self.assertEqual(used, {self.syl_ids["Quantum Marketing"]})

    def test_parse_without_key_uses_basic_reading(self):
        c = self.client_for("teacher@alpha.test")
        with mock.patch("features.ai.call_llm", side_effect=ValueError("No AI API key configured in .env.")):
            r = self.api(c, "POST", "/api/ask/parse", json={"query": "unit 1 marketing question paper, 20 marks", "tool": "cia"})
        self.assertEqual(r.status_code, 200)
        d = r.get_json()
        self.assertEqual((d["tool"], d["readBy"]), ("cia", "basic"))
        self.assertEqual(d["fields"]["subject"], "Marketing Management")  # from their syllabus
        self.assertEqual(d["fields"]["unitTitle"], "Basics of Marketing Management")
        self.assertIn("CO1", d["fields"]["cos"])
        self.assertEqual(d["url"], "/cia-setter")

    def test_parse_with_invalid_key_still_parses(self):
        c = self.client_for("teacher@alpha.test")
        with mock.patch("features.ai.call_llm", side_effect=RuntimeError("API_KEY_INVALID")):
            r = self.api(c, "POST", "/api/ask/parse", json={"query": "slides on pricing, 10 slides", "tool": "ppt"})
        d = r.get_json()
        self.assertEqual((r.status_code, d["readBy"], d["fields"]["slides"]), (200, "basic", 10))

    def test_parse_with_ai_merges_fields(self):
        c = self.client_for("teacher@alpha.test")
        reply = json.dumps({"tool": "ppt", "fields": {"subject": "Marketing Management", "topic": "Segmentation of rural markets",
                                                       "slides": 99, "programme": "BBA", "indian": True, "duration": 50}})
        with mock.patch("features.ai.call_llm", return_value={"reply": reply}) as llm:
            r = self.api(c, "POST", "/api/ask/parse", json={"query": "rural mkting segmntation slides, 12 slides", "tool": "ppt"})
        self.assertTrue(llm.called)
        d = r.get_json()
        self.assertEqual((r.status_code, d["readBy"], d["tool"]), (200, "ai", "ppt"))
        f = d["fields"]
        self.assertEqual(f["slides"], 12)            # the teacher's own number wins
        self.assertEqual(f["topic"], "Segmentation of rural markets")
        self.assertEqual(f["programme"], "BBA")
        self.assertEqual(f["duration"], 50)
        self.assertEqual(f["subject"], "Marketing Management")
        self.assertIn("CO1", f["cos"])               # completed from their syllabus after the AI's reading

    def test_parse_ignores_bad_ai_answer(self):
        c = self.client_for("teacher@alpha.test")
        with mock.patch("features.ai.call_llm", return_value={"reply": "Sorry, I can't help with that."}):
            r = self.api(c, "POST", "/api/ask/parse", json={"query": "marketing paper 20 marks", "tool": "cia"})
        d = r.get_json()
        self.assertEqual((r.status_code, d["readBy"], d["fields"]["marks"]), (200, "basic", 20))

    def test_parse_needs_words_and_csrf(self):
        c = self.client_for("teacher@alpha.test")
        self.assertEqual(self.api(c, "POST", "/api/ask/parse", json={"query": "  "}).status_code, 400)
        self.assertIn(c.post("/api/ask/parse", json={"query": "x"}).status_code, (400, 403))

    def test_ask_redirect_routes_to_tool(self):
        c = self.client_for("teacher@alpha.test")
        r = c.get("/ask?q=rubric for group presentation")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/rubric-builder?q=rubric%20for%20group%20presentation", r.headers["Location"])
        self.assertIn("/", c.get("/ask").headers["Location"])

    def test_dashboard_has_query_box(self):
        c = self.client_for("teacher@alpha.test")
        html = c.get("/").get_data(as_text=True)
        for needle in ('data-ask-home', 'id="greeting"', 'id="heroCollege"', 'id="aiStatus"', 'id="homeStage"', 'action="/ask"'):
            self.assertIn(needle, html)


if __name__ == "__main__":
    unittest.main()
