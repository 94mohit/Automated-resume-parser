# Automated Resume Parser

A full-stack system to extract, categorize, and search candidate information from **PDF** and **DOCX** resumes using **Python**, **spaCy**, **PDFPlumber**, **Flask**, and **PostgreSQL**.

## Features

- **Document Extraction**: Extracts normalized text from `.pdf` resumes via `pdfplumber` and `.docx` resumes (including borderless tables) via `python-docx`.
- **NLP & Categorization**: Uses **spaCy** (`en_core_web_sm` with `PhraseMatcher` + rule-based section parsing) to extract:
  - Candidate name, email, phone, location, LinkedIn & GitHub profiles
  - Categorized technical & domain skills (`Programming Languages`, `Web & Frameworks`, `Databases & Storage`, `Cloud & DevOps`, `Data Science & AI`, `Tools & Testing`)
  - Structured education history (degree, field of study, institution, graduation year, GPA)
  - Experience entries & estimated years of experience
  - Automatic role categorization (`Backend Engineering`, `Data Science & AI`, `Full-Stack Engineering`, `DevOps & Cloud`, etc.)
- **Searchable PostgreSQL Database**:
  - Normalized tables (`candidates`, `skills`, `candidate_skills`, `educations`, `experiences`)
  - PostgreSQL `TSVECTOR` full-text search with `GIN` indexes + `pg_trgm` trigram name matching
  - Multi-filter search by keyword, skill tags, role category, degree, and minimum experience
- **Web Dashboard & REST API**: Drag-and-drop multi-file uploader, interactive candidate inspector, analytics KPIs, and CSV export.

## Project Structure

```text
├── app/
│   ├── __init__.py               # Flask app factory
│   ├── config.py                 # Environment configuration
│   ├── database.py               # SQLAlchemy engine & PostgreSQL FTS setup
│   ├── models.py                 # ORM models (Candidate, Skill, Education, Experience)
│   ├── routes.py                 # Web UI & REST API endpoints
│   ├── parsers/
│   │   ├── taxonomy.py           # Categorized skills & role rules
│   │   ├── text_extractor.py     # PDFPlumber & python-docx extraction
│   │   └── resume_parser.py      # spaCy NLP resume parser
│   ├── services/
│   │   └── candidate_service.py  # Ingestion, search, stats, CSV export
│   ├── templates/index.html      # Web dashboard
│   └── static/                   # CSS & JS frontend
├── migrations/schema.sql         # PostgreSQL DDL with GIN & trigram indexes
├── scripts/generate_samples.py   # Sample PDF & DOCX resume generator
├── tests/                        # Pytest suite
├── docker-compose.yml            # PostgreSQL 16 + Flask app
└── run.py                        # CLI entry point
```

## Quick Start

### 1. Start PostgreSQL (Recommended via Docker Compose)

```bash
docker compose up -d postgres
```

Or point `DATABASE_URL` in `.env` (see `.env.example`) to an existing PostgreSQL instance and run `migrations/schema.sql`.

### 2. Install Python Dependencies

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

### 3. Generate Sample Resumes & Run the App

```bash
python scripts/generate_samples.py
python run.py
```

For a quick local preview without PostgreSQL running, pass `--sqlite`:

```bash
python run.py --sqlite
```

Then open `http://127.0.0.1:5000` in your browser.

## REST API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Service health, DB dialect, and spaCy model status |
| `POST` | `/api/resumes/upload` | Upload one or more `.pdf`, `.docx`, or `.txt` resumes |
| `GET` | `/api/candidates` | Search & filter (`q`, `skills`, `category`, `degree`, `min_exp`, `page`) |
| `GET` | `/api/candidates/<id>` | Full candidate details, categorized skills, education, raw text |
| `DELETE` | `/api/candidates/<id>` | Delete a candidate record |
| `GET` | `/api/stats` | Category counts, top skills, and degree breakdown |
| `GET` | `/api/export/csv` | Export all candidates as CSV |

## Running Tests

```bash
pytest -v
```
