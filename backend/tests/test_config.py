"""
Settings must load from the project's own .env template.

Regression test: with pydantic-settings' default `extra="forbid"`, a .env copied from
.env.example (as the README says) made `app.config` crash on keys meant for Docker
Compose or the host scripts (POSTGRES_*, NEO4J_URI_LOCAL, ...).
"""

import shutil
from pathlib import Path

import pytest

from app.config import Settings

ENV_EXAMPLE = Path(__file__).resolve().parents[2] / ".env.example"


def test_settings_accept_the_env_example(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Real environment variables take precedence over the .env file (that is how
    # Docker Compose configures the API). CI sets e.g. NEO4J_AUTH for its test Neo4j,
    # so remove every variable that could override a setting: this test is about the FILE.
    for field in Settings.model_fields:
        monkeypatch.delenv(field.upper(), raising=False)
    env_file = tmp_path / ".env"
    shutil.copy(ENV_EXAMPLE, env_file)
    settings = Settings(_env_file=env_file)
    assert settings.neo4j_uri == "bolt://neo4j:7687"
    assert (settings.neo4j_username, settings.neo4j_password) == ("neo4j", "skillsgraph")
    assert settings.log_level == "INFO"


def test_settings_have_no_postgres_fields() -> None:
    # The API does not use PostgreSQL (Phase 11 clean-up).
    assert not any(name.startswith("postgres") for name in Settings.model_fields)
