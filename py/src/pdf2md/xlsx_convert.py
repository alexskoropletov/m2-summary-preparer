from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook


def xlsx_to_markdown(xlsx_path: Path | str) -> str:
    """Excel (.xlsx / .xlsm) → Markdown: one ## sheet heading + GitHub-flavored table per sheet."""
    path = str(xlsx_path)
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        parts: list[str] = []
        for sheet in wb.worksheets:
            parts.append(f"## {sheet.title}")
            rows: list[list[str]] = []
            for row in sheet.iter_rows(values_only=True):
                line = [
                    "" if v is None else str(v).replace("\n", " ").strip()
                    for v in row
                ]
                if any(c for c in line):
                    rows.append(line)
            if rows:
                parts.append(_sheet_rows_to_md(rows))
        return "\n\n".join(parts)
    finally:
        wb.close()


def _sheet_rows_to_md(rows: list[list[str]]) -> str:
    width = max(len(r) for r in rows)
    norm = [r + [""] * (width - len(r)) for r in rows]

    def esc(c: str) -> str:
        return c.replace("|", "\\|")

    def fmt_row(r: list[str]) -> str:
        return "| " + " | ".join(esc(x) for x in r) + " |"

    out = [
        fmt_row(norm[0]),
        "|" + "|".join(" --- " for _ in range(width)) + "|",
    ]
    for r in norm[1:]:
        out.append(fmt_row(r))
    return "\n".join(out)
