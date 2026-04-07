from __future__ import annotations

from pathlib import Path

from pdf2md.convert import Engine, resolve_pdf_engine
from pdf2md.dispatch import to_markdown
from pdf2md.gpu_mem import release_gpu_memory
from pdf2md.ollama_txt import (
    summarize_authors_books,
    summarize_folder_md,
    txt_to_insights_md,
)

_CONVERT_EXT = frozenset({".pdf", ".docx", ".xlsx", ".xlsm"})
_LECTURE_SUMMARY_FILE = "лекция_итог.md"
_BOOKS_SUMMARY_FILE = "книги.md"


def _should_skip(rel: Path) -> bool:
    return any(part.startswith(".") for part in rel.parts)


def process_directory(
    root: Path,
    result_dir: Path,
    *,
    page_headers: bool = True,
    engine: Engine = "auto",
    marker_options: dict | None = None,
    ollama_base: str = "http://127.0.0.1:11434",
    ollama_model: str = "qwen3:8b",
    max_md_context_chars: int = 120_000,
    ollama_language: str = "ru",
) -> None:
    """
    Фаза A: конвертация PDF/DOCX/XLSX в ``result_dir`` с сохранением относительных путей.
    Фаза B: для каждого ``.txt`` — запрос Ollama, выход ``из_чата_N.md`` в соответствующей папке.

    Для PDF+Marker один общий ``create_model_dict()`` используется на всю папку; между PDF
    вызывается освобождение CUDA-кэша, чтобы не копить память от промежуточных тензоров.
    """
    root = root.resolve()
    result_dir = result_dir.resolve()
    if not root.is_dir():
        raise ValueError(f"Not a directory: {root}")

    all_files: list[Path] = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if _should_skip(rel):
            continue
        all_files.append(p)

    convert_files = sorted(
        f for f in all_files if f.suffix.lower() in _CONVERT_EXT
    )
    txt_files = sorted(f for f in all_files if f.suffix.lower() == ".txt")

    use_marker = resolve_pdf_engine(engine) == "marker"
    marker_artifacts = None

    try:
        for src in convert_files:
            rel = src.relative_to(root)
            dest_dir = result_dir / rel.parent
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest_md = dest_dir / f"{src.stem}.md"
            if (
                use_marker
                and src.suffix.lower() == ".pdf"
                and marker_artifacts is None
            ):
                from marker.models import create_model_dict

                marker_artifacts = create_model_dict()
            md = to_markdown(
                src,
                page_headers=page_headers,
                engine=engine,
                marker_options=marker_options,
                marker_artifact_dict=marker_artifacts,
            )
            dest_md.write_text(md, encoding="utf-8")
            if use_marker and src.suffix.lower() == ".pdf":
                release_gpu_memory()
    finally:
        if marker_artifacts is not None:
            del marker_artifacts
        if use_marker:
            release_gpu_memory()

    counters: dict[Path, int] = {}
    for src in txt_files:
        rel = src.relative_to(root)
        dest_dir = (result_dir / rel.parent).resolve()
        dest_dir.mkdir(parents=True, exist_ok=True)
        counters[dest_dir] = counters.get(dest_dir, 0) + 1
        n = counters[dest_dir]
        out_md = dest_dir / f"из_чата_{n}.md"
        text = txt_to_insights_md(
            src,
            dest_dir,
            base_url=ollama_base,
            model=ollama_model,
            max_md_context_chars=max_md_context_chars,
            language=ollama_language,
        )
        out_md.write_text(text, encoding="utf-8")

    # Phase C: one final lecture summary per folder based on all generated .md.
    summary_dirs = sorted({p.parent for p in result_dir.rglob("*.md") if p.is_file()})
    for folder in summary_dirs:
        summary = summarize_folder_md(
            folder,
            base_url=ollama_base,
            model=ollama_model,
            language=ollama_language,
            max_md_context_chars=max_md_context_chars,
            output_name=_LECTURE_SUMMARY_FILE,
        )
        if summary.strip():
            (folder / _LECTURE_SUMMARY_FILE).write_text(summary, encoding="utf-8")

    # Phase D: one global authors/books file from all lecture summaries.
    books_summary = summarize_authors_books(
        result_dir,
        base_url=ollama_base,
        model=ollama_model,
        language=ollama_language,
        max_total_chars=max_md_context_chars,
        lecture_summary_name=_LECTURE_SUMMARY_FILE,
    )
    if books_summary.strip():
        (result_dir / _BOOKS_SUMMARY_FILE).write_text(books_summary, encoding="utf-8")
