"""My Syllabus: reading (heuristic + AI), CRUD, sharing inside one college only, coverage, plan, exports.

Run:  .venv/Scripts/python -m unittest discover -s tests
"""

import io
import json
import unittest
from datetime import date
from unittest import mock

from test_saas import Base, app  # noqa: F401  (Base sets up two colleges and their users)

from features import syllabus_parse as sp

MBA = """BANGALORE UNIVERSITY
MBA – II Semester
Course Code: MBA 2.1        Course Title: MARKETING MANAGEMENT
Credits: 4

Course Outcomes:
On completion of the course, students will be able to:
CO1: Understand the core concepts of marketing and the marketing environment.
CO2 - Analyse consumer behaviour and apply segmentation, targeting and positioning.
CO 3. Design product, pricing and distribution decisions for Indian markets.

UNIT – I: INTRODUCTION TO MARKETING (10 Hrs)
Marketing – Meaning, Definition, Scope; Core concepts of marketing; Marketing environment – micro and macro; Marketing mix, 4Ps and 7Ps.

UNIT – II  SEGMENTATION, TARGETING AND POSITIONING   12 Hours
Market segmentation – bases of segmenting consumer markets, business markets; Targeting strategies; Positioning
and perceptual maps; Differentiation.

UNIT III PRODUCT AND PRICING DECISIONS
Product levels, product life cycle, new product development; Branding and packaging;
Pricing – objectives, methods and strategies.
(12 Hrs)

UNIT IV: Promotion and Distribution (10 Hours)
• Integrated marketing communication
• Advertising and sales promotion
• Channels of distribution, retailing and e-commerce

Text Books:
1. Philip Kotler and Kevin Lane Keller, Marketing Management, Pearson, 15th Edition.
2. Ramaswamy V.S. and Namakumari S., Marketing Management,
   McGraw Hill, 6th Edition.
Reference Books:
1. Rajan Saxena, Marketing Management, McGraw Hill.
2. Tapan Panda, Marketing Management, Excel Books.
"""

BCA = """Course: BCA    Semester: III
Subject: Data Structures using C    Subject Code: BCA-303
Course Objectives:
To introduce the fundamentals of data structures.

Module 1 Introduction to Data Structures                  8 hours
Definition and classification of data structures, Abstract data types, Arrays – one and two dimensional, Sparse matrices.

Module 2: Stacks and Queues - 10 hrs
Stack operations; Applications of stacks: infix to postfix conversion, evaluation of postfix expressions; Queues, circular queues, priority queues.

Module 3: Linked Lists (10 Hrs)
Singly linked lists; Doubly linked lists; Circular linked lists; Applications.

Module 4: Trees and Graphs (12 Hrs)
Binary trees, tree traversals, binary search trees; Graphs – representation, BFS and DFS.

Learning Outcomes
1. Explain the use of basic data structures.
2. Implement stacks, queues and linked lists in C.
3. Apply trees and graphs to solve problems.

Textbooks
Reema Thareja, Data Structures Using C, Oxford University Press.
References
Seymour Lipschutz, Data Structures, Schaum's Outlines, McGraw Hill.
"""

BCOM = """B.Com (Hons) – Semester 4
FINANCIAL MANAGEMENT  (BCH 4.3)

Chapter 1 – Introduction
Nature, scope and objectives of financial management; Time value of money; Risk and return.
Teaching Hours: 9

Chapter 2 – Capital Budgeting
Payback period, ARR, NPV, IRR and profitability index; Capital rationing.
Teaching Hours: 12

Chapter 3 – Cost of Capital and Capital Structure
Cost of debt, preference and equity capital; WACC; Theories of capital structure – NI, NOI, MM.
Teaching Hours: 12

Total Hours: 33
"""

AI_REPLY = {
    "subject": "Marketing Management", "code": "MBA 2.1", "programme": "MBA", "semester": "II",
    "outcomes": [{"code": "CO1", "text": "Understand marketing concepts"}],
    "units": [
        {"number": "1", "title": "Introduction to Marketing", "hours": 10, "topics": ["Meaning and scope", "Marketing mix"]},
        {"number": "2", "title": "STP", "hours": "12", "topics": ["Segmentation", "Targeting", "Positioning"]},
    ],
    "textbooks": ["Kotler, Marketing Management"], "references": [],
}


