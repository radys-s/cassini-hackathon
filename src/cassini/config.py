"""Settings loaded from `.env` (see `.env.example`). Never hard-code secrets."""

import os
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"

load_dotenv(REPO_ROOT / ".env")


def env(name: str, required: bool = True) -> str | None:
    """Return an environment variable; exit with a clear hint when a required one is missing."""
    value = os.getenv(name)
    if required and not value:
        raise SystemExit(f"Missing {name}. Copy .env.example to .env and fill it in.")
    return value
