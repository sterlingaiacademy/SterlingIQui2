"""Class marks register: read marking reports and build an Excel workbook.

The answer-sheet evaluator writes a report per student (header with totals, a
question-by-question table, a Teacher Review Needed list and Student Feedback).
This module pulls the numbers out of those reports and lays them out as a
register a teacher can file or upload to the college portal.
"""

from __future__ import annotations

import io
import re
from typing import Any, Dict, List, Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

NAVY = "1E3A5F"
GOLD_SOFT = "F6EBD3"
CHECK_FILL = "FBE3DF"

_NUM = r"([0-9]+(?:\.[0-9]+)?)"
_TOTAL_RES = [
    re.compile(r"Total Marks Awarded\s*[:\-]?\s*\**\s*" + _NUM + r"\s*\**\s*/\s*(?:Max(?:imum)? Marks\s*[:\-]?\s*)?\**\s*" + _NUM, re.I),
    re.compile(r"Marks Verification\s*:?\**\s*(?:[^=\n]*=\s*)?" + _NUM + r"\s*/\s*" + _NUM, re.I),
]
_PCT_RE = re.compile(r"Percentage\s*[:\-]?\s*\**\s*" + _NUM + r"\s*%", re.I)
_REVIEW_HEAD_RE = re.compile(r"Teacher Review Needed", re.I)
_FEEDBACK_HEAD_RE = re.compile(r"^\W*Student Feedback\W*$", re.I)
_HEADING_RE = re.compile(r"^\s*(\*\*[^*]+\*\*|#{1,6}\s+\S)")
_NONE_RE = re.compile(r"^\W*none\W*$", re.I)


def _to_num(value: str) -> Optional[float]:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return int(num) if num.is_integer() else num


def _table_rows(report: str) -> List[List[str]]:
    rows = []
    for line in report.splitlines():
        line = line.strip()
        if line.startswith("|") and line.endswith("|"):
            rows.append([c.strip().strip("*").strip() for c in line[1:-1].split("|")])
    return rows


def parse_questions(report: str) -> List[Dict[str, Any]]:
    """Question rows from the first table whose header has a question and an awarded column."""
    rows = _table_rows(report)
    out: List[Dict[str, Any]] = []
    header = None
    for cells in rows:
        low = [c.lower() for c in cells]
        if header is None:
            q_idx = next((i for i, c in enumerate(low) if c.startswith("q")), None)
            a_idx = next((i for i, c in enumerate(low) if "award" in c or c in {"marks", "score"}), None)
            m_idx = next((i for i, c in enumerate(low) if "max" in c), None)
            if q_idx is not None and a_idx is not None:
                header = (q_idx, a_idx, m_idx)
            continue
        if all(re.fullmatch(r":?-{2,}:?", c or "-") for c in cells):
            continue
        q_idx, a_idx, m_idx = header
        if len(cells) <= max(q_idx, a_idx):
            continue
        label = cells[q_idx]
        if not label or label.lower().startswith("total"):
            continue
        awarded = re.search(_NUM, cells[a_idx])
        max_marks = re.search(_NUM, cells[m_idx]) if m_idx is not None and m_idx < len(cells) else None
        label = re.sub(r"^q\.?\s*(?:no\.?)?\s*", "", label, flags=re.I).strip() or label
        out.append({
            "q": f"Q{label}",
            "awarded": _to_num(awarded.group(1)) if awarded else None,
            "max": _to_num(max_marks.group(1)) if max_marks else None,
            "check": "CHECK" in cells[a_idx].upper(),
        })
    return out


def _section(report: str, head_re: re.Pattern) -> List[str]:
    lines = report.splitlines()
    for i, line in enumerate(lines):
        if head_re.search(line):
            body = []
            # Text after the heading on the same line ("**Teacher Review Needed**: None.")
            tail = re.sub(r".*?" + head_re.pattern + r"[^:]*:?", "", line, count=1, flags=re.I).strip(" *:`()")
            if tail:
                body.append(tail)
            for nxt in lines[i + 1:]:
                if _HEADING_RE.match(nxt) and not nxt.strip().startswith("**Note"):
                    break
                body.append(nxt)
            return body
    return []