def payload(**over):
    body = {
        "subject": "Marketing Management", "code": "MBA 2.1", "programme": "MBA", "semester": "II",
        "outcomes": [{"code": "CO1", "text": "Understand marketing"}],
        "units": [
            {"number": "1", "title": "Introduction", "hours": 2, "topics": ["Meaning", "Scope", "Marketing mix"]},
            {"number": "2", "title": "Segmentation, Targeting and Positioning", "hours": 4,
             "topics": ["Segmentation", "Targeting", "Positioning", "Perceptual maps"]},
        ],
        "textbooks": ["Kotler"], "references": ["Saxena"],
    }
    body.update(over)
    return body


class HeuristicParser(unittest.TestCase):
    def test_mba_units_hours_topics_outcomes_books(self):
        d = sp.heuristic_parse(MBA)
        self.assertEqual(d["subject"], "Marketing Management")
        self.assertEqual(d["code"], "MBA 2.1")
        self.assertEqual(d["programme"], "MBA")
        self.assertEqual(d["semester"], "II")
        self.assertEqual([u["number"] for u in d["units"]], ["1", "2", "3", "4"])
        self.assertEqual([u["hours"] for u in d["units"]], [10, 12, 12, 10])
        self.assertEqual(d["units"][0]["title"], "Introduction to Marketing")
        self.assertEqual(d["units"][1]["title"], "Segmentation, Targeting and Positioning")
        self.assertIn("Targeting strategies", d["units"][1]["topics"])
        self.assertIn("Positioning and perceptual maps", d["units"][1]["topics"])  # wrapped line joined
        self.assertIn("Advertising and sales promotion", d["units"][3]["topics"])  # bullets
        self.assertEqual([o["code"] for o in d["outcomes"]], ["CO1", "CO2", "CO3"])
        self.assertEqual(len(d["textbooks"]), 2)
        self.assertIn("McGraw Hill, 6th Edition", d["textbooks"][1])  # continuation line joined
        self.assertEqual(len(d["references"]), 2)

    def test_bca_modules_and_uncoded_outcomes(self):
        d = sp.heuristic_parse(BCA)
        self.assertEqual(d["subject"], "Data Structures using C")
        self.assertEqual(d["code"], "BCA-303")
        self.assertEqual(d["programme"], "BCA")
        self.assertEqual(d["semester"], "III")
        self.assertEqual([u["title"] for u in d["units"]],
                         ["Introduction to Data Structures", "Stacks and Queues", "Linked Lists", "Trees and Graphs"])
        self.assertEqual([u["hours"] for u in d["units"]], [8, 10, 10, 12])
        self.assertIn("Doubly linked lists", d["units"][2]["topics"])
        self.assertEqual([o["code"] for o in d["outcomes"]], ["CO1", "CO2", "CO3"])
        self.assertTrue(d["textbooks"][0].startswith("Reema Thareja"))
        self.assertTrue(d["references"][0].startswith("Seymour"))

    def test_title_line_with_details_and_no_label(self):
        d = sp.heuristic_parse("FINANCIAL MANAGEMENT (BBA Semester IV) Course Code: BBA401\n"
                               "Course Outcomes:\nCO1: Explain the goals of financial management\n\n"
                               "UNIT I: Introduction to Financial Management (8 Hrs)\n"
                               "Meaning, scope and objectives; role of finance manager\n")
        self.assertEqual(d["subject"], "Financial Management")  # not a topic line from below the units
        self.assertEqual(d["code"], "BBA401")
        self.assertEqual(d["semester"], "IV")

    def test_bcom_chapters_with_hours_lines(self):
        d = sp.heuristic_parse(BCOM)
        self.assertEqual(d["subject"], "Financial Management")
        self.assertEqual(d["code"], "BCH 4.3")
        self.assertEqual(len(d["units"]), 3)
        self.assertEqual([u["hours"] for u in d["units"]], [9, 12, 12])
        self.assertIn("Time value of money", d["units"][0]["topics"])
        self.assertIn("WACC", d["units"][2]["topics"])
        for u in d["units"]:
            self.assertFalse(any("total" in t.lower() for t in u["topics"]))

    def test_docx_table_syllabus(self):
        from docx import Document
        doc = Document()
        doc.add_paragraph("Course Title: Business Statistics")
        t = doc.add_table(rows=3, cols=3)
        for r, cells in enumerate([("Unit", "Content", "Hours"),
                                   ("I", "Introduction\nMeaning, scope and limitations of statistics; Collection of data", "8"),
                                   ("II", "Measures of central tendency\nMean, median, mode; Geometric mean", "10")]):
            for c, v in enumerate(cells):
                t.cell(r, c).text = v
        buf = io.BytesIO()
        doc.save(buf)
        text = sp.extract_upload_text("stats.docx", buf.getvalue())
        d = sp.heuristic_parse(text)
        self.assertEqual(d["subject"], "Business Statistics")
        self.assertEqual([(u["number"], u["title"], u["hours"]) for u in d["units"]],
                         [("1", "Introduction", 8), ("2", "Measures of central tendency", 10)])
        self.assertIn("Collection of data", d["units"][0]["topics"])

    def test_clean_caps_and_types(self):
        d = sp.clean_syllabus({"subject": "x" * 500, "units": [{"number": "IV", "title": "T", "hours": "abc",
                                                               "topics": ["a" * 900] + [f"t{i}" for i in range(100)]}] * 50})
        self.assertLessEqual(len(d["subject"]), 201)
        self.assertEqual(len(d["units"]), sp.MAX_UNITS)
        self.assertEqual(d["units"][0]["number"], "4")
        self.assertIsNone(d["units"][0]["hours"])
        self.assertEqual(len(d["units"][0]["topics"]), sp.MAX_TOPICS)
        self.assertLessEqual(len(d["units"][0]["topics"][0]), sp.TOPIC_CHARS + 1)
        self.assertEqual(sp.clean_syllabus("nonsense")["units"], [])

    def test_instruction_names_every_key(self):
        text = sp.build_instruction()
        for key in ("subject", "code", "programme", "semester", "outcomes", "units", "hours", "topics", "textbooks", "references"):
            self.assertIn(key, text)


