"""Settings: settings.toml for behaviour, .env for secrets, environment variables win."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

SOLUTION_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SOLUTION_DIR.parent
SETTINGS_FILE = SOLUTION_DIR / "config" / "settings.toml"


def load_env() -> None:
    """Load solution/.env (if present) without overriding variables already set."""
    try:
        from dotenv import load_dotenv
    except ImportError:  # python-dotenv comes with gaik; keep working without it
        return
    load_dotenv(SOLUTION_DIR / ".env", override=False)


@dataclass(frozen=True)
class Settings:
    provider: str
    prompt_version: str
    confidence_threshold: float
    company_name: str
    own_domains: tuple[str, ...]
    brand_tokens: tuple[str, ...]
    security_contact: str
    routing_list: Path
    customer_list: Path
    outage_template: Path
    sample_inputs: Path
    crm_database: Path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    load_env()
    raw = tomllib.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    paths = {k: REPO_ROOT / v for k, v in raw["paths"].items()}
    return Settings(
        provider=os.getenv("LLM_PROVIDER", raw["llm"]["provider"]).strip().lower(),
        prompt_version=raw["llm"]["prompt_version"],
        confidence_threshold=float(
            os.getenv("UC10_CONFIDENCE_THRESHOLD", raw["routing"]["confidence_threshold"])
        ),
        company_name=raw["company"]["name"],
        own_domains=tuple(d.lower() for d in raw["company"]["own_domains"]),
        brand_tokens=tuple(t.lower() for t in raw["company"]["brand_tokens"]),
        security_contact=raw["company"]["security_contact"],
        **paths,
    )
