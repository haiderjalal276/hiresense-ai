import re
from pathlib import Path

import fitz
from fastapi import UploadFile


SUPPORTED_EXTENSIONS = {".pdf", ".txt"}


def clean_text(text: str) -> str:
    """Normalize resume text so the classifier receives readable plain text."""
    return re.sub(r"\s+", " ", text or "").strip()


def extract_text_from_upload(file: UploadFile) -> tuple[str, str]:
    """
    Extract text from an uploaded PDF or TXT resume.

    Returns:
        A tuple of (cleaned_text, file_type), where file_type is "pdf" or "txt".
    """
    filename = file.filename or ""
    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError("Unsupported file type. Please upload a PDF or TXT file.")

    content = file.file.read()
    if not content:
        raise ValueError("Uploaded file is empty.")

    if extension == ".pdf":
        return _extract_pdf_text(content), "pdf"

    return _extract_txt_text(content), "txt"


def _extract_pdf_text(content: bytes) -> str:
    try:
        with fitz.open(stream=content, filetype="pdf") as document:
            text = "\n".join(page.get_text() for page in document)
    except Exception as exc:
        raise ValueError("Could not read PDF file. Please upload a valid PDF.") from exc

    return clean_text(text)


def _extract_txt_text(content: bytes) -> str:
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        text = content.decode("latin-1")

    return clean_text(text)
