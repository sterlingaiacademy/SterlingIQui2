"""College letterhead (admin) + teacher export preferences + branded Word/PowerPoint exports."""

import io
import unittest

from test_saas import Base, app  # noqa: F401  (tests dir is on sys.path under discover)

from saas.models import AuditLog, Institution, User, db


def png_bytes(size=(320, 120), color=(163, 50, 75)):
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


def jpg_bytes():
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (900, 300), (20, 60, 120)).save(buf, format="JPEG")
    return buf.getvalue()


DECK = {
    "deck_title": "Market segmentation",
    "deck_subtitle": "MBA · Marketing Management",
    "slides": [{
        "title": "Why segment?",
        "bullets": ["Customers differ", "Focus spend"],
        "table": {"headers": ["Basis", "Example"], "rows": [["Age", "Gen Z"]]},
        "case_study": "Tata Motors and the Nano.",
    }],
}


class BrandingTests(Base):
    def upload_logo(self, c, data=None, filename="logo.png", **form):
        fields = {"letterhead_line": "Affiliated to Bangalore University · NAAC A+", "color": "#A3324B"}
        fields.update(form)
        if data is not None:
            fields["logo"] = (io.BytesIO(data), filename)
        return self.post(c, "/admin/branding", fields, content_type="multipart/form-data")

    def set_alpha_logo(self):
        admin = self.client_for("admin@alpha.test")
        r = self.upload_logo(admin, png_bytes())
        self.assertEqual(r.status_code, 302)
        return admin

    # ---------------------------------------------------------------- letterhead

    def test_admin_uploads_logo_teacher_can_fetch(self):
        admin = self.client_for("admin@alpha.test")
        r = self.upload_logo(admin, jpg_bytes(), filename="logo.jpg")
        self.assertEqual(r.status_code, 302)
        self.assertIn("tab=settings", r.headers["Location"])
        inst = db.session.get(Institution, self.a.id)
        b = inst.settings["branding"]
        self.assertEqual(b["color"], "#A3324B")
        self.assertIn("NAAC A+", b["letterhead_line"])
        self.assertTrue(b["logo_b64"])
        self.assertTrue(AuditLog.query.filter_by(action="college.letterhead_changed", institution_id=self.a.id).count())

        teacher = self.client_for("teacher@alpha.test")
        r = teacher.get("/branding/logo.png")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, "image/png")
        self.assertTrue(r.data.startswith(b"\x89PNG"))
        # Normalised to at most 600 px on the longest side.
        from PIL import Image
        self.assertLessEqual(max(Image.open(io.BytesIO(r.data)).size), 600)

        # The admin page shows the card with a live preview of the saved logo.
        page = admin.get("/admin/?tab=settings").get_data(as_text=True)
        self.assertIn('id="letterhead"', page)
        self.assertIn("/branding/logo.png?v=", page)
        self.assertIn("Remove logo", page)

    def test_other_college_gets_404(self):
        self.set_alpha_logo()
        for email in ("teacher@beta.test", "admin@beta.test"):
            r = self.client_for(email).get("/branding/logo.png")
            self.assertEqual(r.status_code, 404, email)

    def test_teacher_cannot_set_letterhead(self):
        teacher = self.client_for("teacher@alpha.test")
        r = self.upload_logo(teacher, png_bytes())
        self.assertEqual(r.status_code, 403)
        self.assertNotIn("branding", db.session.get(Institution, self.a.id).settings or {})

    def test_bad_image_gives_friendly_error(self):
        admin = self.client_for("admin@alpha.test")
        r = self.upload_logo(admin, b"%PDF-1.4 not an image", filename="logo.png")
        self.assertEqual(r.status_code, 302)
        page = admin.get("/admin/?tab=settings").get_data(as_text=True)
        self.assertIn("isn&#39;t an image we can read", page)
        self.assertNotIn("branding", db.session.get(Institution, self.a.id).settings or {})

    def test_remove_logo_keeps_line(self):
        admin = self.set_alpha_logo()
        r = self.post(admin, "/admin/branding", {"remove_logo": "1"})
        self.assertEqual(r.status_code, 302)
        b = db.session.get(Institution, self.a.id).settings["branding"]
        self.assertNotIn("logo_b64", b)
        self.assertIn("NAAC A+", b["letterhead_line"])  # untouched by the remove form
        self.assertEqual(self.client_for("teacher@alpha.test").get("/branding/logo.png").status_code, 404)

    def test_beta_admin_cannot_change_alpha(self):
        self.set_alpha_logo()
        beta = self.client_for("admin@beta.test")
        self.upload_logo(beta, png_bytes(color=(0, 0, 0)), letterhead_line="Beta line", color="#000000")
        a = db.session.get(Institution, self.a.id).settings["branding"]
        self.assertEqual(a["color"], "#A3324B")
        b = db.session.get(Institution, self.b.id).settings["branding"]
        self.assertEqual(b["letterhead_line"], "Beta line")

    # ---------------------------------------------------------------- teacher export preferences

    def test_export_prefs_save_and_show_in_api_me(self):
        self.set_alpha_logo()
        c = self.client_for("teacher@alpha.test")
        page = c.get("/setup").get_data(as_text=True)
        self.assertIn('id="exports"', page)
        self.assertIn('name="slide_theme"', page)
        r = self.post(c, "/setup", {
            "full_name": "Alpha Teacher", "default_programme": "MBA", "indian": "on",
            "page_size": "Letter", "slide_theme": "emerald", "footer_text": "Prepared by Dr. Rao",
            "watermark": "custom", "watermark_custom": "model answers", "show_page_numbers": "on",
            # use_logo left unticked
        })
        self.assertEqual(r.status_code, 302)
        b = self.api(c, "GET", "/api/me").get_json()["branding"]
        self.assertEqual(b["pageSize"], "Letter")
        self.assertEqual(b["slideTheme"], "emerald")
        self.assertEqual(b["footerText"], "Prepared by Dr. Rao")
        self.assertEqual(b["watermark"], "MODEL ANSWERS")
        self.assertFalse(b["useLogo"])
        self.assertTrue(b["showPageNumbers"])
        self.assertEqual(b["color"], "#A3324B")
        self.assertTrue(b["logoUrl"].startswith("/branding/logo.png"))
        self.assertIn("emerald", b["slideThemes"])

    def test_old_settings_form_keeps_export_prefs(self):
        c = self.client_for("teacher@alpha.test")
        self.post(c, "/setup", {"full_name": "Alpha Teacher", "default_programme": "MBA",
                                "page_size": "Letter", "slide_theme": "maroon", "use_logo": "on"})
        self.post(c, "/setup", {"full_name": "Alpha Teacher", "default_programme": "MBA"})
        prefs = db.session.get(User, self.a_teacher.id).preferences["export"]
        self.assertEqual(prefs["page_size"], "Letter")
        self.assertTrue(prefs["use_logo"])

    # ---------------------------------------------------------------- branded files

    def logo_pref(self, c, **over):
        form = {"full_name": "Alpha Teacher", "default_programme": "MBA", "page_size": "A4",
                "slide_theme": "college", "use_logo": "on", "show_page_numbers": "on",
                "footer_text": "Prepared by Dr. Rao", "watermark": "DRAFT"}
        form.update(over)
        self.post(c, "/setup", form)

    def test_docx_exports_are_branded(self):
        from docx import Document
        from docx.shared import Inches

        self.set_alpha_logo()
        c = self.client_for("teacher@alpha.test")
        self.logo_pref(c, page_size="Letter")
        r = self.api(c, "POST", "/api/export-docx", json={"content": "# Unit 2\n- Segmentation", "title": "Notes"})
        self.assertEqual(r.status_code, 200)
        doc = Document(io.BytesIO(r.data))
        sec = doc.sections[0]
        self.assertEqual(sec.page_width, Inches(8.5))
        header = sec.first_page_header
        self.assertTrue(header.part.package and any("image" in p.content_type for p in header.part.package.parts))
        self.assertTrue(any(rel.reltype.endswith("/image") for rel in header.part.rels.values()))
        head_text = " ".join(cell.text for t in header.tables for row in t.rows for cell in row.cells)
        self.assertIn("Alpha College", head_text)
        self.assertIn("DRAFT", head_text)
        footer_xml = sec.footer._element.xml
        self.assertIn("NUMPAGES", footer_xml)
        self.assertIn("Prepared by Dr. Rao", footer_xml)

        r = self.api(c, "POST", "/api/cia-setter/export-docx", json={
            "header": {"dept": "Alpha College", "course": "Marketing", "marks": "20", "duration": "45"},
            "questions": [["1", "Define segmentation.", "5", "L1", "CO1"]],
        })
        self.assertEqual(r.status_code, 200)
        exam = Document(io.BytesIO(r.data))
        self.assertTrue(any(rel.reltype.endswith("/image") for rel in exam.sections[0].first_page_header.part.rels.values()))
        body = "\n".join(p.text for p in exam.paragraphs)
        self.assertNotIn("Alpha College", body)  # named once, in the letterhead

    def test_pptx_exports_are_branded(self):
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE

        self.set_alpha_logo()
        c = self.client_for("teacher@alpha.test")
        self.logo_pref(c)

        def pictures(prs):
            return [s for slide in prs.slides for s in slide.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]

        r = self.api(c, "POST", "/api/ppt-builder/export-pptx", json={"deck": DECK, "theme": "emerald"})
        self.assertEqual(r.status_code, 200)
        prs = Presentation(io.BytesIO(r.data))
        self.assertGreaterEqual(len(prs.slides), 2)
        self.assertGreaterEqual(len(pictures(prs)), len(prs.slides))  # title slide + every content slide
        self.assertEqual(str(prs.slides[0].background.fill.fore_color.rgb), "0B4F3F")  # emerald title_bg
        text = " ".join(s.text_frame.text for slide in prs.slides for s in slide.shapes if s.has_text_frame)
        self.assertIn("Prepared by Dr. Rao", text)

        # Per-download override: no logo.
        r = self.api(c, "POST", "/api/ppt-builder/export-pptx", json={"deck": DECK, "use_logo": False})
        self.assertEqual(pictures(Presentation(io.BytesIO(r.data))), [])

        r = self.api(c, "POST", "/api/platform/export-pptx", json={"content": "# Topic\n- one\n- two", "title": "Deck"})
        self.assertEqual(r.status_code, 200)
        prs = Presentation(io.BytesIO(r.data))
        self.assertTrue(pictures(prs))

    def test_exports_without_branding_still_work(self):
        from docx import Document
        from pptx import Presentation

        c = self.client_for("teacher@beta.test")  # Beta has no letterhead set
        r = self.api(c, "POST", "/api/export-docx", json={"content": "Hello"})
        self.assertEqual(r.status_code, 200)
        Document(io.BytesIO(r.data))
        r = self.api(c, "POST", "/api/ppt-builder/export-pptx", json={"deck": DECK})
        self.assertEqual(r.status_code, 200)
        Presentation(io.BytesIO(r.data))

    def test_builders_unchanged_without_style(self):
        import ppt_builder_service as svc
        from platform_core.docx_exporter import build_docx_bytes
        from platform_core.exam_docx import build_exam_paper_docx
        from platform_core.pptx_exporter import build_pptx_bytes

        self.assertTrue(build_docx_bytes("x"))
        self.assertTrue(build_exam_paper_docx({}, [], [["1", "q"]]))
        self.assertTrue(build_pptx_bytes("# a\n- b"))
        navy = svc.NAVY
        svc.build_slides_pptx_bytes(DECK, style={"theme": "maroon", "logo_png": png_bytes(), "college": "X"})
        self.assertEqual(svc.NAVY, navy)  # palette restored after a themed build
        self.assertEqual(svc._STYLE, {})


if __name__ == "__main__":
    unittest.main()
