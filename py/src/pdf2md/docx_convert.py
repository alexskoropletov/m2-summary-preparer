from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph


def docx_to_markdown(docx_path: Path | str) -> str:
    """Word (.docx) → Markdown: headings, paragraphs, lists, tables in document order."""
    doc = Document(str(docx_path))
    parts: list[str] = []
    list_num = 0

    for child in doc.element.body:
        if child.tag == qn("w:p"):
            p = Paragraph(child, doc)
            block, list_num = _paragraph_to_md(p, list_num)
            if block is not None:
                parts.append(block)
        elif child.tag == qn("w:tbl"):
            list_num = 0
            t = Table(child, doc)
            parts.append(_table_to_md(t))

    return "\n\n".join(parts)


def _paragraph_to_md(p: Paragraph, list_num: int) -> tuple[str | None, int]:
    text = p.text.strip()
    style_name = (p.style.name if p.style and p.style.name else "").strip()

    if not text:
        return None, list_num

    if style_name == "Title":
        return f"# {_inline_runs_md(p)}", 0

    if style_name.startswith("Heading"):
        m = re.search(r"(\d+)\s*$", style_name)
        level = int(m.group(1)) if m else 1
        level = max(1, min(level, 6))
        return f"{'#' * level} {_inline_runs_md(p)}", 0

    sl = style_name.lower()
    if "list" in sl and ("number" in sl or "ordered" in sl):
        list_num += 1
        return f"{list_num}. {_inline_runs_md(p)}", list_num

    if (
        "list" in sl
        or style_name.startswith("List")
        or "bullet" in sl
    ):
        return f"- {_inline_runs_md(p)}", 0

    return _inline_runs_md(p), 0


def _inline_runs_md(p: Paragraph) -> str:
    parts: list[str] = []
    for run in p.runs:
        t = run.text
        if not t:
            continue
        if run.bold and run.italic:
            t = f"***{t}***"
        elif run.bold:
            t = f"**{t}**"
        elif run.italic:
            t = f"*{t}*"
        parts.append(t)
    out = "".join(parts).strip()
    if out:
        return out
    return p.text.strip()


def _escape_cell(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ").strip()


def _table_to_md(table: Table) -> str:
    rows: list[list[str]] = []
    for row in table.rows:
        rows.append([_escape_cell(c.text) for c in row.cells])
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    norm = [r + [""] * (width - len(r)) for r in rows]

    def fmt_row(r: list[str]) -> str:
        return "| " + " | ".join(r) + " |"

    lines = [
        fmt_row(norm[0]),
        "|" + "|".join(" --- " for _ in range(width)) + "|",
    ]
    for r in norm[1:]:
        lines.append(fmt_row(r))
    return "\n".join(lines)
