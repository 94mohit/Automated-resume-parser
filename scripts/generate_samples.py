"""Generate realistic sample PDF and DOCX resumes for demonstration and testing."""

from pathlib import Path

from docx import Document
from fpdf import FPDF

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "sample_resumes"


def _write_pdf(filepath: Path, lines: list[str]) -> None:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for line in lines:
        if line == "":
            pdf.ln(4)
        elif line.isupper() and len(line) <= 35:
            pdf.set_font("Helvetica", style="B", size=12)
            pdf.cell(0, 7, line, new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", size=11)
        else:
            pdf.multi_cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(filepath))


def _write_docx(filepath: Path, lines: list[str]) -> None:
    doc = Document()
    for line in lines:
        if line == "":
            continue
        if line.isupper() and len(line) <= 35:
            doc.add_heading(line.title(), level=2)
        else:
            doc.add_paragraph(line)
    doc.save(str(filepath))


def generate_all() -> list[Path]:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    backend_pdf = SAMPLES_DIR / "priya_sharma_backend.pdf"
    _write_pdf(
        backend_pdf,
        [
            "Priya Sharma",
            "Austin, TX | priya.sharma@example.com | (512) 555-0148 | linkedin.com/in/priyasharma | github.com/priyasharma",
            "",
            "SUMMARY",
            "Senior Backend Engineer with 6 years of experience building scalable REST APIs, microservices, and PostgreSQL data pipelines in Python.",
            "",
            "SKILLS",
            "Python, Flask, FastAPI, Django, SQLAlchemy, PostgreSQL, Redis, Docker, Kubernetes, AWS, Git, Pytest, CI/CD",
            "",
            "EXPERIENCE",
            "Senior Backend Engineer - Nimbus Cloud Systems | 2022 - Present",
            "- Designed high-throughput Flask and FastAPI microservices backed by PostgreSQL and Redis.",
            "- Automated CI/CD pipelines with GitHub Actions and Docker on AWS ECS.",
            "",
            "Software Engineer - DataPulse Inc | 2019 - 2022",
            "- Built ETL ingestion services in Python and SQLAlchemy handling 20M+ daily records.",
            "",
            "EDUCATION",
            "Master of Science in Computer Science | University of Texas at Austin | 2017 - 2019 | GPA: 3.92",
            "Bachelor of Technology in Information Technology | Anna University | 2013 - 2017",
        ],
    )
    created.append(backend_pdf)

    ml_docx = SAMPLES_DIR / "marcus_vance_ml.docx"
    _write_docx(
        ml_docx,
        [
            "Marcus Vance",
            "Seattle, WA | marcus.vance@example.com | 206-555-0192 | linkedin.com/in/marcusvance",
            "",
            "SUMMARY",
            "Applied Machine Learning Engineer specializing in NLP, spaCy entity extraction, and large language model evaluation.",
            "",
            "TECHNICAL SKILLS",
            "Python, spaCy, PyTorch, TensorFlow, Scikit-learn, Hugging Face, NLP, LLM, Pandas, NumPy, SQL, PostgreSQL, Docker, GCP",
            "",
            "WORK EXPERIENCE",
            "Machine Learning Engineer at LexiAI Labs | 2021 - Present",
            "- Trained custom spaCy NER pipelines and transformer classifiers for legal document parsing.",
            "- Deployed inference endpoints using FastAPI and Docker on GCP.",
            "",
            "Data Scientist at Northwind Analytics | 2018 - 2021",
            "- Developed predictive churn models with Scikit-learn and Pandas.",
            "",
            "EDUCATION",
            "Ph.D. in Computational Linguistics | University of Washington | 2014 - 2018",
            "B.S. in Applied Mathematics | UC San Diego | 2010 - 2014 | GPA: 3.85",
        ],
    )
    created.append(ml_docx)

    fullstack_pdf = SAMPLES_DIR / "elena_rostova_fullstack.pdf"
    _write_pdf(
        fullstack_pdf,
        [
            "Elena Rostova",
            "New York, NY | elena.rostova@example.com | (917) 555-0174 | github.com/erostova",
            "",
            "SUMMARY",
            "Full-Stack Engineer experienced in React, TypeScript, Node.js, and Python Flask web applications.",
            "",
            "SKILLS",
            "JavaScript, TypeScript, React, Next.js, Node.js, Python, Flask, HTML, CSS, Tailwind CSS, PostgreSQL, MongoDB, Playwright, Git",
            "",
            "EXPERIENCE",
            "Full-Stack Developer | FinBridge Technologies | 2020 - Present",
            "- Led frontend architecture in React and TypeScript alongside Python Flask REST APIs.",
            "",
            "EDUCATION",
            "B.S. in Computer Engineering | New York University | 2016 - 2020 | GPA: 3.78",
        ],
    )
    created.append(fullstack_pdf)

    return created


if __name__ == "__main__":
    paths = generate_all()
    for p in paths:
        print(f"Generated: {p}")
