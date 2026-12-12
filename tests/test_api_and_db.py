import io

from tests.conftest import make_docx_bytes, make_pdf_bytes


def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert data["database_dialect"] == "sqlite"


def test_upload_search_filter_and_delete_workflow(client):
    pdf_bytes = make_pdf_bytes(
        [
            "Priya Sharma",
            "Austin, TX | priya@example.com",
            "SUMMARY",
            "Backend engineer skilled in Python, Flask, and PostgreSQL.",
            "SKILLS",
            "Python, Flask, PostgreSQL, Docker, AWS",
            "EDUCATION",
            "Master of Science in Computer Science | University of Texas | 2019",
        ]
    )
    docx_bytes = make_docx_bytes(
        [
            "Marcus Vance",
            "Seattle, WA | marcus@example.com",
            "SUMMARY",
            "Machine Learning Engineer building spaCy NLP pipelines.",
            "SKILLS",
            "Python, spaCy, PyTorch, TensorFlow, SQL",
            "EDUCATION",
            "Ph.D. in Computational Linguistics | University of Washington | 2018",
        ]
    )

    upload_res = client.post(
        "/api/resumes/upload",
        data={
            "files": [
                (io.BytesIO(pdf_bytes), "priya_sharma.pdf"),
                (io.BytesIO(docx_bytes), "marcus_vance.docx"),
            ]
        },
        content_type="multipart/form-data",
    )
    assert upload_res.status_code == 201
    upload_data = upload_res.get_json()
    assert upload_data["uploaded"] == 2
    assert upload_data["created"] == 2

    # Duplicate upload should be skipped when overwrite=false
    dup_res = client.post(
        "/api/resumes/upload",
        data={"file": (io.BytesIO(pdf_bytes), "priya_sharma.pdf")},
        content_type="multipart/form-data",
    )
    assert dup_res.status_code == 200
    assert dup_res.get_json()["created"] == 0

    # Search by skill
    flask_search = client.get("/api/candidates?skills=Flask")
    assert flask_search.status_code == 200
    flask_items = flask_search.get_json()["items"]
    assert len(flask_items) == 1
    assert flask_items[0]["full_name"] == "Priya Sharma"

    # Search by education keyword
    edu_search = client.get("/api/candidates?q=Washington")
    assert edu_search.status_code == 200
    edu_items = edu_search.get_json()["items"]
    assert len(edu_items) == 1
    assert edu_items[0]["full_name"] == "Marcus Vance"

    # Filter by category
    ml_search = client.get("/api/candidates?category=Data%20Science%20%26%20AI")
    assert ml_search.status_code == 200
    assert ml_search.get_json()["total"] == 1

    # Filter by degree
    phd_search = client.get("/api/candidates?degree=Ph.D.")
    assert phd_search.status_code == 200
    assert phd_search.get_json()["total"] == 1

    # Stats endpoint
    stats_res = client.get("/api/stats")
    assert stats_res.status_code == 200
    stats = stats_res.get_json()
    assert stats["total_candidates"] == 2
    assert any(s["name"] == "Python" and s["count"] == 2 for s in stats["top_skills"])

    # Detail & CSV export
    cand_id = flask_items[0]["id"]
    detail_res = client.get(f"/api/candidates/{cand_id}")
    assert detail_res.status_code == 200
    assert "raw_text" in detail_res.get_json()

    csv_res = client.get("/api/export/csv")
    assert csv_res.status_code == 200
    assert b"Priya Sharma" in csv_res.data

    # Delete candidate
    del_res = client.delete(f"/api/candidates/{cand_id}")
    assert del_res.status_code == 200
    assert client.get(f"/api/candidates/{cand_id}").status_code == 404
