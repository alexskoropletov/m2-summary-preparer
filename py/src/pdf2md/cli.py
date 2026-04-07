from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import cast

import typer

from pdf2md.batch import process_directory
from pdf2md.convert import Engine
from pdf2md.dispatch import to_markdown

_ALLOWED_FILE = frozenset({".pdf", ".docx", ".xlsx", ".xlsm"})

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Convert PDF, DOCX, XLSX to Markdown; batch folders into --result; .txt via Ollama.",
)


def _marker_kwargs(
    use_llm: bool,
    force_ocr: bool,
    paginate_output: bool,
    page_range: str | None,
    config_json: Path | None,
    disable_image_extraction: bool,
    debug: bool,
) -> dict:
    d: dict = {}
    if use_llm:
        d["use_llm"] = True
    if force_ocr:
        d["force_ocr"] = True
    if paginate_output:
        d["paginate_output"] = True
    if page_range:
        d["page_range"] = page_range
    if config_json is not None:
        d["config_json"] = str(config_json)
    if disable_image_extraction:
        d["disable_image_extraction"] = True
    if debug:
        d["debug"] = True
    return d


def _check_file_suffix(path: Path) -> Path:
    suf = path.suffix.lower()
    if suf not in _ALLOWED_FILE:
        typer.echo(
            f"Unsupported extension {suf!r}; expected one of: {', '.join(sorted(_ALLOWED_FILE))}",
            err=True,
        )
        raise typer.Exit(code=1)
    return path


def _default_ollama_url() -> str:
    return os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").strip() or "http://127.0.0.1:11434"


@app.command()
def main(
    input_path: Path = typer.Argument(
        ...,
        exists=True,
        help="File (.pdf, .docx, .xlsx, .xlsm) or directory (recursive).",
    ),
    output: Path | None = typer.Option(
        None,
        "--output",
        "-o",
        help="Single-file mode: output .md path (default: next to input).",
    ),
    result: Path = typer.Option(
        Path("result"),
        "--result",
        "-r",
        help="Directory mode: mirror tree under this folder (default: ./result).",
    ),
    stdout: bool = typer.Option(
        False,
        "--stdout",
        help="Single-file only: print Markdown to stdout.",
    ),
    engine: str = typer.Option(
        "pymupdf",
        "--engine",
        "-e",
        help="PDF only: auto | marker | pymupdf.",
    ),
    no_page_headers: bool = typer.Option(
        False,
        "--no-page-headers",
        help="PDF + PyMuPDF only: do not add '## Page N' before each page.",
    ),
    use_llm: bool = typer.Option(
        False,
        "--use-llm",
        help="PDF + Marker: enable LLM refinement (configure Gemini/Ollama per Marker docs).",
    ),
    force_ocr: bool = typer.Option(
        False,
        "--force-ocr",
        help="PDF + Marker: run OCR on all pages.",
    ),
    paginate_output: bool = typer.Option(
        False,
        "--paginate-output",
        help="PDF + Marker: separate pages with horizontal rules in the Markdown.",
    ),
    page_range: str | None = typer.Option(
        None,
        "--page-range",
        help='PDF + Marker: pages to convert, e.g. "0,5-10,20" (0-based).',
    ),
    config_json: Path | None = typer.Option(
        None,
        "--config-json",
        exists=True,
        dir_okay=False,
        readable=True,
        help="PDF + Marker: extra settings JSON (see marker_single --help).",
    ),
    disable_image_extraction: bool = typer.Option(
        False,
        "--disable-image-extraction",
        help="PDF + Marker: do not extract embedded images.",
    ),
    debug: bool = typer.Option(
        False,
        "--debug",
        "-d",
        help="PDF + Marker: write debug images/JSON to the configured output dir.",
    ),
    ollama_url: str = typer.Option(
        "",
        "--ollama-url",
        help="Ollama API base URL (default: env OLLAMA_HOST or http://127.0.0.1:11434).",
    ),
    ollama_model: str = typer.Option(
        "qwen3:8b",
        "--ollama-model",
        help="Ollama model for .txt files in directory mode.",
    ),
    md_context_chars: int = typer.Option(
        120_000,
        "--md-context-chars",
        help="Max total characters from .md files passed into the Ollama prompt (per .txt).",
    ),
    ollama_language: str = typer.Option(
        "ru",
        "--ollama-language",
        help="Language for .txt insights output in directory mode: ru or en.",
    ),
) -> None:
    eng = engine.strip().lower()
    if eng not in ("auto", "marker", "pymupdf"):
        typer.echo(f"Unknown engine: {engine!r}", err=True)
        raise typer.Exit(code=1)

    ollama_base = ollama_url.strip() if ollama_url.strip() else _default_ollama_url()

    mk = _marker_kwargs(
        use_llm,
        force_ocr,
        paginate_output,
        page_range,
        config_json,
        disable_image_extraction,
        debug,
    )

    if input_path.is_dir():
        if stdout:
            typer.echo("--stdout is not supported for directory input.", err=True)
            raise typer.Exit(code=1)
        if output is not None:
            typer.echo("Use --result for directory mode, not --output.", err=True)
            raise typer.Exit(code=1)
        try:
            process_directory(
                input_path,
                result,
                page_headers=not no_page_headers,
                engine=cast(Engine, eng),
                marker_options=mk or None,
                ollama_base=ollama_base,
                ollama_model=ollama_model.strip() or "qwen3:8b",
                max_md_context_chars=md_context_chars,
                ollama_language=ollama_language,
            )
        except ValueError as err:
            typer.echo(str(err), err=True)
            raise typer.Exit(code=1) from err
        except Exception as err:
            typer.echo(f"Batch failed: {err}", err=True)
            raise typer.Exit(code=1) from err
        typer.echo(f"Done. Output under {result.resolve()}")
        return

    if not input_path.is_file():
        typer.echo(f"Not a file or directory: {input_path}", err=True)
        raise typer.Exit(code=1)

    path = _check_file_suffix(input_path)
    try:
        md = to_markdown(
            path,
            page_headers=not no_page_headers,
            engine=cast(Engine, eng),
            marker_options=mk or None,
        )
    except ValueError as err:
        typer.echo(str(err), err=True)
        raise typer.Exit(code=1) from err
    if stdout:
        sys.stdout.write(md)
        if md and not md.endswith("\n"):
            sys.stdout.write("\n")
        return

    out = output if output is not None else path.with_suffix(".md")
    out.write_text(md, encoding="utf-8")
    typer.echo(f"Wrote {out}")
