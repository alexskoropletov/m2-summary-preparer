"""PDF → Markdown via Marker (marker-pdf). Optional dependency."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from marker.config.parser import ConfigParser
from marker.models import create_model_dict
from marker.output import text_from_rendered

from pdf2md.gpu_mem import release_gpu_memory


def run_marker(
    pdf_path: Path,
    options: dict | None = None,
    *,
    artifact_dict: dict[str, Any] | None = None,
) -> str:
    """Convert *pdf_path* with Marker.

    If *artifact_dict* is omitted, models are loaded for this call and unloaded afterward.
    For batch PDFs, pass one shared dict from ``create_model_dict()`` and call
    :func:`pdf2md.gpu_mem.release_gpu_memory` between files.
    """
    artifacts = artifact_dict
    owns_artifacts = artifacts is None
    if artifacts is None:
        artifacts = create_model_dict()

    converter = None
    rendered = None
    try:
        opts: dict = {"output_format": "markdown"}
        if options:
            for key, val in options.items():
                if val is not None:
                    opts[key] = val

        config_parser = ConfigParser(opts)
        converter_cls = config_parser.get_converter_cls()
        converter = converter_cls(
            config=config_parser.generate_config_dict(),
            artifact_dict=artifacts,
            processor_list=config_parser.get_processors(),
            renderer=config_parser.get_renderer(),
            llm_service=config_parser.get_llm_service(),
        )
        rendered = converter(str(pdf_path))
        text, _, _ = text_from_rendered(rendered)
        return text
    finally:
        if rendered is not None:
            del rendered
        if converter is not None:
            del converter
        if owns_artifacts and artifacts is not None:
            del artifacts
        release_gpu_memory()
