from __future__ import annotations

import importlib.util
from collections import Counter
from pathlib import Path
from typing import Any, Literal

import fitz

Engine = Literal["auto", "pymupdf", "marker"]


def resolve_pdf_engine(engine: Engine) -> Literal["pymupdf", "marker"]:
    """Which backend will be used for PDF with this *engine* setting."""
    return _resolve_engine(engine)


def pdf_to_markdown(
    pdf_path: Path | str,
    *,
    page_headers: bool = True,
    engine: Engine = "auto",
    marker_options: dict | None = None,
    marker_artifact_dict: dict[str, Any] | None = None,
) -> str:
    """Convert *pdf_path* to Markdown.

    * **auto** — Marker if ``marker-pdf`` is installed, otherwise PyMuPDF.
    * **marker** — full Marker pipeline (tables, OCR, layout); requires ``pip install pdf2md[marker]``.
    * **pymupdf** — lightweight text extract with heading heuristics (no torch).
    """
    path = Path(pdf_path)
    resolved = _resolve_engine(engine)
    if resolved == "marker":
        try:
            from pdf2md.marker_convert import run_marker
        except ImportError as err:
            raise ImportError(
                "Marker is not installed. Run: pip install 'pdf2md[marker]'"
            ) from err
        return run_marker(
            path,
            marker_options,
            artifact_dict=marker_artifact_dict,
        )
    return _pdf_to_markdown_pymupdf(path, page_headers=page_headers)


def _resolve_engine(engine: Engine) -> Literal["pymupdf", "marker"]:
    if engine == "pymupdf":
        return "pymupdf"
    if engine == "marker":
        if not _marker_available():
            raise ImportError(
                "Marker is not installed. Run: pip install 'pdf2md[marker]'"
            )
        return "marker"
    if _marker_available():
        return "marker"
    return "pymupdf"


def _marker_available() -> bool:
    return importlib.util.find_spec("marker") is not None


def _pdf_to_markdown_pymupdf(pdf_path: Path, *, page_headers: bool) -> str:
    doc = fitz.open(pdf_path)
    try:
        parts: list[str] = []
        for i in range(len(doc)):
            page = doc.load_page(i)
            body = _page_to_markdown(page).strip()
            if not body:
                continue
            if page_headers:
                parts.append(f"## Page {i + 1}\n\n{body}")
            else:
                parts.append(body)
        return "\n\n---\n\n".join(parts)
    finally:
        doc.close()


def _page_to_markdown(page: fitz.Page) -> str:
    text = _from_text_dict(page)
    if text.strip():
        return text
    return _from_blocks(page)


def _from_text_dict(page: fitz.Page) -> str:
    d = page.get_text("dict")
    sizes: list[float] = []
    for block in d.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                sizes.append(float(span.get("size", 11.0)))

    body_size = _typical_font_size(sizes)

    paragraphs: list[str] = []
    for block in d.get("blocks", []):
        if block.get("type") != 0:
            continue
        lines_out: list[str] = []
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            chunk = "".join(s.get("text", "") for s in spans).strip()
            if not chunk:
                continue
            max_sz = max(float(s.get("size", body_size)) for s in spans)
            if max_sz >= body_size * 1.35:
                lines_out.append(f"## {chunk}")
            elif max_sz >= body_size * 1.2:
                lines_out.append(f"### {chunk}")
            else:
                lines_out.append(chunk)
        if lines_out:
            paragraphs.append("\n".join(lines_out))
    return "\n\n".join(paragraphs)


def _from_blocks(page: fitz.Page) -> str:
    blocks = page.get_text("blocks")
    if not blocks:
        return page.get_text("text")

    text_blocks = [b for b in blocks if len(b) >= 7 and b[6] == 0]
    text_blocks.sort(key=lambda b: (round(b[1], 1), round(b[0], 1)))
    return "\n\n".join(str(b[4]).strip() for b in text_blocks if str(b[4]).strip())


def _typical_font_size(sizes: list[float]) -> float:
    if not sizes:
        return 11.0
    rounded = [round(s, 2) for s in sizes]
    counts = Counter(rounded)
    top = max(counts.values())
    candidates = [s for s, c in counts.items() if c == top]
    return min(candidates)