def review_items(report: str) -> List[str]:
    """The flagged items under Teacher Review Needed, without 'None'."""
    items = []
    for line in _section(report, _REVIEW_HEAD_RE):
        text = line.strip()
        if not text.startswith(("-", "*", "•")):
            continue
        text = text.lstrip("-*• ").strip()
        if text and not _NONE_RE.match(text):
            items.append(text)
    return items


def student_feedback(report: str) -> str:
    lines = report.splitlines()
    for i, line in enumerate(lines):
        if _FEEDBACK_HEAD_RE.match(line.strip()):
            return "\n".join(l.replace("**", "") for l in lines[i + 1:]).strip()
    return ""


def parse_report(report: str) -> Dict[str, Any]:
    report = report or ""
    awarded = total = None
    for rx in _TOTAL_RES:
        m = rx.search(report)
        if m:
            awarded, total = _to_num(m.group(1)), _to_num(m.group(2))
            break
    pct_match = _PCT_RE.search(report)
    pct = _to_num(pct_match.group(1)) if pct_match else None
    if pct is None and awarded is not None and total:
        pct = round(awarded * 100 / total, 1)
    return {
        "awarded": awarded,
        "total": total,
        "percentage": pct,
        "questions": parse_questions(report),
        "review": review_items(report),
        "feedback": student_feedback(report),
    }


def _plain(report: str) -> str:
    text = report.replace("**", "").replace("`", "")
    return text[:32000]  # Excel's per-cell limit is 32,767 characters


