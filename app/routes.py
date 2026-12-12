"""Flask routes for the Resume Parser web dashboard and REST API."""

from __future__ import annotations

from pathlib import Path

from flask import (
    Blueprint,
    Response,
    current_app,
    jsonify,
    render_template,
    request,
)
from werkzeug.utils import secure_filename

bp = Blueprint("main", __name__)


def _allowed_file(filename: str) -> bool:
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config["ALLOWED_EXTENSIONS"]


@bp.get("/")
def index():
    """Render the interactive Resume Parser & Candidate Search UI."""
    return render_template("index.html")


@bp.get("/health")
def health():
    """Health check endpoint reporting database dialect and NLP readiness."""
    db = current_app.extensions["db_manager"]
    parser = current_app.extensions["resume_parser"]
    return jsonify(
        {
            "status": "ok",
            "database_dialect": db.engine.dialect.name,
            "spacy_statistical_model": parser.has_statistical_model,
        }
    )


@bp.post("/api/resumes/upload")
def upload_resumes():
    """Upload and parse one or more PDF/DOCX/TXT resumes."""
    uploaded_files = request.files.getlist("files") or request.files.getlist("file")
    uploaded_files = [f for f in uploaded_files if f and f.filename]
    if not uploaded_files:
        return jsonify({"error": "No resume file provided. Upload PDF, DOCX, or TXT files."}), 400

    overwrite = request.form.get("overwrite", "false").lower() in ("1", "true", "yes")
    service = current_app.extensions["candidate_service"]
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)

    results = []
    errors = []
    created_count = 0

    for file_storage in uploaded_files:
        safe_name = secure_filename(file_storage.filename or "resume")
        if not _allowed_file(safe_name):
            errors.append(
                {
                    "filename": file_storage.filename,
                    "error": "Unsupported file type. Allowed: .pdf, .docx, .txt",
                }
            )
            continue

        file_bytes = file_storage.read()
        try:
            candidate_data, created = service.ingest_resume(
                file_bytes=file_bytes,
                filename=safe_name,
                overwrite_duplicate=overwrite,
            )
            if created:
                created_count += 1
                (upload_dir / safe_name).write_bytes(file_bytes)
            results.append(
                {
                    "filename": safe_name,
                    "created": created,
                    "candidate": candidate_data,
                }
            )
        except Exception as exc:
            errors.append({"filename": safe_name, "error": str(exc)})

    if not results and errors:
        return jsonify({"results": results, "errors": errors}), 400

    status_code = 201 if created_count > 0 else 200
    return (
        jsonify(
            {
                "uploaded": len(results),
                "created": created_count,
                "results": results,
                "errors": errors,
            }
        ),
        status_code,
    )


@bp.get("/api/candidates")
def list_candidates():
    """Search and filter parsed candidates."""
    service = current_app.extensions["candidate_service"]
    q = request.args.get("q", "")
    category = request.args.get("category", "")
    degree = request.args.get("degree", "")
    skills_param = request.args.get("skills", "")
    skills = [s.strip() for s in skills_param.split(",") if s.strip()] if skills_param else []

    min_exp_raw = request.args.get("min_exp", "").strip()
    min_exp = float(min_exp_raw) if min_exp_raw else None

    page = request.args.get("page", default=1, type=int) or 1
    per_page = request.args.get("per_page", default=20, type=int) or 20

    payload = service.search_candidates(
        query=q,
        skills=skills,
        category=category,
        degree=degree,
        min_exp=min_exp,
        page=page,
        per_page=per_page,
    )
    return jsonify(payload)


@bp.get("/api/candidates/<int:candidate_id>")
def get_candidate(candidate_id: int):
    """Retrieve full candidate record, categorized skills, education, and raw text."""
    service = current_app.extensions["candidate_service"]
    candidate = service.get_candidate(candidate_id)
    if candidate is None:
        return jsonify({"error": "Candidate not found"}), 404
    return jsonify(candidate)


@bp.delete("/api/candidates/<int:candidate_id>")
def delete_candidate(candidate_id: int):
    """Delete a candidate record from the database."""
    service = current_app.extensions["candidate_service"]
    deleted = service.delete_candidate(candidate_id)
    if not deleted:
        return jsonify({"error": "Candidate not found"}), 404
    return jsonify({"deleted": True, "id": candidate_id})


@bp.get("/api/stats")
def get_stats():
    """Return aggregate statistics for dashboard filters and charts."""
    service = current_app.extensions["candidate_service"]
    return jsonify(service.get_stats())


@bp.get("/api/export/csv")
def export_candidates_csv():
    """Download all candidate records as CSV."""
    service = current_app.extensions["candidate_service"]
    csv_text = service.export_csv()
    return Response(
        csv_text,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=parsed_candidates.csv"},
    )
