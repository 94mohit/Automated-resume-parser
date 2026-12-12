"""spaCy + rule-based NLP resume parser for structured candidate extraction."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from functools import lru_cache
from typing import Any

import spacy
from spacy.language import Language
from spacy.matcher import PhraseMatcher

from app.parsers.taxonomy import (
    CASE_SENSITIVE_SHORT_SKILLS,
    DEGREE_PATTERNS,
    INSTITUTION_KEYWORDS,
    ROLE_CATEGORY_KEYWORDS,
    SECTION_ALIASES,
    SKILL_ALIASES,
    SKILL_CATEGORIES,
)

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(
    r"(?:(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4})"
)
LINKEDIN_RE = re.compile(
    r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_.-]+/?", re.IGNORECASE
)
GITHUB_RE = re.compile(
    r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_.-]+/?", re.IGNORECASE
)
GPA_RE = re.compile(r"\b(?:GPA|CGPA)\s*:?\s*(\d\.\d{1,2}(?:\s*/\s*\d\.\d{1,2})?)", re.IGNORECASE)
YEAR_RANGE_RE = re.compile(
    r"\b((?:19|20)\d{2})\s*(?:-|to|–|—)\s*((?:19|20)\d{2}|present|current|now)\b",
    re.IGNORECASE,
)
SINGLE_YEAR_RE = re.compile(r"\b((?:19|20)\d{2})\b")
CITY_STATE_RE = re.compile(
    r"\b([A-Z][a-zA-Z.\s]{1,30},\s*(?:[A-Z]{2}|[A-Z][a-zA-Z\s]{2,25}))\b"
)

HEADER_NOISE_WORDS = {
    "resume",
    "curriculum vitae",
    "cv",
    "profile",
    "summary",
    "contact",
    "email",
    "phone",
    "linkedin",
    "github",
    "portfolio",
}


@dataclass
class ExtractedSkill:
    name: str
    category: str
    confidence: float = 1.0


@dataclass
class ExtractedEducation:
    degree: str | None = None
    field_of_study: str | None = None
    institution: str | None = None
    graduation_year: int | None = None
    date_range: str | None = None
    gpa: str | None = None
    raw_entry: str = ""


@dataclass
class ExtractedExperience:
    title: str | None = None
    company: str | None = None
    date_range: str | None = None
    description: str | None = None


@dataclass
class ParsedResume:
    full_name: str
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    primary_category: str = "General"
    summary: str | None = None
    years_of_experience: float | None = None
    skills: list[ExtractedSkill] = field(default_factory=list)
    educations: list[ExtractedEducation] = field(default_factory=list)
    experiences: list[ExtractedExperience] = field(default_factory=list)
    sections: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "full_name": self.full_name,
            "email": self.email,
            "phone": self.phone,
            "location": self.location,
            "linkedin_url": self.linkedin_url,
            "github_url": self.github_url,
            "primary_category": self.primary_category,
            "summary": self.summary,
            "years_of_experience": self.years_of_experience,
            "skills": [asdict(s) for s in self.skills],
            "educations": [asdict(e) for e in self.educations],
            "experiences": [asdict(ex) for ex in self.experiences],
            "sections": self.sections,
        }


@lru_cache(maxsize=4)
def load_spacy_pipeline(model_name: str = "en_core_web_sm") -> tuple[Language, bool]:
    """Load spaCy model, falling back to blank English pipeline if model isn't installed."""
    try:
        nlp = spacy.load(model_name)
        return nlp, True
    except OSError:
        nlp = spacy.blank("en")
        return nlp, False


