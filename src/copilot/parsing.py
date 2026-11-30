import io
import re
from pathlib import Path

import pymupdf
import pytesseract
from bs4 import BeautifulSoup
from docx import Document
from PIL import Image

BLOCK_TAGS = ["p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"]
MIN_PAGE_CHARS = 50
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}


def parse_file(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in {".htm", ".html"}:
        return parse_html(path)
    if ext == ".docx":
        return parse_docx(path)
    if ext == ".pdf":
        return parse_pdf(path)
    if ext in IMAGE_TYPES:
        return parse_image(path)
    raise ValueError(f"Unsupported file type: {ext}")


def parse_html(path: Path) -> str:
    soup = BeautifulSoup(path.read_bytes(), "lxml")

    for tag in soup(["script", "style", "ix:header"]):
        tag.extract()

    for tag in soup.find_all(style=re.compile(r"display:\s*none", re.IGNORECASE)):
        tag.extract()

    for table in soup.find_all("table"):
        rows = []
        for tr in table.find_all("tr"):
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
            cells = [c for c in cells if c]
            if cells:
                rows.append(" | ".join(cells))
        table.replace_with(soup.new_string("\n" + "\n".join(rows) + "\n"))

    for br in soup.find_all("br"):
        br.replace_with("\n")
    for tag in soup.find_all(BLOCK_TAGS):
        tag.append("\n")

    text = soup.get_text()
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def parse_docx(path: Path) -> str:
    doc = Document(str(path))
    parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def parse_pdf(path: Path) -> str:
    pages = []
    with pymupdf.open(str(path)) as doc:
        for page in doc:
            text = page.get_text().strip()
            if len(text) < MIN_PAGE_CHARS:
                pix = page.get_pixmap(dpi=200)
                text = ocr_image(Image.open(io.BytesIO(pix.tobytes("png"))))
            pages.append(text)
    return "\n\n".join(pages)


def parse_image(path: Path) -> str:
    with Image.open(path) as img:
        return ocr_image(img)


# ----------------------------------
def ocr_image(img: Image.Image) -> str:
    return pytesseract.image_to_string(img).strip()
