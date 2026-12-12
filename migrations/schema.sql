-- PostgreSQL Schema for Automated Resume Parser
-- Includes normalized tables for candidates, categorized skills, education,
-- work experience, and full-text search (GIN-indexed tsvector).

CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE IF NOT EXISTS candidates (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL,
    email VARCHAR(255),
    phone VARCHAR(64),
    location VARCHAR(255),
    linkedin_url VARCHAR(512),
    github_url VARCHAR(512),
    primary_category VARCHAR(128) NOT NULL DEFAULT 'General',
    summary TEXT,
    years_of_experience NUMERIC(4, 1),
    source_filename VARCHAR(255) NOT NULL,
    file_type VARCHAR(16) NOT NULL,
    file_hash VARCHAR(64) UNIQUE,
    raw_text TEXT NOT NULL,
    parsed_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    search_vector TSVECTOR GENERATED ALWAYS AS (
        setweight(to_tsvector('english', coalesce(full_name, '')), 'A') ||
        setweight(to_tsvector('english', coalesce(primary_category, '')), 'A') ||
        setweight(to_tsvector('english', coalesce(summary, '')), 'B') ||
        setweight(to_tsvector('english', coalesce(raw_text, '')), 'C')
    ) STORED,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS skills (
    id SERIAL PRIMARY KEY,
    name VARCHAR(128) NOT NULL UNIQUE,
    normalized_name VARCHAR(128) NOT NULL UNIQUE,
    category VARCHAR(128) NOT NULL DEFAULT 'Other'
);

CREATE TABLE IF NOT EXISTS candidate_skills (
    candidate_id INTEGER NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    skill_id INTEGER NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    confidence NUMERIC(3, 2) NOT NULL DEFAULT 1.00,
    PRIMARY KEY (candidate_id, skill_id)
);

CREATE TABLE IF NOT EXISTS educations (
    id SERIAL PRIMARY KEY,
    candidate_id INTEGER NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    degree VARCHAR(255),
    field_of_study VARCHAR(255),
    institution VARCHAR(255),
    graduation_year INTEGER,
    date_range VARCHAR(64),
    gpa VARCHAR(32),
    raw_entry TEXT
);

CREATE TABLE IF NOT EXISTS experiences (
    id SERIAL PRIMARY KEY,
    candidate_id INTEGER NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    title VARCHAR(255),
    company VARCHAR(255),
    date_range VARCHAR(64),
    description TEXT
);

-- Indexes for fast searching and filtering
CREATE INDEX IF NOT EXISTS idx_candidates_search_vector ON candidates USING GIN (search_vector);
CREATE INDEX IF NOT EXISTS idx_candidates_name_trgm ON candidates USING GIN (full_name gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_candidates_category ON candidates (primary_category);
CREATE INDEX IF NOT EXISTS idx_candidates_email ON candidates (email);
CREATE INDEX IF NOT EXISTS idx_skills_normalized ON skills (normalized_name);
CREATE INDEX IF NOT EXISTS idx_skills_category ON skills (category);
CREATE INDEX IF NOT EXISTS idx_educations_candidate ON educations (candidate_id);
CREATE INDEX IF NOT EXISTS idx_educations_degree ON educations (degree);
CREATE INDEX IF NOT EXISTS idx_experiences_candidate ON experiences (candidate_id);
