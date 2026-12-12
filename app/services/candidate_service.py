"""Service layer for resume ingestion, PostgreSQL full-text search, and analytics."""

from __future__ import annotations

import csv
import io
from typing import Any

from sqlalchemy import asc, desc, distinct, func, or_, select, text
from sqlalchemy.orm import Session

from app.database import DatabaseManager
from app.models import Candidate, CandidateSkill, Education, Experience, Skill
from app.parsers import ParsedResume, ResumeParser, extract_text_from_bytes
from app.parsers.text_extractor import compute_file_hash


class CandidateService:
    """Orchestrates resume parsing, persistence, search, and reporting."""

    def __init__(self, db: DatabaseManager, parser: ResumeParser) -> None:
        self.db = db
        self.parser = parser

    def ingest_resume(
        self,
        file_bytes: bytes,
        filename: str,
        overwrite_duplicate: bool = False,
    ) -> tuple[dict[str, Any], bool]:
        """Parse resume bytes and store candidate record. Returns (candidate_dict, created)."""
        if not file_bytes:
            raise ValueError("Uploaded file is empty.")

        file_hash = compute_file_hash(file_bytes)
        raw_text, file_type = extract_text_from_bytes(file_bytes, filename)
        if not raw_text.strip():
            raise ValueError(f"No readable text could be extracted from '{filename}'.")

        parsed = self.parser.parse(raw_text, filename_hint=filename)

        with self.db.session_scope() as session:
            existing = session.execute(
                select(Candidate).where(Candidate.file_hash == file_hash)
            ).scalar_one_or_none()

            if existing is not None and not overwrite_duplicate:
                return existing.to_dict(include_raw=True), False

            if existing is not None and overwrite_duplicate:
                session.delete(existing)
                session.flush()

            candidate = self._create_candidate_record(
                session=session,
                parsed=parsed,
                raw_text=raw_text,
                filename=filename,
                file_type=file_type,
                file_hash=file_hash,
            )
            session.flush()
            session.refresh(candidate)
            return candidate.to_dict(include_raw=True), True

    def _create_candidate_record(
        self,
        session: Session,
        parsed: ParsedResume,
        raw_text: str,
        filename: str,
        file_type: str,
        file_hash: str,
    ) -> Candidate:
        candidate = Candidate(
            full_name=parsed.full_name,
            email=parsed.email,
            phone=parsed.phone,
            location=parsed.location,
            linkedin_url=parsed.linkedin_url,
            github_url=parsed.github_url,
            primary_category=parsed.primary_category,
            summary=parsed.summary,
            years_of_experience=parsed.years_of_experience,
            source_filename=filename,
            file_type=file_type,
            file_hash=file_hash,
            raw_text=raw_text,
            parsed_payload=parsed.to_dict(),
        )
        session.add(candidate)
        session.flush()

        for skill_item in parsed.skills:
            norm = skill_item.name.strip().lower()
            skill_obj = session.execute(
                select(Skill).where(Skill.normalized_name == norm)
            ).scalar_one_or_none()
            if skill_obj is None:
                skill_obj = Skill(
                    name=skill_item.name,
                    normalized_name=norm,
                    category=skill_item.category,
                )
                session.add(skill_obj)
                session.flush()

            session.add(
                CandidateSkill(
                    candidate_id=candidate.id,
                    skill_id=skill_obj.id,
                    confidence=skill_item.confidence,
                )
            )

        for edu in parsed.educations:
            session.add(
                Education(
                    candidate_id=candidate.id,
                    degree=edu.degree,
                    field_of_study=edu.field_of_study,
                    institution=edu.institution,
                    graduation_year=edu.graduation_year,
                    date_range=edu.date_range,
                    gpa=edu.gpa,
                    raw_entry=edu.raw_entry,
                )
            )

        for exp in parsed.experiences:
            session.add(
                Experience(
                    candidate_id=candidate.id,
                    title=exp.title,
                    company=exp.company,
                    date_range=exp.date_range,
                    description=exp.description,
                )
            )

        return candidate

    def search_candidates(
        self,
        query: str = "",
        skills: list[str] | None = None,
        category: str = "",
        degree: str = "",
        min_exp: float | None = None,
        page: int = 1,
        per_page: int = 20,
    ) -> dict[str, Any]:
        """Search and filter candidates using PostgreSQL FTS or portable SQL filters."""
        page = max(1, page)
        per_page = min(max(1, per_page), 100)
        clean_query = query.strip()
        clean_skills = [s.strip().lower() for s in (skills or []) if s.strip()]

        with self.db.session_scope() as session:
            stmt = select(Candidate)
            is_postgres = self.db.engine.dialect.name == "postgresql"

            if clean_query:
                like_pat = f"%{clean_query}%"
                edu_match = (
                    select(Education.candidate_id)
                    .where(
                        or_(
                            Education.degree.ilike(like_pat),
                            Education.field_of_study.ilike(like_pat),
                            Education.institution.ilike(like_pat),
                        )
                    )
                )
                skill_match = (
                    select(CandidateSkill.candidate_id)
                    .join(Skill, Skill.id == CandidateSkill.skill_id)
                    .where(Skill.name.ilike(like_pat))
                )

                if is_postgres:
                    fts_cond = text(
                        "candidates.search_vector @@ websearch_to_tsquery('english', :fts_q)"
                    ).bindparams(fts_q=clean_query)
                    stmt = stmt.where(
                        or_(
                            fts_cond,
                            Candidate.full_name.ilike(like_pat),
                            Candidate.email.ilike(like_pat),
                            Candidate.id.in_(edu_match),
                            Candidate.id.in_(skill_match),
                        )
                    )
                else:
                    stmt = stmt.where(
                        or_(
                            Candidate.full_name.ilike(like_pat),
                            Candidate.email.ilike(like_pat),
                            Candidate.location.ilike(like_pat),
                            Candidate.primary_category.ilike(like_pat),
                            Candidate.summary.ilike(like_pat),
                            Candidate.raw_text.ilike(like_pat),
                            Candidate.id.in_(edu_match),
                            Candidate.id.in_(skill_match),
                        )
                    )

            if category and category.lower() != "all":
                stmt = stmt.where(Candidate.primary_category == category)

            if degree and degree.lower() != "all":
                deg_sub = select(Education.candidate_id).where(
                    Education.degree.ilike(f"%{degree}%")
                )
                stmt = stmt.where(Candidate.id.in_(deg_sub))

            if min_exp is not None:
                stmt = stmt.where(Candidate.years_of_experience >= min_exp)

            # Require every selected skill filter to match
            for skill_norm in clean_skills:
                sk_sub = (
                    select(CandidateSkill.candidate_id)
                    .join(Skill, Skill.id == CandidateSkill.skill_id)
                    .where(Skill.normalized_name == skill_norm)
                )
                stmt = stmt.where(Candidate.id.in_(sk_sub))

            count_stmt = select(func.count()).select_from(stmt.subquery())
            total = session.execute(count_stmt).scalar_one()

            if clean_query and is_postgres:
                rank_expr = text(
                    "ts_rank(candidates.search_vector, websearch_to_tsquery('english', :rank_q))"
                ).bindparams(rank_q=clean_query)
                stmt = stmt.order_by(desc(rank_expr), desc(Candidate.created_at))
            else:
                stmt = stmt.order_by(desc(Candidate.created_at), asc(Candidate.full_name))

            stmt = stmt.offset((page - 1) * per_page).limit(per_page)
            rows = session.execute(stmt).scalars().all()

            return {
                "items": [c.to_dict(include_raw=False) for c in rows],
                "total": total,
                "page": page,
                "per_page": per_page,
                "pages": max(1, (total + per_page - 1) // per_page),
            }

    def get_candidate(self, candidate_id: int) -> dict[str, Any] | None:
        with self.db.session_scope() as session:
            candidate = session.get(Candidate, candidate_id)
            return candidate.to_dict(include_raw=True) if candidate else None

    def delete_candidate(self, candidate_id: int) -> bool:
        with self.db.session_scope() as session:
            candidate = session.get(Candidate, candidate_id)
            if candidate is None:
                return False
            session.delete(candidate)
            return True

    def get_stats(self) -> dict[str, Any]:
        """Compute aggregate counts for categories, top skills, and education degrees."""
        with self.db.session_scope() as session:
            total_candidates = session.execute(
                select(func.count(Candidate.id))
            ).scalar_one()
            total_skills = session.execute(select(func.count(Skill.id))).scalar_one()

            cat_rows = session.execute(
                select(Candidate.primary_category, func.count(Candidate.id))
                .group_by(Candidate.primary_category)
                .order_by(desc(func.count(Candidate.id)))
            ).all()

            skill_rows = session.execute(
                select(
                    Skill.name,
                    Skill.category,
                    func.count(distinct(CandidateSkill.candidate_id)).label("cnt"),
                )
                .join(CandidateSkill, Skill.id == CandidateSkill.skill_id)
                .group_by(Skill.id, Skill.name, Skill.category)
                .order_by(desc("cnt"), asc(Skill.name))
                .limit(20)
            ).all()

            deg_rows = session.execute(
                select(
                    Education.degree,
                    func.count(distinct(Education.candidate_id)).label("cnt"),
                )
                .where(Education.degree.is_not(None))
                .group_by(Education.degree)
                .order_by(desc("cnt"))
            ).all()

            return {
                "total_candidates": total_candidates,
                "total_unique_skills": total_skills,
                "categories": [{"name": name, "count": cnt} for name, cnt in cat_rows],
                "top_skills": [
                    {"name": name, "category": cat, "count": cnt}
                    for name, cat, cnt in skill_rows
                ],
                "degrees": [{"name": name, "count": cnt} for name, cnt in deg_rows],
            }

    def export_csv(self) -> str:
        """Export all stored candidates as a CSV string."""
        with self.db.session_scope() as session:
            candidates = (
                session.execute(select(Candidate).order_by(desc(Candidate.created_at)))
                .scalars()
                .all()
            )
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(
                [
                    "ID",
                    "Full Name",
                    "Email",
                    "Phone",
                    "Location",
                    "Category",
                    "Years of Experience",
                    "Skills",
                    "Education",
                    "Source File",
                ]
            )
            for c in candidates:
                skills_str = ", ".join(
                    sorted(cs.skill.name for cs in c.candidate_skills if cs.skill)
                )
                edu_str = "; ".join(
                    " - ".join(
                        p for p in (e.degree, e.field_of_study, e.institution) if p
                    )
                    for e in c.educations
                )
                writer.writerow(
                    [
                        c.id,
                        c.full_name,
                        c.email or "",
                        c.phone or "",
                        c.location or "",
                        c.primary_category,
                        c.years_of_experience or "",
                        skills_str,
                        edu_str,
                        c.source_filename,
                    ]
                )
            return output.getvalue()
