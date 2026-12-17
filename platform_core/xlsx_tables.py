"""Turn every Markdown table in an AI output into a sheet of an Excel workbook."""

import io
import re
from typing import List, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

NAVY = "1E3A5F"
THIN = Side(style="thin", color="BFC5CF")


def _clean(cell: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"\1", cell or "").replace("<br>", "\n").strip()


def _value(cell: str):
    """Numbers become real numbers so teachers can add them up in Excel."""
    txt = _clean(cell)
    plain = txt.replace(",", "").replace("₹", "").strip()
    if re.fullmatch(r"-?\d+(\.\d+)?", plain):
        f = float(plain)
        return int(f) if f.is_integer() else f
    return txt


def extract_tables(markdown: str) -> List[Tuple[str, List[List[str]]]]:
    """Return (heading just above the table, rows) for each Markdown table."""
    tables: List[Tuple[str, List[List[str]]]] = []
    heading, rows = "", []

    def flush():
        nonlocal rows
        body = [r for i, r in enumerate(rows) if not (i == 1 and all(re.fullmatch(r":?-{2,}:?", c.strip() or "-") for c in r))]
        if len(body) >= 2:
            tables.append((heading, body))
        rows = []

    for raw in (markdown or "").splitlines():
        line = raw.strip()
        if line.startswith("|") and line.endswith("|") and len(line) > 2:
            rows.append([c.strip() for c in line[1:-1].split("|")])
            continue
        if rows:
            flush()
        if line:
            heading = re.sub(r"^[#*\d.\s]+", "", line).strip("*: ")[:80] or heading
    if rows:
        flush()
    return tables


def build_tables_xlsx(markdown: str, title: str = "Faculty output") -> bytes:
    tables = extract_tables(markdown)
    if not tables:
        raise ValueError("This output has no tables to put in Excel. Use Word or PDF instead.")
    wb = Workbook()
    wb.remove(wb.active)
    used = set()
    for idx, (heading, rows) in enumerate(tables, start=1):
        name = re.sub(r"[\[\]\*\?/\\:]", "", heading)[:28].strip() or f"Table {idx}"
        base, n = name, 2
        while name.lower() in used:
            name = f"{base[:25]} {n}"
            n += 1
        used.add(name.lower())
        ws = wb.create_sheet(name)
        ws["A1"] = title
        ws["A1"].font = Font(bold=True, size=13, color=NAVY)
        ws["A2"] = heading or f"Table {idx}"
        ws["A2"].font = Font(italic=True, color="555555")
        width = max(len(r) for r in rows)
        widths = [10] * width
        for r_i, row in enumerate(rows):
            for c_i in range(width):
                raw = row[c_i] if c_i < len(row) else ""
                cell = ws.cell(row=4 + r_i, column=1 + c_i, value=_clean(raw) if r_i == 0 else _value(raw))
                cell.border = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
                cell.alignment = Alignment(wrap_text=True, vertical="top")
                if r_i == 0:
                    cell.font = Font(bold=True, color="FFFFFF")
                    cell.fill = PatternFill("solid", fgColor=NAVY)
                widths[c_i] = min(60, max(widths[c_i], len(str(_clean(raw))) + 2))
        for c_i, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(c_i)].width = w
        ws.freeze_panes = "A5"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