def build_register_xlsx(meta: Dict[str, Any], students: List[Dict[str, Any]]) -> bytes:
    """meta: subject, max_marks, mode, title. students: [{name, report, status}]."""
    parsed = []
    for s in students:
        info = parse_report(s.get("report") or "")
        parsed.append({**s, **info})

    # Question columns in first-seen order across the class.
    q_cols: List[str] = []
    q_max: Dict[str, Any] = {}
    for p in parsed:
        for q in p["questions"]:
            if q["q"] not in q_cols:
                q_cols.append(q["q"])
            if q["max"] is not None:
                q_max.setdefault(q["q"], q["max"])

    wb = Workbook()
    ws = wb.active
    ws.title = "Marks Register"

    thin = Side(style="thin", color="D4D4D4")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    head_font = Font(bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", fgColor=NAVY)
    check_fill = PatternFill("solid", fgColor=CHECK_FILL)
    wrap_top = Alignment(wrap_text=True, vertical="top")

    subject = (meta.get("subject") or "").strip() or "Class"
    max_marks = meta.get("max_marks")
    ws["A1"] = f"{subject} — Marks Register"
    ws["A1"].font = Font(bold=True, size=14, color=NAVY)
    details = [f"Grading mode: {meta.get('mode') or 'Balanced'}"]
    if max_marks:
        details.append(f"Maximum marks: {max_marks}")
    details.append("Rows marked in red have items for the teacher to check before marks are final.")
    ws["A2"] = " · ".join(details)
    ws["A2"].font = Font(italic=True, color="666666")

    headers = ["S.No", "Student"]
    headers += [f"{q} (/{q_max[q]})" if q in q_max else q for q in q_cols]
    headers += ["Total", "Max", "%", "Items to check", "What to check", "Status"]
    header_row = 4
    for col, text in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col, value=text)
        cell.font = head_font
        cell.fill = head_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    total_col = 3 + len(q_cols)
    first = header_row + 1
    for i, p in enumerate(parsed):
        r = first + i
        q_map = {q["q"]: q for q in p["questions"]}
        values: List[Any] = [i + 1, p.get("name") or f"Student {i + 1}"]
        values += [q_map[q]["awarded"] if q in q_map else None for q in q_cols]
        status = p.get("status") or ("Marked" if p.get("report") else "Not marked")
        if p.get("report") and p["review"]:
            status = "Check before final"
        values += [
            p["awarded"],
            p["total"] if p["total"] is not None else max_marks,
            None,  # % formula below
            len(p["review"]),
            "\n".join(p["review"]),
            status,
        ]
        for col, value in enumerate(values, start=1):
            cell = ws.cell(row=r, column=col, value=value)
            cell.border = border
            cell.alignment = wrap_top
        tc, mc = get_column_letter(total_col), get_column_letter(total_col + 1)
        pct_cell = ws.cell(row=r, column=total_col + 2, value=f'=IF(AND(ISNUMBER({tc}{r}),N({mc}{r})>0),{tc}{r}/{mc}{r},"")')
        pct_cell.number_format = "0.0%"
        pct_cell.border = border
        if p["review"]:
            for col in range(1, len(headers) + 1):
                ws.cell(row=r, column=col).fill = check_fill

    last = first + len(parsed) - 1
    if parsed:
        summary_row = last + 2
        tc = get_column_letter(total_col)
        pc = get_column_letter(total_col + 2)
        rows = [
            ("Class average", f"=IFERROR(AVERAGE({tc}{first}:{tc}{last}),\"\")", f"=IFERROR(AVERAGE({pc}{first}:{pc}{last}),\"\")"),
            ("Highest", f"=IFERROR(MAX({tc}{first}:{tc}{last}),\"\")", f"=IFERROR(MAX({pc}{first}:{pc}{last}),\"\")"),
            ("Lowest", f"=IFERROR(MIN({tc}{first}:{tc}{last}),\"\")", f"=IFERROR(MIN({pc}{first}:{pc}{last}),\"\")"),
            ("Students marked", f"=COUNT({tc}{first}:{tc}{last})", None),
        ]
        for j, (label, total_f, pct_f) in enumerate(rows):
            r = summary_row + j
            ws.cell(row=r, column=2, value=label).font = Font(bold=True)
            ws.cell(row=r, column=total_col, value=total_f).number_format = "0.0" if j < 3 else "0"
            if pct_f:
                ws.cell(row=r, column=total_col + 2, value=pct_f).number_format = "0.0%"
            for col in range(2, total_col + 3):
                ws.cell(row=r, column=col).fill = PatternFill("solid", fgColor=GOLD_SOFT)

    widths = [6, 26] + [10] * len(q_cols) + [9, 8, 9, 10, 48, 18]
    for col, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col)].width = width
    ws.row_dimensions[header_row].height = 32
    ws.freeze_panes = ws.cell(row=first, column=3)

    # Sheet 2: feedback to share with students.
    fb = wb.create_sheet("Student Feedback")
    for col, text in enumerate(["Student", "Marks", "Feedback"], start=1):
        cell = fb.cell(row=1, column=col, value=text)
        cell.font = head_font
        cell.fill = head_fill
    for i, p in enumerate(parsed, start=2):
        marks = f"{p['awarded']} / {p['total']}" if p["awarded"] is not None else ""
        for col, value in enumerate([p.get("name"), marks, p["feedback"]], start=1):
            fb.cell(row=i, column=col, value=value).alignment = wrap_top
    fb.column_dimensions["A"].width = 26
    fb.column_dimensions["B"].width = 12
    fb.column_dimensions["C"].width = 90
    fb.freeze_panes = "A2"

    # Sheet 3: the full reports, for the record.
    full = wb.create_sheet("Full Reports")
    for col, text in enumerate(["Student", "Full marking report"], start=1):
        cell = full.cell(row=1, column=col, value=text)
        cell.font = head_font
        cell.fill = head_fill
    for i, p in enumerate(parsed, start=2):
        full.cell(row=i, column=1, value=p.get("name")).alignment = wrap_top
        full.cell(row=i, column=2, value=_plain(p.get("report") or "")).alignment = wrap_top
    full.column_dimensions["A"].width = 26
    full.column_dimensions["B"].width = 120
    full.freeze_panes = "A2"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
