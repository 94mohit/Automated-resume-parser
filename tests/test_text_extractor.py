import pytest

from app.parsers.text_extractor import extract_text_from_bytes
from tests.conftest import make_docx_bytes, make_pdf_bytes


def test_extract_pdf_bytes():
    pdf_bytes = make_pdf_bytes(
        [
            "Jane Doe",
            "jane.doe@example.com",
            "SKILLS",
            "Python, Flask, PostgreSQL",
        ]
    )
    text, file_type = extract_text_from_bytes(pdf_bytes, "jane_doe.pdf")
    assert file_type == "pdf"
    assert "Jane Doe" in text
    assert "jane.doe@example.com" in text
    assert "PostgreSQL" in text


def test_extract_docx_bytes_including_tables():
    docx_bytes = make_docx_bytes(
        paragraphs=["Alex Mercer", "SUMMARY", "Cloud engineer"],
        table_rows=[["Email", "alex.mercer@example.com"], ["Skills", "AWS, Docker, Terraform"]],
    )
    text, file_type = extract_text_from_bytes(docx_bytes, "alex_mercer.docx")
    assert file_type == "docx"
    assert "Alex Mercer" in text
    assert "alex.mercer@example.com" in text
    assert "Terraform" in text


def test_unsupported_extension_raises():
    with pytest.raises(ValueError, match="Unsupported file format"):
        extract_text_from_bytes(b"hello", "resume.rtf")
