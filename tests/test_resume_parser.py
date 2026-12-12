def test_parse_backend_resume(parser):
    resume_text = """
    Priya Sharma
    Austin, TX | priya.sharma@example.com | (512) 555-0148 | linkedin.com/in/priyasharma | github.com/priyasharma

    SUMMARY
    Senior Backend Engineer with 6 years of experience building Flask APIs and PostgreSQL data pipelines.

    SKILLS
    Python, Flask, SQLAlchemy, Postgres, Docker, Kubernetes, AWS, Pytest, C++

    EXPERIENCE
    Senior Backend Engineer - Nimbus Cloud Systems | 2022 - 2025
    - Built REST APIs with Flask and PostgreSQL.

    Software Engineer - DataPulse Inc | 2019 - 2022
    - Developed Python microservices.

    EDUCATION
    Master of Science in Computer Science | University of Texas at Austin | 2017 - 2019 | GPA: 3.92
    Bachelor of Technology in Information Technology | Anna University | 2013 - 2017
    """
    parsed = parser.parse(resume_text, filename_hint="priya_sharma.pdf")

    assert parsed.full_name == "Priya Sharma"
    assert parsed.email == "priya.sharma@example.com"
    assert parsed.phone == "(512) 555-0148"
    assert parsed.location == "Austin, TX"
    assert parsed.linkedin_url == "https://linkedin.com/in/priyasharma"
    assert parsed.github_url == "https://github.com/priyasharma"
    assert parsed.primary_category == "Backend Engineering"
    assert parsed.years_of_experience == 6.0

    skill_names = {s.name for s in parsed.skills}
    assert {"Python", "Flask", "SQLAlchemy", "PostgreSQL", "Docker", "Kubernetes", "AWS", "Pytest", "C++"} <= skill_names

    skill_cats = {s.name: s.category for s in parsed.skills}
    assert skill_cats["PostgreSQL"] == "Databases & Storage"
    assert skill_cats["Flask"] == "Web & Frameworks"

    assert len(parsed.educations) == 2
    assert parsed.educations[0].degree == "Master's"
    assert parsed.educations[0].field_of_study == "Computer Science"
    assert "University of Texas at Austin" in (parsed.educations[0].institution or "")
    assert parsed.educations[0].graduation_year == 2019
    assert parsed.educations[0].gpa == "3.92"


def test_parse_ml_resume_and_avoid_short_skill_false_positives(parser):
    resume_text = """
    Marcus Vance
    Seattle, WA | marcus.vance@example.com

    SUMMARY
    Applied ML Engineer focused on natural language processing, good communication, and reliable research.

    SKILLS
    Python, spaCy, PyTorch, Scikit-learn, Hugging Face, NLP, PostgreSQL

    EDUCATION
    Ph.D. in Computational Linguistics | University of Washington | 2014 - 2018
    """
    parsed = parser.parse(resume_text)
    skill_names = {s.name for s in parsed.skills}

    assert parsed.full_name == "Marcus Vance"
    assert parsed.primary_category == "Data Science & AI"
    assert {"Python", "spaCy", "PyTorch", "Scikit-learn", "Hugging Face", "NLP", "PostgreSQL"} <= skill_names
    # "good" and "research" must NOT falsely trigger Go / R
    assert "Go" not in skill_names
    assert "R" not in skill_names
    assert parsed.educations[0].degree == "Ph.D."