class PlanBuilder(unittest.TestCase):
    def test_dates_skip_non_class_days_and_holidays(self):
        data = payload()
        # Mon 4 Jan 2027; classes Mon/Wed/Fri; Wed 6 Jan is a holiday
        plan = sp.build_plan(data, {"start": "2027-01-04", "days": [0, 2, 4], "minutes": 60, "holidays": ["2027-01-06"]})
        dates = [s["date"] for s in plan["sessions"]]
        self.assertEqual(plan["totalSessions"], 6)  # 2 h + 4 h at 60 min
        self.assertEqual(dates[:3], ["2027-01-04", "2027-01-08", "2027-01-11"])
        for iso in dates:
            self.assertIn(date.fromisoformat(iso).weekday(), (0, 2, 4))
            self.assertNotEqual(iso, "2027-01-06")
        self.assertEqual([u["sessions"] for u in plan["units"]], [2, 4])
        # every topic appears, in order
        flat = [t for s in plan["sessions"] for t in s["topics"]]
        self.assertEqual(flat, data["units"][0]["topics"] + data["units"][1]["topics"])

    def test_fewer_topics_than_classes_and_missing_hours(self):
        data = {"units": [{"number": "1", "title": "A", "hours": 3, "topics": ["Only one"]},
                          {"number": "2", "title": "B", "hours": None, "topics": ["x", "y"]}]}
        plan = sp.build_plan(data, {"start": "2027-01-04", "days": [0, 1, 2, 3, 4], "minutes": 60})
        self.assertEqual([u["sessions"] for u in plan["units"]], [3, 3])  # missing hours = average of others
        self.assertTrue(plan["sessions"][1]["continued"])

    def test_overrun_flag(self):
        plan = sp.build_plan(payload(), {"start": "2027-01-04", "days": [0], "minutes": 60, "end": "2027-01-20"})
        self.assertTrue(plan["overrun"])


