"""Entry point to launch the Automated Resume Parser Flask server."""

import argparse
import os
import sys

from app import create_app
from app.config import Config


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Automated Resume Parser server.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5000, help="Bind port (default: 5000)")
    parser.add_argument(
        "--sqlite",
        action="store_true",
        help="Use local SQLite file (resume_parser.db) when PostgreSQL is unavailable.",
    )
    parser.add_argument("--debug", action="store_true", help="Enable Flask debug reloader")
    args = parser.parse_args()

    if args.sqlite:
        os.environ["DATABASE_URL"] = "sqlite:///resume_parser.db"

    class RuntimeConfig(Config):
        DATABASE_URL = os.getenv("DATABASE_URL", Config.DATABASE_URL)

    try:
        app = create_app(RuntimeConfig)
    except Exception as exc:
        print(
            f"[ERROR] Could not initialize database ({RuntimeConfig.DATABASE_URL}): {exc}\n"
            "Tip: Start PostgreSQL via 'docker compose up -d postgres' or pass '--sqlite' "
            "for a local SQLite preview.",
            file=sys.stderr,
        )
        sys.exit(1)

    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
