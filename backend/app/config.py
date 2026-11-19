"""
Application configuration loaded from environment variables.

We use pydantic-settings so that:
- All settings have types and defaults.
- Missing required settings raise a clear error at startup.
- Settings can be overridden by a .env file or real environment variables.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Neo4j connection
    neo4j_uri: str = "bolt://neo4j:7687"
    neo4j_auth: str = "neo4j/skillsgraph"

    # (No PostgreSQL settings: the API does not use PostgreSQL. Only the benchmark
    # scripts on the host do, and they read their own environment variables.)

    # Co-occurrence thresholds for "related skills" (ADR-004, chosen from the real
    # distribution in Phase 2): a pair counts as related when the skills share at least
    # `min_shared` occupations AND their Jaccard score is at least `min_jaccard`.
    cooccurrence_min_shared: int = 2
    cooccurrence_min_jaccard: float = 0.2

    # API metadata
    api_version: str = "0.1.0"
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        # The .env file is shared with Docker Compose and the host scripts, so it holds
        # keys the API does not know (POSTGRES_*, NEO4J_URI_LOCAL, ...). Ignore them;
        # the default ("forbid") made `app.config` crash when such a .env was present.
        extra="ignore",
    )

    @property
    def neo4j_username(self) -> str:
        """Parse username from NEO4J_AUTH (format: 'username/password')."""
        return self.neo4j_auth.split("/")[0]

    @property
    def neo4j_password(self) -> str:
        """Parse password from NEO4J_AUTH (format: 'username/password')."""
        return self.neo4j_auth.split("/")[1]


# Single shared instance — imported by other modules as: from app.config import settings
settings = Settings()
