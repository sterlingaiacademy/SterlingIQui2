"""
Generate a clean, editable Word (.docx) document from Markdown/text output.
Supports headings, bold inline runs, bullet lists, and Markdown tables.
"""

import io
import re
from typing import Any, Dict, List, Optional
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor


NAVY = RGBColor(30, 58, 95)
MUTED = RGBColor(100, 100, 110)


def table_borders(table, val: str = "single") -> None:
    """Write borders onto the table itself so every viewer (Word, Pages, Docs) draws them."""
    tbl_pr = table._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(old)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), val)
        if val != "nil":
            el.set(qn("w:sz"), "6")
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), "404040")
        borders.append(el)
    # Schema order matters to Word: tblBorders goes before shd/tblLayout/tblCellMar/tblLook.
    tbl_pr.insert_element_before(
        borders, "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook", "w:tblCaption", "w:tblDescription"
    )


# ---------------------------------------------------------------- letterhead & page setup

PAGE_SIZES = {"A4": (Cm(21), Cm(29.7)), "Letter": (Inches(8.5), Inches(11))}
WATERMARK_GREY = RGBColor(0xB8, 0xBC, 0xC4)


def _rgb(hex_color: str, default: RGBColor = NAVY) -> RGBColor:
    h = str(hex_color or "").lstrip("#")
    if re.fullmatch(r"[0-9a-fA-F]{6}", h):
        return RGBColor.from_string(h.upper())
    return default


def _image_size_cm(png: bytes, max_w: float, max_h: float):
    """Fit the logo in a box, keeping its shape. Returns (width, height) in cm or None if unreadable."""
    try:
        from PIL import Image
        with Image.open(io.BytesIO(png)) as img:
            w, h = img.size
    except Exception:
        return None
    if not w or not h:
        return None
    scale = min(max_w / w, max_h / h)
    return w * scale, h * scale


def _bottom_rule(paragraph, hex_color: str, size_eighths: int = 12) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size_eighths))
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), hex_color.lstrip("#").upper())
    bdr.append(bottom)
    # Schema order matters to Word: pBdr comes before shd/tabs/spacing/ind/jc/rPr.
    p_pr.insert_element_before(
        bdr, "w:shd", "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap", "w:overflowPunct",
        "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi", "w:adjustRightInd", "w:snapToGrid",
        "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap", "w:jc",
        "w:textDirection", "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl", "w:divId",
        "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange",
    )


def _add_field(paragraph, instr: str, size: float, color: RGBColor) -> None:
    """A Word field (PAGE, NUMPAGES) that Word fills in when the file opens."""
    def run_with(el):
        run = paragraph.add_run()
        run.font.size = Pt(size)
        run.font.color.rgb = color
        run._r.append(el)

    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    run_with(begin)
    text = OxmlElement("w:instrText")
    text.set(qn("xml:space"), "preserve")
    text.text = f" {instr} "
    run_with(text)
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    run_with(sep)
    shown = paragraph.add_run("1")
    shown.font.size = Pt(size)
    shown.font.color.rgb = color
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run_with(end)


def _letterhead(header, branding: Dict[str, Any], usable_cm: float, show_name: bool = True) -> None:
    """Logo + college name + letterhead line (+ watermark) and a coloured rule, in a borderless table."""
    color = branding.get("color") or "#1F4E9A"
    logo = branding.get("logo_png")
    watermark = (branding.get("watermark") or "").strip()
    logo_size = _image_size_cm(logo, 3.6, 1.5) if logo else None

    cols = []
    if logo_size:
        cols.append(("logo", logo_size[0] + 0.4))
    wm_w = 4.2 if watermark else 0
    cols.append(("text", max(4.0, usable_cm - sum(w for _, w in cols) - wm_w)))
    if watermark:
        cols.append(("wm", wm_w))

    first = header.paragraphs[0]
    table = header.add_table(1, len(cols), Cm(usable_cm))
    table_borders(table, "nil")
    table.autofit = False
    for grid_col, (_, width) in zip(table._tbl.tblGrid.findall(qn("w:gridCol")), cols):
        grid_col.set(qn("w:w"), str(int(Cm(width).twips)))
    for idx, (kind, width) in enumerate(cols):
        cell = table.cell(0, idx)
        cell.width = Cm(width)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        if kind == "logo":
            p.add_run().add_picture(io.BytesIO(logo), width=Cm(logo_size[0]), height=Cm(logo_size[1]))
        elif kind == "text":
            if show_name:
                r = p.add_run(branding.get("college") or "")
                r.bold = True
                r.font.size = Pt(14)
                r.font.color.rgb = _rgb(color)
            line = (branding.get("letterhead_line") or "").strip()
            if line:
                lp = cell.add_paragraph() if show_name else p
                lp.paragraph_format.space_after = Pt(0)
                lr = lp.add_run(line)
                lr.font.size = Pt(9)
                lr.font.color.rgb = MUTED
        else:
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            r = p.add_run(watermark)
            r.bold = True
            r.font.size = Pt(13)
            r.font.color.rgb = WATERMARK_GREY
    # Move the table above the header's empty first paragraph, which then carries the rule.
    first._p.addprevious(table._tbl)
    first.paragraph_format.space_after = Pt(0)
    _bottom_rule(first, color)