class ResumeParser:
    """Extracts and categorizes structured candidate information using spaCy and NLP rules."""

    def __init__(self, model_name: str = "en_core_web_sm") -> None:
        self.nlp, self.has_statistical_model = load_spacy_pipeline(model_name)
        self.skill_matcher = self._build_skill_matcher()

    def _build_skill_matcher(self) -> PhraseMatcher:
        matcher = PhraseMatcher(self.nlp.vocab, attr="LOWER")
        for alias in SKILL_ALIASES:
            matcher.add(alias, [self.nlp.make_doc(alias)])
        return matcher

    def parse(self, raw_text: str, filename_hint: str = "") -> ParsedResume:
        """Parse extracted resume text into structured candidate details."""
        doc = self.nlp(raw_text)
        sections = self._segment_sections(raw_text)
        header_text = sections.get("header", "\n".join(raw_text.splitlines()[:10]))

        full_name = self._extract_name(header_text, doc, filename_hint)
        email = self._extract_first(EMAIL_RE, raw_text)
        phone = self._extract_first(PHONE_RE, raw_text)
        linkedin_url = self._normalize_url(self._extract_first(LINKEDIN_RE, raw_text))
        github_url = self._normalize_url(self._extract_first(GITHUB_RE, raw_text))
        location = self._extract_location(header_text)

        skills = self._extract_skills(raw_text, doc, sections.get("skills", ""))
        educations = self._extract_educations(sections.get("education", ""), raw_text)
        experiences, years_exp = self._extract_experiences(sections.get("experience", ""), raw_text)
        summary = self._extract_summary(sections.get("summary", ""), raw_text)
        primary_category = self._categorize_candidate(skills, experiences, summary, raw_text)

        return ParsedResume(
            full_name=full_name,
            email=email,
            phone=phone,
            location=location,
            linkedin_url=linkedin_url,
            github_url=github_url,
            primary_category=primary_category,
            summary=summary,
            years_of_experience=years_exp,
            skills=skills,
            educations=educations,
            experiences=experiences,
            sections=sections,
        )

    @staticmethod
    def _extract_first(pattern: re.Pattern[str], text: str) -> str | None:
        match = pattern.search(text)
        return match.group(0).strip() if match else None

    @staticmethod
    def _normalize_url(url: str | None) -> str | None:
        if not url:
            return None
        if not url.lower().startswith(("http://", "https://")):
            return f"https://{url}"
        return url

    def _segment_sections(self, text: str) -> dict[str, str]:
        """Group resume lines into canonical sections (header, summary, skills, education, etc.)."""
        sections: dict[str, list[str]] = {"header": []}
        current_section = "header"

        alias_lookup: dict[str, str] = {}
        for canonical, aliases in SECTION_ALIASES.items():
            for alias in aliases:
                alias_lookup[alias] = canonical

        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                sections.setdefault(current_section, []).append("")
                continue

            normalized_heading = re.sub(r"[:|\-_=•]+$", "", stripped).strip().lower()
            if len(normalized_heading) <= 40 and normalized_heading in alias_lookup:
                current_section = alias_lookup[normalized_heading]
                sections.setdefault(current_section, [])
                continue

            # Support inline headings like "Skills: Python, Flask, PostgreSQL"
            inline_match = re.match(r"^([A-Za-z &/]{3,30}):\s+(.+)$", stripped)
            if inline_match:
                prefix = inline_match.group(1).strip().lower()
                remainder = inline_match.group(2).strip()
                if prefix in alias_lookup:
                    current_section = alias_lookup[prefix]
                    sections.setdefault(current_section, []).append(remainder)
                    continue

            sections.setdefault(current_section, []).append(stripped)

        return {k: "\n".join(v).strip() for k, v in sections.items() if "\n".join(v).strip()}

    def _extract_name(self, header_text: str, doc: Any, filename_hint: str) -> str:
        """Extract candidate full name using spaCy PERSON NER + header line heuristics."""
        header_lines = [ln.strip() for ln in header_text.splitlines() if ln.strip()]

        # 1. Check top header lines for clean human name format first
        for line in header_lines[:5]:
            # Strip contact fragments if present on the same line (e.g. DOCX table row)
            candidate_part = re.split(r"[|•·]", line)[0].strip()
            lowered = candidate_part.lower()
            if not candidate_part or any(w in lowered for w in HEADER_NOISE_WORDS):
                continue
            if EMAIL_RE.search(candidate_part) or PHONE_RE.search(candidate_part):
                continue
            if "http" in lowered or ".com" in lowered or any(ch.isdigit() for ch in candidate_part):
                continue

            tokens = candidate_part.split()
            if 2 <= len(tokens) <= 4 and all(
                re.match(r"^[A-Za-z][A-Za-z'.-]*$", tok) for tok in tokens
            ):
                # Avoid classifying role titles like "Senior Software Engineer" as a name
                role_words = {
                    "engineer",
                    "developer",
                    "scientist",
                    "manager",
                    "analyst",
                    "architect",
                    "consultant",
                    "intern",
                    "specialist",
                    "director",
                    "lead",
                    "senior",
                    "junior",
                    "software",
                    "data",
                }
                if not any(tok.lower() in role_words for tok in tokens):
                    return candidate_part.title() if candidate_part.isupper() else candidate_part

        # 2. Try spaCy PERSON entities in the top portion of the document
        if self.has_statistical_model:
            header_doc = self.nlp("\n".join(header_lines[:8]))
            for ent in header_doc.ents:
                if ent.label_ == "PERSON":
                    clean = re.sub(r"\s+", " ", ent.text).strip()
                    if 2 <= len(clean.split()) <= 4 and not any(ch.isdigit() for ch in clean):
                        return clean

            for ent in doc.ents:
                if ent.label_ == "PERSON":
                    clean = re.sub(r"\s+", " ", ent.text).strip()
                    if 2 <= len(clean.split()) <= 4 and not any(ch.isdigit() for ch in clean):
                        return clean

        # 3. Fallback to cleaned filename
        if filename_hint:
            stem = re.sub(r"[_-]+", " ", filename_hint.rsplit(".", 1)[0])
            stem = re.sub(r"\b(resume|cv)\b", "", stem, flags=re.IGNORECASE).strip()
            if stem:
                return stem.title()

        return "Unknown Candidate"

    def _extract_location(self, header_text: str) -> str | None:
        """Extract city/state or city/country from resume header."""
        # Prefer explicit City, ST / City, Country patterns in header
        for line in header_text.splitlines()[:8]:
            if EMAIL_RE.search(line) or "linkedin.com" in line.lower() or "github.com" in line.lower():
                segments = [seg.strip() for seg in re.split(r"[|•·]", line)]
            else:
                segments = [line.strip()]
            for seg in segments:
                match = CITY_STATE_RE.search(seg)
                if match:
                    candidate = match.group(1).strip()
                    if len(candidate) <= 45 and not any(
                        w in candidate.lower() for w in ("university", "college", "inc", "llc")
                    ):
                        return candidate

        if self.has_statistical_model:
            header_doc = self.nlp(header_text)
            gpes = [ent.text.strip() for ent in header_doc.ents if ent.label_ == "GPE"]
            if len(gpes) >= 2:
                return f"{gpes[0]}, {gpes[1]}"
            if gpes:
                return gpes[0]
        return None

    def _extract_skills(self, raw_text: str, doc: Any, skills_section: str) -> list[ExtractedSkill]:
        """Extract and categorize skills using spaCy PhraseMatcher + contextual regex guards."""
        found: dict[str, ExtractedSkill] = {}
        skills_section_lower = skills_section.lower()

        matches = self.skill_matcher(doc)
        for match_id, start, end in matches:
            alias = self.nlp.vocab.strings[match_id]
            canonical = SKILL_ALIASES.get(alias)
            if not canonical:
                continue

            span = doc[start:end]
            # Enforce token-boundary safety for very short aliases (e.g., js, ts, ml, c#)
            prev_char = raw_text[span.start_char - 1] if span.start_char > 0 else " "
            next_char = raw_text[span.end_char] if span.end_char < len(raw_text) else " "
            if prev_char.isalnum() or next_char.isalnum():
                continue

            confidence = 1.0 if canonical.lower() in skills_section_lower else 0.90
            existing = found.get(canonical)
            if existing is None or confidence > existing.confidence:
                found[canonical] = ExtractedSkill(
                    name=canonical,
                    category=SKILL_CATEGORIES.get(canonical, "Other"),
                    confidence=confidence,
                )

        # Careful case-sensitive matching for single-token languages ("C", "R", "Go")
        for token_literal, canonical in CASE_SENSITIVE_SHORT_SKILLS.items():
            pattern = re.compile(
                rf"(?<![A-Za-z0-9_+#.]){re.escape(token_literal)}(?![A-Za-z0-9_+#.])"
            )
            search_target = skills_section if skills_section else raw_text
            if pattern.search(search_target):
                found[canonical] = ExtractedSkill(
                    name=canonical,
                    category=SKILL_CATEGORIES.get(canonical, "Programming Languages"),
                    confidence=0.95 if skills_section else 0.80,
                )

        # Also handle "C++" and "C#" explicitly since '+' and '#' can split differently in tokenizers
        for sym_pattern, canonical in (
            (r"(?<![A-Za-z0-9])C\+\+(?![A-Za-z0-9])", "C++"),
            (r"(?<![A-Za-z0-9])C#(?![A-Za-z0-9])", "C#"),
            (r"(?<![A-Za-z0-9])\.NET(?![A-Za-z0-9])", "ASP.NET"),
            (r"(?<![A-Za-z0-9])CI/CD(?![A-Za-z0-9])", "CI/CD"),
        ):
            if re.search(sym_pattern, raw_text, re.IGNORECASE):
                found[canonical] = ExtractedSkill(
                    name=canonical,
                    category=SKILL_CATEGORIES.get(canonical, "Other"),
                    confidence=1.0,
                )

        return sorted(found.values(), key=lambda s: (s.category, s.name))

    def _extract_educations(self, edu_section: str, raw_text: str) -> list[ExtractedEducation]:
        """Extract structured education entries (degree, field, institution, year, GPA)."""
        target_text = edu_section.strip()
        if not target_text:
            # Scan lines mentioning degrees or universities across full resume
            candidate_lines = [
                ln
                for ln in raw_text.splitlines()
                if self._match_degree(ln)
                or any(kw in ln.lower() for kw in INSTITUTION_KEYWORDS)
            ]
            target_text = "\n".join(candidate_lines)

        if not target_text:
            return []

        # Group lines into individual education entries
        entries: list[list[str]] = []
        current: list[str] = []
        for line in target_text.splitlines():
            stripped = line.strip()
            if not stripped:
                if current:
                    entries.append(current)
                    current = []
                continue

            line_has_degree = bool(self._match_degree(stripped))
            line_has_inst = any(kw in stripped.lower() for kw in INSTITUTION_KEYWORDS)
            cur_has_degree = any(self._match_degree(c) for c in current)
            cur_has_inst = any(any(kw in c.lower() for kw in INSTITUTION_KEYWORDS) for c in current)

            starts_new_entry = (
                (cur_has_degree and line_has_degree)
                or (cur_has_inst and line_has_inst and cur_has_degree)
                or (len(current) >= 2 and (line_has_degree or line_has_inst))
            )
            if current and starts_new_entry:
                entries.append(current)
                current = [stripped]
            else:
                current.append(stripped)
        if current:
            entries.append(current)

        results: list[ExtractedEducation] = []
        for block_lines in entries:
            block = " | ".join(block_lines)
            degree, degree_span = self._match_degree_with_span(block)
            institution = self._extract_institution(block_lines)
            field_of_study = self._extract_field_of_study(block, degree_span)
            date_range, grad_year = self._extract_dates(block)
            gpa = self._extract_gpa(block)

            if degree or institution:
                results.append(
                    ExtractedEducation(
                        degree=degree,
                        field_of_study=field_of_study,
                        institution=institution,
                        graduation_year=grad_year,
                        date_range=date_range,
                        gpa=gpa,
                        raw_entry="\n".join(block_lines),
                    )
                )

        return results

    @staticmethod
    def _match_degree(text: str) -> str | None:
        for pattern, label in DEGREE_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return label
        return None

    @staticmethod
    def _match_degree_with_span(text: str) -> tuple[str | None, str | None]:
        for pattern, label in DEGREE_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return label, match.group(0)
        return None, None

    def _extract_institution(self, lines: list[str]) -> str | None:
        for line in lines:
            clean_parts = [p.strip() for p in re.split(r"[|•·]", line)]
            for part in clean_parts:
                if any(kw in part.lower() for kw in INSTITUTION_KEYWORDS):
                    # Strip trailing years or GPA from institution string
                    cleaned = YEAR_RANGE_RE.sub("", part)
                    cleaned = SINGLE_YEAR_RE.sub("", cleaned)
                    cleaned = GPA_RE.sub("", cleaned)
                    cleaned = re.sub(r"[-–—,|]+\s*$", "", cleaned).strip()
                    if cleaned:
                        return cleaned

        if self.has_statistical_model:
            doc = self.nlp(" ".join(lines))
            for ent in doc.ents:
                if ent.label_ == "ORG":
                    return ent.text.strip()
        return None

    @staticmethod
    def _extract_field_of_study(block: str, degree_span: str | None) -> str | None:
        if degree_span:
            escaped = re.escape(degree_span)
            match = re.search(
                rf"{escaped}\s*(?:in|of|,|-)?\s*([A-Za-z &/]+?)(?=\s*(?:\||,|;|\d{{4}}|GPA|at\b|from\b|$))",
                block,
                re.IGNORECASE,
            )
            if match:
                field_text = match.group(1).strip(" ,.-|")
                # Ensure we didn't capture the institution name itself
                if field_text and not any(kw in field_text.lower() for kw in INSTITUTION_KEYWORDS):
                    return field_text
        return None

    @staticmethod
    def _extract_dates(text: str) -> tuple[str | None, int | None]:
        range_match = YEAR_RANGE_RE.search(text)
        if range_match:
            start_y, end_y = range_match.group(1), range_match.group(2)
            grad_year = int(end_y) if end_y.isdigit() else None
            return f"{start_y} - {end_y.title()}", grad_year
        years = SINGLE_YEAR_RE.findall(text)
        if years:
            latest = max(int(y) for y in years)
            return str(latest), latest
        return None, None

    @staticmethod
    def _extract_gpa(text: str) -> str | None:
        match = GPA_RE.search(text)
        return match.group(1).replace(" ", "") if match else None

    def _extract_experiences(
        self, exp_section: str, raw_text: str
    ) -> tuple[list[ExtractedExperience], float | None]:
        """Extract experience entries and estimate total years of experience."""
        if not exp_section:
            return [], self._estimate_years_from_ranges(raw_text)

        entries: list[ExtractedExperience] = []
        blocks = [b.strip() for b in re.split(r"\n\s*\n", exp_section) if b.strip()]
        if len(blocks) == 1:
            # Split by lines containing date ranges if no blank lines separate entries
            split_blocks: list[list[str]] = []
            cur: list[str] = []
            for ln in exp_section.splitlines():
                if cur and YEAR_RANGE_RE.search(ln) and not ln.startswith("- "):
                    split_blocks.append(cur)
                    cur = [ln]
                else:
                    cur.append(ln)
            if cur:
                split_blocks.append(cur)
            blocks = ["\n".join(b) for b in split_blocks]

        for block in blocks:
            lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
            if not lines:
                continue
            header_line = lines[0]
            date_match = YEAR_RANGE_RE.search(block)
            date_range = (
                f"{date_match.group(1)} - {date_match.group(2).title()}" if date_match else None
            )

            cleaned_header = YEAR_RANGE_RE.sub("", header_line).strip(" |-–—,")
            title, company = self._split_title_company(cleaned_header, lines[1:2])
            bullets = [ln.lstrip("- ").strip() for ln in lines[1:] if ln.startswith("- ")]
            description = "\n".join(bullets) if bullets else ("\n".join(lines[1:]) or None)

            if title or company or description:
                entries.append(
                    ExtractedExperience(
                        title=title,
                        company=company,
                        date_range=date_range,
                        description=description,
                    )
                )

        years = self._estimate_years_from_ranges(exp_section)
        return entries, years

    @staticmethod
    def _split_title_company(header_line: str, next_lines: list[str]) -> tuple[str | None, str | None]:
        for sep in (" at ", " | ", " — ", " - ", " @ "):
            if sep in header_line:
                left, right = header_line.split(sep, 1)
                return left.strip() or None, right.strip() or None
        if "," in header_line:
            left, right = header_line.split(",", 1)
            return left.strip() or None, right.strip() or None
        company = next_lines[0] if next_lines and not next_lines[0].startswith("- ") else None
        return header_line or None, company

    @staticmethod
    def _estimate_years_from_ranges(text: str) -> float | None:
        explicit = re.search(r"\b(\d+(?:\.\d+)?)\+?\s+years?\s+of\s+experience\b", text, re.I)
        if explicit:
            return round(float(explicit.group(1)), 1)

        current_year = datetime.now().year
        total_years = 0
        for start_str, end_str in YEAR_RANGE_RE.findall(text):
            start = int(start_str)
            end = current_year if not end_str.isdigit() else int(end_str)
            if 1970 <= start <= current_year and start <= end <= current_year + 1:
                total_years += max(1, end - start)
        return float(min(total_years, 45)) if total_years > 0 else None

    @staticmethod
    def _extract_summary(summary_section: str, raw_text: str) -> str | None:
        if summary_section:
            cleaned = re.sub(r"\s+", " ", summary_section).strip()
            return cleaned[:600]
        # Fallback: take first non-contact descriptive sentence if available
        for line in raw_text.splitlines()[2:12]:
            stripped = line.strip()
            if len(stripped) > 60 and not EMAIL_RE.search(stripped) and not PHONE_RE.search(stripped):
                return stripped[:600]
        return None

    @staticmethod
    def _categorize_candidate(
        skills: list[ExtractedSkill],
        experiences: list[ExtractedExperience],
        summary: str | None,
        raw_text: str,
    ) -> str:
        """Assign primary engineering/domain category based on weighted skills and titles."""
        scores: dict[str, float] = {cat: 0.0 for cat in ROLE_CATEGORY_KEYWORDS}
        skill_names = {s.name.lower() for s in skills}
        context_text = " ".join(
            [
                summary or "",
                " ".join(ex.title or "" for ex in experiences),
                raw_text[:1500],
            ]
        ).lower()

        for category, weights in ROLE_CATEGORY_KEYWORDS.items():
            for keyword, weight in weights.items():
                if keyword in skill_names:
                    scores[category] += weight
                elif re.search(rf"\b{re.escape(keyword)}\b", context_text):
                    scores[category] += weight

        # If both frontend and backend signals are strong, classify as Full-Stack Engineering
        if (
            scores["Backend Engineering"] >= 4.0
            and scores["Frontend Engineering"] >= 4.0
            and scores["Full-Stack Engineering"] < 5.0
        ):
            scores["Full-Stack Engineering"] += (
                scores["Backend Engineering"] + scores["Frontend Engineering"]
            ) * 0.6

        best_category, best_score = max(scores.items(), key=lambda kv: kv[1])
        return best_category if best_score > 0 else "General"
