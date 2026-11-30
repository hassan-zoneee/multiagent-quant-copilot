import io
import shutil

import pymupdf
import pytest
from docx import Document
from PIL import Image, ImageDraw, ImageFont

from copilot.parsing import parse_docx, parse_file, parse_html, parse_image, parse_pdf

needs_tesseract = pytest.mark.skipif(
    shutil.which("tesseract") is None, reason="tesseract is not installed"
)


def test_parse_file_picks_parser_by_extension(tmp_path):
    html = tmp_path / "a.HTM"
    html.write_text("<html><body><p>Hello</p></body></html>")
    assert "Hello" in parse_file(html)

    doc = Document()
    doc.add_paragraph("Test Docs File")
    docx_path = tmp_path / "b.docx"
    doc.save(str(docx_path))
    assert "Docs File" in parse_file(docx_path)


def test_parse_file_rejects_unknown_type(tmp_path):
    with pytest.raises(ValueError):
        parse_file(tmp_path / "data.xyz")


def test_parse_html_table_and_hidden_text(tmp_path):
    path = tmp_path / "html_testing.htm"
    path.write_text(
        "<html><body><p>Hello</p><div style='display:none'>Hidden</div>"
        "<table><tr><td>Table Data 1</td><td></td><td>Table Data 2</td></tr></table>"
        "</body></html>"
    )

    text = parse_html(path)
    assert "Hello" in text
    assert "Hidden" not in text
    assert "Table Data 1 | Table Data 2" in text


def test_parse_docx(tmp_path):
    doc = Document()
    doc.add_paragraph("test paragraph test.")
    table = doc.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Table Cell 1"
    table.rows[0].cells[1].text = "Table Cell 2"

    path = tmp_path / "docx_testing.docx"
    doc.save(str(path))

    text = parse_docx(path)
    assert "test paragraph test." in text
    assert "Table Cell 1 | Table Cell 2" in text


def test_parse_text_pdf(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Test Text pdf Testing", fontsize=12)
    path = tmp_path / "text_pdf_testing.pdf"
    doc.save(str(path))
    doc.close()

    assert "Test Text pdf" in parse_pdf(path)


def test_parse_image(tmp_path):
    path = tmp_path / "image_testing.png"
    make_image().save(path)

    assert "text parsing from image" in parse_image(path).lower()


@needs_tesseract
def test_parse_scanned_pdf(tmp_path):
    buffer = io.BytesIO()
    make_image().save(buffer, format="PNG")
    doc = pymupdf.open()
    page = doc.new_page(width=600, height=130)
    page.insert_image(page.rect, stream=buffer.getvalue())
    path = tmp_path / "scanned_pdf_testing.pdf"
    doc.save(str(path))
    doc.close()

    with pymupdf.open(str(path)) as check:
        assert check[0].get_text().strip() == ""
    assert "parsing from image" in parse_pdf(path).lower()


# ------------------------------------------
def make_image() -> Image.Image:
    img = Image.new("RGB", (1200, 260), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=36)
    draw.text((30, 20), "test Image", fill="black", font=font)
    draw.text((30, 90), "Testing text parsing from image", fill="black", font=font)
    return img
