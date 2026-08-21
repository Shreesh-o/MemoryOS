import re
from pathlib import Path

import pymupdf
import openpyxl
import pptx
import pytesseract
from PIL import Image
import docx

from .chunking import Section

TEXT_EXTS = {".md", ".markdown", ".txt"}
CODE_EXTS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".json", ".sh", ".bash", ".zsh",
    ".yaml", ".yml", ".toml", ".sql", ".html", ".htm", ".css", ".java",
    ".go", ".rs", ".c", ".h", ".cpp", ".hpp", ".rb", ".php", ".vue",
}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tiff", ".tif"}
OFFICE_EXTS = {".docx", ".pptx", ".xlsx"}

SUPPORTED_EXTS = TEXT_EXTS | CODE_EXTS | OFFICE_EXTS | IMAGE_EXTS | {".pdf"}


class UnsupportedError(Exception):
    pass


def file_type_for(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in TEXT_EXTS:
        return "md"
    if ext == ".pdf":
        return "pdf"
    if ext in OFFICE_EXTS:
        return "docx"
    if ext in CODE_EXTS:
        return "code"
    if ext in {".html", ".htm"}:
        return "web"
    if ext in IMAGE_EXTS:
        return "image"
    return "md"


def parse_text(path: Path, headings: bool) -> list[Section]:
    raw = Path(path).read_text(encoding="utf-8", errors="replace")
    sections: list[Section] = []
    current_heading = None
    buf: list[str] = []

    def flush() -> None:
        text = "\n".join(buf).strip()
        if text:
            sections.append(Section(heading=current_heading, text=text))
        buf.clear()

    for line in raw.splitlines():
        stripped = line.strip()
        if headings and stripped.startswith("#"):
            flush()
            current_heading = stripped.lstrip("#").strip() or current_heading
        elif not stripped:
            flush()
        else:
            buf.append(line.rstrip())
    flush()
    if not sections:
        sections.append(Section(text=raw.strip()))
    return sections


def parse_pdf(path: Path) -> list[Section]:
    sections: list[Section] = []
    with pymupdf.open(path) as doc:
        for page_no in range(len(doc)):
            page = doc.load_page(page_no)
            text = page.get_text("text").strip()
            if len(text) < 20:
                pix = page.get_pixmap(dpi=200)
                img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                text = pytesseract.image_to_string(img).strip()
            for para in re.split(r"\n\s*\n", text):
                para = para.strip()
                if para:
                    sections.append(Section(page=page_no + 1, text=para))
    return sections


def parse_docx(path: Path) -> list[Section]:
    document = docx.Document(path)
    sections: list[Section] = []
    current_heading = None
    buf: list[str] = []

    def flush() -> None:
        text = "\n".join(buf).strip()
        if text:
            sections.append(Section(heading=current_heading, text=text))
        buf.clear()

    for para in document.paragraphs:
        style = (para.style.name or "").lower() if para.style else ""
        text = para.text.strip()
        if not text:
            flush()
            continue
        if style == "title" or style.startswith("heading"):
            flush()
            current_heading = text
        else:
            buf.append(text)
    flush()
    return sections


def parse_pptx(path: Path) -> list[Section]:
    prs = pptx.Presentation(path)
    sections: list[Section] = []
    for idx, slide in enumerate(prs.slides, start=1):
        texts: list[str] = []
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            for para in shape.text_frame.paragraphs:
                text = "".join(run.text for run in para.runs).strip()
                if text:
                    texts.append(text)
        if texts:
            heading = texts[0] if len(texts) > 1 else None
            sections.append(Section(page=idx, heading=heading, text="\n".join(texts)))
    return sections


def parse_xlsx(path: Path, row_sample: int = 20) -> list[Section]:
    """One summary section per sheet (ADR-0009): headers, row count, sample rows."""
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    sections: list[Section] = []
    try:
        for ws in wb.worksheets:
            rows = ws.iter_rows(values_only=True)
            header = next(rows, None)
            lines: list[str] = []
            if header:
                cols = [str(v) for v in header if v is not None]
                if cols:
                    lines.append("Columns: " + ", ".join(cols))
            sampled = 0
            total = 0
            for row in rows:
                total += 1
                if sampled < row_sample:
                    values = [str(v) for v in row if v is not None]
                    if values:
                        lines.append("\t".join(values))
                        sampled += 1
            if lines:
                lines.insert(0, f"Sheet '{ws.title}' with {total} data rows.")
                sections.append(Section(heading=ws.title, text="\n".join(lines)))
    finally:
        wb.close()
    return sections


def parse_image(path: Path) -> list[Section]:
    text = pytesseract.image_to_string(Image.open(path)).strip()
    if not text:
        raise ValueError("OCR returned no text")
    return [Section(text=text)]


WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]")


def extract_wikilinks(path: Path) -> list[str]:
    """Target text of [[wikilinks]] in a markdown file."""
    raw = Path(path).read_text(encoding="utf-8", errors="replace")
    return [match.strip() for match in WIKILINK_RE.findall(raw)]


def parse_file(path: Path, table_rows: int = 20) -> list[Section]:
    ext = path.suffix.lower()
    if ext in TEXT_EXTS:
        return parse_text(path, headings=True)
    if ext in CODE_EXTS:
        return parse_text(path, headings=False)
    if ext == ".pdf":
        return parse_pdf(path)
    if ext == ".docx":
        return parse_docx(path)
    if ext == ".pptx":
        return parse_pptx(path)
    if ext == ".xlsx":
        return parse_xlsx(path, row_sample=table_rows)
    if ext in IMAGE_EXTS:
        return parse_image(path)
    raise UnsupportedError(f"unsupported extension: {ext or '(none)'}")