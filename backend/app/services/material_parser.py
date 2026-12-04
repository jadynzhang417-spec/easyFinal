from pathlib import Path

import pymupdf
from docx import Document
from pptx import Presentation

SUPPORTED_EXTENSIONS = {".pdf", ".pptx", ".docx", ".txt", ".md"}


def extract_pdf(path: Path) -> str:
    sections: list[str] = []
    with pymupdf.open(path) as document:
        for index, page in enumerate(document, start=1):
            text = page.get_text("text", sort=True).strip()
            if text:
                sections.append(f"[PAGE {index}]\n{text}")
    return "\n\n".join(sections)


def extract_pptx(path: Path) -> str:
    presentation = Presentation(path)
    sections: list[str] = []
    for index, slide in enumerate(presentation.slides, start=1):
        texts = [
            shape.text.strip()
            for shape in slide.shapes
            if hasattr(shape, "text") and shape.text.strip()
        ]
        if texts:
            sections.append(f"[SLIDE {index}]\n" + "\n".join(texts))
    return "\n\n".join(sections)


def extract_docx(path: Path) -> str:
    document = Document(path)
    sections: list[str] = []
    paragraph_number = 0
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        paragraph_number += 1
        sections.append(f"[PARAGRAPH {paragraph_number}]\n{text}")
    for table_index, table in enumerate(document.tables, start=1):
        rows = [" | ".join(cell.text.strip() for cell in row.cells) for row in table.rows]
        sections.append(f"[TABLE {table_index}]\n" + "\n".join(rows))
    return "\n\n".join(sections)


def extract_plain_text(path: Path) -> str:
    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("无法识别文本文件编码")


def extract_text(path: Path, extension: str) -> str:
    normalized = extension.lower()
    if normalized not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"暂不支持 {normalized} 文件")
    if normalized == ".pdf":
        text = extract_pdf(path)
    elif normalized == ".pptx":
        text = extract_pptx(path)
    elif normalized == ".docx":
        text = extract_docx(path)
    else:
        text = extract_plain_text(path)
    if not text.strip():
        raise ValueError("未从文件中提取到文字，扫描文件需要 OCR 支持")
    return text.strip()
