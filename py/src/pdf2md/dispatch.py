from __future__ import annotations

from pathlib import Path
from typing import Any

from pdf2md.convert import Engine, pdf_to_markdown
from pdf2md.docx_convert import docx_to_markdown
from pdf2md.xlsx_convert import xlsx_to_markdown


def to_markdown(
    path: Path | str,
    *,
    page_headers: bool = True,
    engine: Engine = "auto",
    marker_options: dict | None = None,
    marker_artifact_dict: dict[str, Any] | None = None,
) -> str:
    """Convert PDF, DOCX, or XLSX to Markdown (dispatch by extension)."""
    p = Path(path)
    suf = p.suffix.lower()
    if suf == ".pdf":
        return pdf_to_markdown(
            p,
            page_headers=page_headers,
            engine=engine,
            marker_options=marker_options,
            marker_artifact_dict=marker_artifact_dict,
        )
    if suf == ".docx":
        return docx_to_markdown(p)
    if suf in (".xlsx", ".xlsm"):
        return xlsx_to_markdown(p)
    raise ValueError(
        f"Unsupported format {suf!r}: use .pdf, .docx, .xlsx, or .xlsm"
    )
