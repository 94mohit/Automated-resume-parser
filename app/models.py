from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base declarative class for SQLAlchemy ORM models."""


JSONType = JSON().with_variant(JSONB, "postgresql")


class Candidate(Base):
    """Parsed candidate profile extracted from a resume document."""

    __tablename__ = "candidates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    linkedin_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    github_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    primary_category: Mapped[str] = mapped_column(
        String(128), nullable=False, default="General", index=True
    )
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    years_of_experience: Mapped[float | None] = mapped_column(Float, nullable=True)

    source_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(16), nullable=False)
    file_hash: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    parsed_payload: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    candidate_skills: Mapped[list["CandidateSkill"]] = relationship(
        back_populates="candidate",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    educations: Mapped[list["Education"]] = relationship(
        back_populates="candidate",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    experiences: Mapped[list["Experience"]] = relationship(
        back_populates="candidate",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def to_dict(self, include_raw: bool = False) -> dict[str, Any]:
        """Serialize candidate record into JSON-friendly dictionary."""
        skills_by_category: dict[str, list[str]] = {}
        flat_skills: list[dict[str, Any]] = []
        for cs in self.candidate_skills:
            if cs.skill is None:
                continue
            skills_by_category.setdefault(cs.skill.category, []).append(cs.skill.name)
            flat_skills.append(
                {
                    "name": cs.skill.name,
                    "category": cs.skill.category,
                    "confidence": float(cs.confidence),
                }
            )

        for cat in skills_by_category:
            skills_by_category[cat].sort()

        data: dict[str, Any] = {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "phone": self.phone,
            "location": self.location,
            "linkedin_url": self.linkedin_url,
            "github_url": self.github_url,
            "primary_category": self.primary_category,
            "summary": self.summary,
            "years_of_experience": self.years_of_experience,
            "source_filename": self.source_filename,
            "file_type": self.file_type,
            "skills": sorted(flat_skills, key=lambda x: (x["category"], x["name"])),
            "skills_by_category": skills_by_category,
            "educations": [edu.to_dict() for edu in self.educations],
            "experiences": [exp.to_dict() for exp in self.experiences],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_raw:
            data["raw_text"] = self.raw_text
            data["parsed_payload"] = self.parsed_payload
        return data


class Skill(Base):
    """Canonical skill entity grouped by technical/domain category."""

    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    normalized_name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    category: Mapped[str] = mapped_column(String(128), nullable=False, default="Other", index=True)

    candidate_links: Mapped[list["CandidateSkill"]] = relationship(
        back_populates="skill", cascade="all, delete-orphan"
    )


class CandidateSkill(Base):
    """Association between a candidate and an extracted skill."""

    __tablename__ = "candidate_skills"
    __table_args__ = (UniqueConstraint("candidate_id", "skill_id", name="uq_candidate_skill"),)

    candidate_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("candidates.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True
    )
    confidence: Mapped[float] = mapped_column(Numeric(3, 2), nullable=False, default=1.00)

    candidate: Mapped["Candidate"] = relationship(back_populates="candidate_skills")
    skill: Mapped["Skill"] = relationship(back_populates="candidate_links", lazy="joined")


class Education(Base):
    """Structured education entry extracted from a candidate resume."""

    __tablename__ = "educations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    candidate_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    degree: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    field_of_study: Mapped[str | None] = mapped_column(String(255), nullable=True)
    institution: Mapped[str | None] = mapped_column(String(255), nullable=True)
    graduation_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    date_range: Mapped[str | None] = mapped_column(String(64), nullable=True)
    gpa: Mapped[str | None] = mapped_column(String(32), nullable=True)
    raw_entry: Mapped[str | None] = mapped_column(Text, nullable=True)

    candidate: Mapped["Candidate"] = relationship(back_populates="educations")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "degree": self.degree,
            "field_of_study": self.field_of_study,
            "institution": self.institution,
            "graduation_year": self.graduation_year,
            "date_range": self.date_range,
            "gpa": self.gpa,
            "raw_entry": self.raw_entry,
        }


class Experience(Base):
    """Structured work experience entry extracted from a candidate resume."""

    __tablename__ = "experiences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    candidate_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    company: Mapped[str | None] = mapped_column(String(255), nullable=True)
    date_range: Mapped[str | None] = mapped_column(String(64), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    candidate: Mapped["Candidate"] = relationship(back_populates="experiences")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "company": self.company,
            "date_range": self.date_range,
            "description": self.description,
        }
