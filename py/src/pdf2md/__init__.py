"""Convert PDF, DOCX, and XLSX to Markdown."""

__version__ = "0.1.0"

from pdf2md.batch import process_directory
from pdf2md.convert import Engine, pdf_to_markdown
from pdf2md.dispatch import to_markdown
from pdf2md.docx_convert import docx_to_markdown
from pdf2md.xlsx_convert import xlsx_to_markdown

__all__ = [
    "__version__",
    "Engine",
    "docx_to_markdown",
    "pdf_to_markdown",
    "process_directory",
    "to_markdown",
    "xlsx_to_markdown",
]
