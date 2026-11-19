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

    # PostgreSQL (benchmark only)
    postgres_user: str = "benchmark"
    postgres_password: str = "benchmark"
    postgres_db: str = "esco_benchmark"
    postgres_host: str = "postgres"
    postgres_port: int = 5432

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
    )

    @property
    def neo4j_username(self) -> str:
        """Parse username from NEO4J_AUTH (format: 'username/password')."""
        return self.neo4j_auth.split("/")[0]

    @property
    def neo4j_password(self) -> str:
        """Parse password from NEO4J_AUTH (format: 'username/password')."""
        return self.neo4j_auth.split("/")[1]

    @property
    def postgres_dsn(self) -> str:
        """Build a PostgreSQL DSN string from individual settings."""
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


# Single shared instance — imported by other modules as: from app.config import settings
settings = Settings()
