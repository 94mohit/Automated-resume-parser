import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Base application configuration."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-resume-parser-secret-key")
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", str(BASE_DIR / "uploads"))
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", 16 * 1024 * 1024))
    ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}

    # Primary database: PostgreSQL (configurable via DATABASE_URL)
    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://resume_user:resume_pass@localhost:5432/resume_parser",
    )
    SPACY_MODEL = os.getenv("SPACY_MODEL", "en_core_web_sm")


class TestingConfig(Config):
    """Configuration for automated tests."""

    TESTING = True
    DATABASE_URL = os.getenv("TEST_DATABASE_URL", "sqlite:///:memory:")