class SyllabusApi(Base):
    def create(self, c, **over):
        r = self.api(c, "POST", "/api/syllabi", json=payload(**over))
        self.assertEqual(r.status_code, 201, r.get_data(as_text=True))
        return r.get_json()["syllabus"]

    # ---- reading

    def test_read_uses_ai_when_available(self):
        c = self.client_for("teacher@alpha.test")
        with mock.patch("features.ai.call_llm", return_value={"reply": "```json\n" + json.dumps(AI_REPLY) + "\n```"}) as llm:
            r = self.api(c, "POST", "/api/syllabi/read", json={"text": MBA})
        self.assertEqual(r.status_code, 200)
        body = r.get_json()
        self.assertEqual(body["readBy"], "ai")
        self.assertNotIn("notice", body)
        self.assertEqual([u["title"] for u in body["syllabus"]["units"]], ["Introduction to Marketing", "STP"])
        self.assertEqual(body["syllabus"]["units"][1]["hours"], 12)
        system = llm.call_args[0][0]
        self.assertIn("Return ONLY one JSON object", system)
        self.assertIn("UNIT", llm.call_args[0][1][0]["content"])

    def test_read_without_key_falls_back_to_basic(self):
        c = self.client_for("teacher@alpha.test")
        with mock.patch("features.ai.call_llm", side_effect=ValueError("No AI API key configured")):
            r = self.api(c, "POST", "/api/syllabi/read", json={"text": MBA})
        self.assertEqual(r.status_code, 200)
        body = r.get_json()
        self.assertEqual(body["readBy"], "basic")
        self.assertEqual(body["aiStatus"], "not_configured")
        self.assertEqual(body["notice"], "Read without AI. Please check the units.")
        self.assertEqual(len(body["syllabus"]["units"]), 4)

    def test_read_bad_ai_answer_falls_back(self):
        c = self.client_for("teacher@alpha.test")
        with mock.patch("features.ai.call_llm", return_value={"reply": "Sorry, I can't."}):
            r = self.api(c, "POST", "/api/syllabi/read", json={"text": BCA})
        self.assertEqual(r.get_json()["readBy"], "basic")
        self.assertEqual(len(r.get_json()["syllabus"]["units"]), 4)

    def test_read_file_upload_and_errors(self):
        c = self.client_for("teacher@alpha.test")
        with c.session_transaction() as s:
            tok = s.get("_csrf")
        if tok is None:
            c.get("/setup")
            with c.session_transaction() as s:
                tok = s.get("_csrf")
        with mock.patch("features.ai.call_llm", side_effect=ValueError("No AI API key configured")):
            r = c.post("/api/syllabi/read", data={"file": (io.BytesIO(BCOM.encode()), "fm.txt")},
                       headers={"X-CSRF-Token": tok}, content_type="multipart/form-data")
            self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
            self.assertEqual(len(r.get_json()["syllabus"]["units"]), 3)
            r = c.post("/api/syllabi/read", data={"file": (io.BytesIO(b"%PDF-1.4 broken"), "x.pdf")},
                       headers={"X-CSRF-Token": tok}, content_type="multipart/form-data")
            self.assertEqual(r.status_code, 400)
            self.assertIn("paste the text", r.get_json()["error"])
            r = c.post("/api/syllabi/read", data={"file": (io.BytesIO(b"abc"), "x.exe")},
                       headers={"X-CSRF-Token": tok}, content_type="multipart/form-data")
            self.assertEqual(r.status_code, 400)
        r = self.api(c, "POST", "/api/syllabi/read", json={"text": "hi"})
        self.assertEqual(r.status_code, 400)

    # ---- CRUD and owner-only edits

    def test_crud_and_owner_only(self):
        owner = self.client_for("teacher@alpha.test")
        colleague = self.client_for("admin@alpha.test")
        s = self.create(owner)
        sid = s["id"]
        self.assertTrue(s["mine"])
        self.assertFalse(s["shared"])

        # private: a colleague in the same college can't see it
        self.assertEqual(self.api(colleague, "GET", f"/api/syllabi/{sid}").status_code, 404)
        self.assertEqual(colleague.get("/api/syllabi").get_json()["syllabi"], [])

        r = self.api(owner, "PUT", f"/api/syllabi/{sid}", json=payload(subject="Marketing Management II"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["syllabus"]["subject"], "Marketing Management II")

        # shared: the colleague sees it read-only
        self.assertEqual(self.api(owner, "POST", f"/api/syllabi/{sid}/share", json={"shared": True}).status_code, 200)
        got = self.api(colleague, "GET", f"/api/syllabi/{sid}").get_json()["syllabus"]
        self.assertFalse(got["mine"])
        self.assertEqual(got["ownerName"], "Alpha Teacher")
        self.assertEqual(self.api(colleague, "PUT", f"/api/syllabi/{sid}", json=payload()).status_code, 403)
        self.assertEqual(self.api(colleague, "DELETE", f"/api/syllabi/{sid}").status_code, 403)
        self.assertEqual(self.api(colleague, "POST", f"/api/syllabi/{sid}/share", json={"shared": False}).status_code, 403)
        self.assertEqual(self.api(colleague, "POST", f"/api/syllabi/{sid}/coverage", json={"unit": 0, "topic": 0}).status_code, 403)

        # make my copy: the colleague owns an editable, private copy
        r = self.api(colleague, "POST", f"/api/syllabi/{sid}/copy", json={})
        self.assertEqual(r.status_code, 201)
        copy = r.get_json()["syllabus"]
        self.assertTrue(copy["mine"])
        self.assertFalse(copy["shared"])
        self.assertNotEqual(copy["id"], sid)
        self.assertEqual(self.api(colleague, "PUT", f"/api/syllabi/{copy['id']}", json=payload(subject="Mine")).status_code, 200)

        self.assertEqual(self.api(owner, "DELETE", f"/api/syllabi/{sid}").status_code, 200)
        self.assertEqual(self.api(owner, "GET", f"/api/syllabi/{sid}").status_code, 404)

    def test_validation(self):
        c = self.client_for("teacher@alpha.test")
        self.assertEqual(self.api(c, "POST", "/api/syllabi", json=payload(subject="")).status_code, 400)
        self.assertEqual(self.api(c, "POST", "/api/syllabi", json=payload(units=[])).status_code, 400)
        r = self.api(c, "POST", "/api/syllabi", json=payload(notes="x" * 700_000))
        self.assertEqual(r.status_code, 413)
        big = payload(units=[{"number": str(i), "title": f"U{i}", "topics": [f"t{j}" for j in range(80)]} for i in range(45)])
        s = self.api(c, "POST", "/api/syllabi", json=big).get_json()["syllabus"]
        self.assertEqual(len(s["units"]), sp.MAX_UNITS)
        self.assertEqual(len(s["units"][0]["topics"]), sp.MAX_TOPICS)

    # ---- college isolation

    def test_shared_only_inside_same_college(self):
        alpha = self.client_for("teacher@alpha.test")
        beta = self.client_for("teacher@beta.test")
        sid = self.create(alpha, shared=True)["id"]
        self.assertEqual(beta.get("/api/syllabi").get_json()["syllabi"], [])
        self.assertEqual(beta.get("/api/syllabi/library").get_json()["syllabi"], [])
        for method, url, body in [("GET", f"/api/syllabi/{sid}", None), ("PUT", f"/api/syllabi/{sid}", payload()),
                                  ("DELETE", f"/api/syllabi/{sid}", None), ("POST", f"/api/syllabi/{sid}/copy", {}),
                                  ("POST", f"/api/syllabi/{sid}/share", {"shared": False}),
                                  ("POST", f"/api/syllabi/{sid}/coverage", {"unit": 0, "topic": 0}),
                                  ("POST", f"/api/syllabi/{sid}/plan", {}),
                                  ("POST", f"/api/syllabi/{sid}/plan/export", {"format": "docx"})]:
            r = self.api(beta, method, url, json=body)
            self.assertEqual(r.status_code, 404, f"{method} {url}")
        # Alpha colleague does see it
        self.assertEqual(len(self.client_for("admin@alpha.test").get("/api/syllabi").get_json()["syllabi"]), 1)

    def test_login_required(self):
        c = app.test_client()
        self.assertEqual(c.get("/api/syllabi").status_code, 401)
        self.assertEqual(c.get("/syllabus").status_code, 302)

    # ---- shared contract for the ask bar

    def test_api_syllabi_contract_shape(self):
        alpha = self.client_for("teacher@alpha.test")
        self.create(alpha)
        other = self.client_for("admin@alpha.test")
        self.create(other, subject="Accounting", shared=True)
        self.create(other, subject="Private one")
        r = alpha.get("/api/syllabi")
        self.assertEqual(r.status_code, 200)
        items = r.get_json()["syllabi"]
        self.assertEqual([i["subject"] for i in items], ["Marketing Management", "Accounting"])  # mine first
        for i in items:
            self.assertEqual(set(i), {"id", "subject", "code", "programme", "semester", "shared", "mine", "outcomes", "units"})
            for o in i["outcomes"]:
                self.assertEqual(set(o), {"code", "text"})
            for u in i["units"]:
                self.assertEqual(set(u), {"number", "title", "hours", "topics"})
                self.assertIsInstance(u["number"], str)
                self.assertTrue(all(isinstance(t, str) for t in u["topics"]))
        self.assertEqual([i["mine"] for i in items], [True, False])

    # ---- coverage

    def test_coverage_tick_untick_and_survives_edit(self):
        c = self.client_for("teacher@alpha.test")
        sid = self.create(c)["id"]
        r = self.api(c, "POST", f"/api/syllabi/{sid}/coverage", json={"unit": 1, "topic": 2, "taught": True, "date": "2027-02-01"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["coverage"], {"1:2": "2027-02-01"})
        self.assertEqual(r.get_json()["topicCount"], 7)
        self.api(c, "POST", f"/api/syllabi/{sid}/coverage", json={"unit": 0, "topic": 0, "taught": True})
        self.api(c, "POST", f"/api/syllabi/{sid}/coverage", json={"unit": 0, "topic": 0, "taught": False})
        self.assertEqual(self.api(c, "POST", f"/api/syllabi/{sid}/coverage", json={"unit": 9, "topic": 0}).status_code, 400)
        self.assertEqual(self.api(c, "POST", f"/api/syllabi/{sid}/coverage", json={"unit": -1, "topic": 0}).status_code, 400)
        lib = c.get("/api/syllabi/library").get_json()["syllabi"][0]
        self.assertEqual(lib["covered"], 1)
        # editing: "Positioning" moves to position 0 in unit 2; its tick follows it
        body = payload()
        body["units"][1]["topics"] = ["Positioning", "Segmentation", "Targeting"]
        s = self.api(c, "PUT", f"/api/syllabi/{sid}", json=body).get_json()["syllabus"]
        self.assertEqual(s["coverage"], {"1:0": "2027-02-01"})

    # ---- plan + exports

    def test_plan_endpoint_saves_settings_for_owner(self):
        c = self.client_for("teacher@alpha.test")
        sid = self.create(c)["id"]
        settings = {"start": "2027-01-04", "days": [1, 3], "minutes": 120, "holidays": ["2027-01-05"]}
        r = self.api(c, "POST", f"/api/syllabi/{sid}/plan", json=settings)
        self.assertEqual(r.status_code, 200)
        plan = r.get_json()["plan"]
        self.assertEqual(plan["totalSessions"], 3)  # 6 h at 2 h per class
        self.assertEqual([s["date"] for s in plan["sessions"]], ["2027-01-07", "2027-01-12", "2027-01-14"])
        lib = c.get(f"/api/syllabi/{sid}").get_json()["syllabus"]
        self.assertEqual(lib["planSettings"]["days"], [1, 3])

    def test_exports_are_valid_files(self):
        from docx import Document
        from openpyxl import load_workbook
        c = self.client_for("teacher@alpha.test")
        sid = self.create(c)["id"]
        self.api(c, "POST", f"/api/syllabi/{sid}/coverage", json={"unit": 0, "topic": 0, "taught": True})
        settings = {"start": "2027-01-04", "days": [0, 2, 4], "minutes": 60, "holidays": ["2027-01-06"]}
        r = self.api(c, "POST", f"/api/syllabi/{sid}/plan/export", json=dict(settings, format="docx"))
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r.headers["Content-Disposition"])
        doc = Document(io.BytesIO(r.data))
        self.assertEqual(len(doc.tables[0].rows), 1 + 6)
        self.assertIn("Meaning", doc.tables[0].rows[1].cells[3].text)
        self.assertTrue(any("Teaching plan" in p.text for p in doc.paragraphs))

        r = self.api(c, "POST", f"/api/syllabi/{sid}/plan/export", json=dict(settings, format="xlsx"))
        self.assertEqual(r.status_code, 200)
        wb = load_workbook(io.BytesIO(r.data))
        ws = wb["Teaching plan"]
        values = [row for row in ws.iter_rows(values_only=True) if row and isinstance(row[0], int)]
        self.assertEqual(len(values), 6)
        self.assertEqual(values[0][2], "Mon")
        self.assertEqual(values[0][6], "Yes")  # taught
        self.assertIn("Holidays", wb.sheetnames)

        r = self.api(c, "POST", f"/api/syllabi/{sid}/plan/export", json={"format": "pdf"})
        self.assertEqual(r.status_code, 400)

    def test_page_renders(self):
        c = self.client_for("teacher@alpha.test")
        r = c.get("/syllabus")
        self.assertEqual(r.status_code, 200)
        html = r.get_data(as_text=True)
        for needle in ('id="sylQuery"', "Read my syllabus", 'id="sylFile"', 'id="sylPaste"', "Semester plan"):
            self.assertIn(needle, html)


if __name__ == "__main__":
    unittest.main()
