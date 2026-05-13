import json
import os
import shutil
from pathlib import Path

import pdfplumber


SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".txt",
    ".md",
    ".csv",
    ".xlsx",
    ".xls",
    ".docx",
    ".json",
}


def load_file(file_path, original_filename: str | None = None):
    path = Path(file_path)
    extension = path.suffix.lower()
    source = original_filename or path.name

    if extension == ".pdf":
        return load_pdf(path, source)

    if extension in {".png", ".jpg", ".jpeg", ".webp"}:
        return load_image(path, source)

    if extension in {".txt", ".md"}:
        return load_text(path, source)

    if extension == ".csv":
        return load_csv(path, source)

    if extension in {".xlsx", ".xls"}:
        return load_excel(path, source)

    if extension == ".docx":
        return load_docx(path, source)

    if extension == ".json":
        return load_json(path, source)

    raise ValueError(f"Unsupported file type: {extension}")


def load_pdf(path: Path, source: str):
    pages = []

    with pdfplumber.open(path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            page_text = page.extract_text() or ""

            if not page_text.strip():
                page_text = _ocr_pdf_page(path, page_number)

            if page_text.strip():
                pages.append({
                    "text": f"[Page {page_number}]\n{page_text.strip()}",
                    "source": source,
                    "page": page_number,
                })

    return pages


def load_image(path: Path, source: str):
    text = _ocr_image(path)

    if not text.strip():
        return []

    return [{
        "text": f"[Image OCR]\n{text.strip()}",
        "source": source,
    }]


def load_text(path: Path, source: str):
    text = path.read_text(encoding="utf-8", errors="ignore")

    if not text.strip():
        return []

    return [{
        "text": text,
        "source": source,
    }]


def load_csv(path: Path, source: str):
    pd = _import_pandas()
    dataframe = pd.read_csv(path)
    text = _dataframe_to_text(dataframe)

    if not text.strip():
        return []

    return [{
        "text": f"[CSV]\n{text}",
        "source": source,
    }]


def load_excel(path: Path, source: str):
    pd = _import_pandas()
    sheets = pd.read_excel(path, sheet_name=None)
    documents = []

    for sheet_name, dataframe in sheets.items():
        text = _dataframe_to_text(dataframe)

        if text.strip():
            documents.append({
                "text": f"[Sheet: {sheet_name}]\n{text}",
                "source": source,
                "sheet": sheet_name,
            })

    return documents


def load_docx(path: Path, source: str):
    try:
        from docx import Document
    except ImportError as error:
        raise RuntimeError("Install python-docx to parse DOCX files.") from error

    document = Document(path)
    parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]

    for table_index, table in enumerate(document.tables, start=1):
        parts.append(f"[Table {table_index}]")
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            parts.append(" | ".join(cells))

    text = "\n".join(parts)

    if not text.strip():
        return []

    return [{
        "text": text,
        "source": source,
    }]


def load_json(path: Path, source: str):
    raw_text = path.read_text(encoding="utf-8", errors="ignore")

    try:
        parsed = json.loads(raw_text)
        text = json.dumps(parsed, indent=2, ensure_ascii=False)
    except json.JSONDecodeError:
        text = raw_text

    if not text.strip():
        return []

    return [{
        "text": f"[JSON]\n{text}",
        "source": source,
    }]


def _dataframe_to_text(dataframe):
    rows = []
    clean_frame = dataframe.fillna("")

    for row_index, row in clean_frame.iterrows():
        values = []

        for column, value in row.items():
            if str(value).strip():
                values.append(f"{column}: {value}")

        if values:
            rows.append(f"Row {row_index + 1}: " + "; ".join(values))

    return "\n".join(rows)


def _ocr_pdf_page(path: Path, page_number: int):
    try:
        import fitz
    except ImportError as error:
        raise RuntimeError("Install PyMuPDF to OCR scanned PDF pages.") from error

    document = fitz.open(path)

    try:
        page = document.load_page(page_number - 1)
        pixmap = page.get_pixmap(dpi=220)
        image_bytes = pixmap.tobytes("png")
    finally:
        document.close()

    return _ocr_image_bytes(image_bytes)


def _ocr_image(path: Path):
    try:
        from PIL import Image
    except ImportError as error:
        raise RuntimeError("Install Pillow to OCR image files.") from error

    with Image.open(path) as image:
        return _ocr_pillow_image(image)


def _ocr_image_bytes(image_bytes: bytes):
    try:
        from io import BytesIO

        from PIL import Image
    except ImportError as error:
        raise RuntimeError("Install Pillow to OCR scanned files.") from error

    with Image.open(BytesIO(image_bytes)) as image:
        return _ocr_pillow_image(image)


def _ocr_pillow_image(image):
    try:
        import pytesseract
    except ImportError as error:
        raise RuntimeError("Install pytesseract to enable OCR.") from error
    tesseract_path = _resolve_tesseract_path()
    if not tesseract_path:
        raise RuntimeError(
            "Tesseract binary not found. Install Tesseract and ensure it's in your PATH. See README for more information."
        )

    pytesseract.tesseract_cmd = tesseract_path

    return pytesseract.image_to_string(image)


def _resolve_tesseract_path():
    # First prefer PATH, then optional explicit env var, then common Windows install paths.
    detected = shutil.which("tesseract")
    if detected:
        return detected

    env_path = os.getenv("TESSERACT_CMD")
    if env_path and Path(env_path).exists():
        return env_path

    candidates = [
        Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        Path.home() / "AppData" / "Local" / "Tesseract-OCR" / "tesseract.exe",
        Path.home() / "AppData" / "Local" / "Programs" / "Tesseract-OCR" / "tesseract.exe",
    ]

    for candidate in candidates:
        if candidate.exists():
            return str(candidate)

    return None


def _import_pandas():
    try:
        import pandas as pd
    except ImportError as error:
        raise RuntimeError("Install pandas and openpyxl to parse spreadsheets.") from error

    return pd
