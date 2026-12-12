"""Flask application factory for Automated Resume Parser."""

from __future__ import annotations

from pathlib import Path

from flask import Flask

from app.config import Config
from app.database import DatabaseManager
from app.parsers import ResumeParser
from app.routes import bp
from app.services import CandidateService


def create_app(config_class: type[Config] = Config, init_schema: bool = True) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).resolve().parent / "templates"),
        static_folder=str(Path(__file__).resolve().parent / "static"),
    )
    app.config.from_object(config_class)

    db_manager = DatabaseManager(app.config["DATABASE_URL"])
    if init_schema:
        db_manager.create_schema()

    resume_parser = ResumeParser(model_name=app.config["SPACY_MODEL"])
    candidate_service = CandidateService(db=db_manager, parser=resume_parser)

    app.extensions["db_manager"] = db_manager
    app.extensions["resume_parser"] = resume_parser
    app.extensions["candidate_service"] = candidate_service

    app.register_blueprint(bp)
    return app