def _watermark_only(header, watermark: str) -> None:
    p = header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = p.add_run(watermark)
    r.bold = True
    r.font.size = Pt(11)
    r.font.color.rgb = WATERMARK_GREY


def _footer(footer, branding: Dict[str, Any], usable_cm: float) -> None:
    p = footer.paragraphs[0]
    p.paragraph_format.tab_stops.add_tab_stop(Cm(usable_cm), WD_TAB_ALIGNMENT.RIGHT)
    text = (branding.get("footer_text") or "").strip()
    if text:
        r = p.add_run(text)
        r.font.size = Pt(8.5)
        r.font.color.rgb = MUTED
    if branding.get("show_page_numbers"):
        r = p.add_run("\tPage ")
        r.font.size = Pt(8.5)
        r.font.color.rgb = MUTED
        _add_field(p, "PAGE", 8.5, MUTED)
        r = p.add_run(" of ")
        r.font.size = Pt(8.5)
        r.font.color.rgb = MUTED
        _add_field(p, "NUMPAGES", 8.5, MUTED)


def apply_branding(doc: Document, branding: Optional[Dict[str, Any]], show_name: bool = True) -> None:
    """College letterhead on the first page, footer text / page numbers and the watermark on every
    page, and the teacher's page size. `branding` is saas.branding.export_branding(); None = no-op."""
    if not branding:
        return
    width, height = PAGE_SIZES.get(branding.get("page_size") or "A4", PAGE_SIZES["A4"])
    watermark = (branding.get("watermark") or "").strip()
    for section in doc.sections:
        section.page_width, section.page_height = width, height
        usable_cm = (section.page_width - section.left_margin - section.right_margin) / 360000
        section.different_first_page_header_footer = True
        _letterhead(section.first_page_header, branding, usable_cm, show_name=show_name)
        if watermark:
            _watermark_only(section.header, watermark)
        if (branding.get("footer_text") or "").strip() or branding.get("show_page_numbers"):
            _footer(section.first_page_footer, branding, usable_cm)
            _footer(section.footer, branding, usable_cm)


def _add_formatted_runs(paragraph, text: str) -> None:
    """Render **bold** segments cleanly inside a Word paragraph."""
    parts = re.split(r"(\*\*[^*]+\*\*)", text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        else:
            paragraph.add_run(part)


def _flush_table(doc: Document, table_rows: List[List[str]]) -> None:
    if len(table_rows) < 2:
        for r in table_rows:
            doc.add_paragraph(" | ".join(r))
        return

    filtered = [
        r for idx, r in enumerate(table_rows)
        if not (idx == 1 and all(re.match(r"^:?-+:?$", c) for c in r))
    ]
    if not filtered:
        return

    cols = max(len(r) for r in filtered)
    table = doc.add_table(rows=len(filtered), cols=cols)
    table.style = "Table Grid"
    table_borders(table)
    for r_idx, row_cells in enumerate(filtered):
        for c_idx in range(cols):
            val = row_cells[c_idx] if c_idx < len(row_cells) else ""
            cell = table.cell(r_idx, c_idx)
            p = cell.paragraphs[0]
            _add_formatted_runs(p, val)
            if r_idx == 0:
                for run in p.runs:
                    run.bold = True
    doc.add_paragraph("")


def render_markdown(doc: Document, content: str) -> None:
    """Add Markdown-ish text (headings, bullets, tables, **bold**) to a document."""
    table_buf: List[List[str]] = []

    for raw in (content or "").splitlines():
        line = raw.strip()
        if line.startswith("```"):
            continue
        if line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line[1:-1].split("|")]
            table_buf.append(cells)
            continue

        if table_buf:
            _flush_table(doc, table_buf)
            table_buf = []

        if not line or re.match(r"^[-_*]{3,}$", line):
            continue

        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        if heading:
            level = min(len(heading.group(1)), 3)
            doc.add_heading(heading.group(2).strip().strip("*"), level=level)
        elif re.match(r"^[-*•]\s+", line):
            p = doc.add_paragraph(style="List Bullet")
            _add_formatted_runs(p, re.sub(r"^[-*•]\s+", "", line))
        else:
            p = doc.add_paragraph()
            _add_formatted_runs(p, line)

    if table_buf:
        _flush_table(doc, table_buf)


def build_docx_bytes(
    content: str,
    title: str = "Sterling AI Faculty Output",
    subtitle: str = "STERLING IQ",
    branding: Optional[Dict[str, Any]] = None,
) -> bytes:
    """Create a formatted .docx byte stream. `branding` (export_branding()) adds the college
    letterhead, footer, page numbers, watermark and page size."""
    doc = Document()
    apply_branding(doc, branding)

    h = doc.add_heading(title, level=1)
    for run in h.runs:
        run.font.color.rgb = _rgb(branding.get("color")) if branding else NAVY

    if subtitle:
        sub_p = doc.add_paragraph()
        sub_run = sub_p.add_run(subtitle)
        sub_run.font.size = Pt(10)
        sub_run.font.color.rgb = MUTED

    render_markdown(doc, content)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.getvalue()
