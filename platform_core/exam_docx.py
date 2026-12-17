"""
Build an editable Word (.docx) CIA question paper, laid out like the PDF:
exam header from the form fields, Course Outcomes table, Bloom's legend,
questions table, and (optionally) the FACULTY ONLY answer key on a new page.
"""

import io
from typing import Any, Dict, List, Optional, Sequence

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from platform_core.docx_exporter import apply_branding, render_markdown, table_borders as _borders

FONT = "Times New Roman"
GREY = "F2F2F2"


def _set_base_style(doc: Document) -> None:
    style = doc.styles["Normal"]
    style.font.name = FONT
    style.font.size = Pt(11)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    style.paragraph_format.space_after = Pt(4)
    for name in ("Heading 1", "Heading 2", "Heading 3"):
        h = doc.styles[name]
        h.font.name = FONT
        h.font.color.rgb = RGBColor(0, 0, 0)
        h.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)

    section = doc.sections[0]
    section.orientation = WD_ORIENT.PORTRAIT
    section.page_width, section.page_height = Cm(21), Cm(29.7)  # A4
    for side in ("left_margin", "right_margin"):
        setattr(section, side, Cm(2))
    section.top_margin = Cm(1.8)
    section.bottom_margin = Cm(1.8)


def _centered(doc: Document, text: str, size: float, bold: bool = True, after: float = 2):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(after)
    run = p.add_run(text)
    run.bold = bold
    run.font.size = Pt(size)
    return p


def _shade(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def _no_borders(table) -> None:
    _borders(table, "nil")


def _cell_text(cell, text: str, bold: bool = False, align=None, size: float = 10.5) -> None:
    cell.text = ""
    lines = str(text or "").split("\n")
    p = cell.paragraphs[0]
    for i, line in enumerate(lines):
        if i:
            p = cell.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        if align is not None:
            p.alignment = align
        run = p.add_run(line)
        run.bold = bold
        run.font.size = Pt(size)


def _set_widths(table, widths_cm: Sequence[float]) -> None:
    """Fixed column widths, written to the grid, the table and every cell."""
    table.autofit = False
    tbl = table._tbl
    tbl_pr = tbl.tblPr
    total = sum(widths_cm)
    tw = tbl_pr.find(qn("w:tblW"))
    if tw is None:
        tw = OxmlElement("w:tblW")
        tbl_pr.append(tw)
    tw.set(qn("w:type"), "dxa")
    tw.set(qn("w:w"), str(int(Cm(total).twips)))
    grid = tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), widths_cm):
        gc.set(qn("w:w"), str(int(Cm(w).twips)))
    for row in table.rows:
        for idx, w in enumerate(widths_cm):
            row.cells[idx].width = Cm(w)


def build_exam_paper_docx(
    header: Dict[str, str],
    cos: List[List[str]],
    questions: List[List[str]],
    student_text: str = "",
    faculty_text: str = "",
    include_key: bool = True,
    branding: Optional[Dict[str, Any]] = None,
) -> bytes:
    """`branding` (saas.branding.export_branding()) puts the college letterhead above the exam
    header, plus footer, page numbers, watermark and page size."""
    doc = Document()
    _set_base_style(doc)
    apply_branding(doc, branding)

    dept = (header.get("dept") or "").strip() or "Internal Assessment"
    course = (header.get("course") or "").strip() or "Course"
    unit = (header.get("unit") or "").strip()
    marks = (header.get("marks") or "").strip() or "-"
    duration = (header.get("duration") or "").strip() or "-"

    # 1. Exam header (the letterhead already names the college, so don't repeat it)
    college = ((branding or {}).get("college") or "").strip().lower()
    if not (branding and college and dept.strip().lower() == college):
        _centered(doc, dept, 14)
    _centered(doc, "Continuous Internal Assessment (CIA)", 12)
    _centered(doc, f"{course} - {unit}" if unit else course, 11.5, after=8)

    # 2. Time / Maximum Marks row
    info = doc.add_table(rows=2, cols=2)
    _no_borders(info)
    _cell_text(info.cell(0, 0), f"Time: {duration} Minutes", bold=True, size=11)
    _cell_text(info.cell(0, 1), f"Maximum Marks: {marks}", bold=True,
               align=WD_ALIGN_PARAGRAPH.RIGHT, size=11)
    _cell_text(info.cell(1, 0), "Name: ______________________________", size=11)
    _cell_text(info.cell(1, 1), "Roll No.: ______________", align=WD_ALIGN_PARAGRAPH.RIGHT, size=11)
    _set_widths(info, [8.5, 8.5])
    doc.add_paragraph().paragraph_format.space_after = Pt(0)

    # 3. Course Outcomes
    cos = [r for r in (cos or []) if r and any(str(c).strip() for c in r)]
    if cos:
        p = doc.add_paragraph()
        p.add_run("Course Outcomes").bold = True
        p.paragraph_format.space_after = Pt(0)
        doc.add_paragraph("On completion of the course, the student will be able to:")
        t = doc.add_table(rows=len(cos), cols=2)
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, row in enumerate(cos):
            _cell_text(t.cell(i, 0), row[0] if row else "", bold=True)
            _cell_text(t.cell(i, 1), row[1] if len(row) > 1 else "")
        _set_widths(t, [2, 15])
        _borders(t)
        doc.add_paragraph()

    # 4. Bloom's legend
    p = doc.add_paragraph()
    p.add_run("BL - Bloom's Taxonomy Levels").bold = True
    p.paragraph_format.space_after = Pt(0)
    legend = doc.add_paragraph()
    r = legend.add_run("(L1 - Remember, L2 - Understand, L3 - Apply, L4 - Analyse, L5 - Evaluate, L6 - Create)")
    r.font.size = Pt(9.5)

    # 5. Questions
    questions = [q for q in (questions or []) if q and len(q) >= 2]
    if questions:
        t = doc.add_table(rows=len(questions) + 1, cols=5)
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        heads = ["Q. No.", "Questions", "Marks", "BL", "CO"]
        for i, h in enumerate(heads):
            c = t.cell(0, i)
            _cell_text(c, h, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
            _shade(c, GREY)
        # Repeat header row on each page
        tr_pr = t.rows[0]._tr.get_or_add_trPr()
        rep = OxmlElement("w:tblHeader")
        rep.set(qn("w:val"), "true")
        tr_pr.append(rep)
        for r_idx, q in enumerate(questions, start=1):
            vals = (list(q) + ["-"] * 5)[:5]
            _cell_text(t.cell(r_idx, 0), vals[0], bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
            _cell_text(t.cell(r_idx, 1), vals[1])
            for c_idx in (2, 3, 4):
                _cell_text(t.cell(r_idx, c_idx), vals[c_idx], align=WD_ALIGN_PARAGRAPH.CENTER)
        _set_widths(t, [1.5, 11.6, 1.4, 1.2, 1.3])
        _borders(t)
    elif student_text.strip():
        render_markdown(doc, student_text)

    # 6. Answer key on its own page
    if include_key and faculty_text.strip():
        title = _centered(doc, "FACULTY ONLY - Answer Key & Marking Scheme", 13, after=2)
        title.paragraph_format.page_break_before = True
        _centered(doc, "(Do not share with students)", 10, bold=False, after=10)
        render_markdown(doc, faculty_text)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
