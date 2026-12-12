import io
import pytest
from docx import Document
from fpdf import FPDF

from app import create_app
from app.config import TestingConfig
from app.parsers import ResumeParser


@pytest.fixture()
def app(tmp_path):
    class IsolatedTestingConfig(TestingConfig):
        UPLOAD_FOLDER = str(tmp_path / "uploads")

    application = create_app(IsolatedTestingConfig)
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture(scope="session")
def parser():
    return ResumeParser()


def make_pdf_bytes(lines: list[str]) -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for line in lines:
        pdf.multi_cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def make_docx_bytes(paragraphs: list[str], table_rows: list[list[str]] | None = None) -> bytes:
    doc = Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    if table_rows:
        table = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, val in enumerate(row):
                table.cell(r_idx, c_idx).text = val
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
