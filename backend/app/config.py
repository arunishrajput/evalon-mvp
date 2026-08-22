"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings. Every value comes from the environment."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    log_level: str = "INFO"
    debug: bool = True

    ollama_base_url: str = "http://host.docker.internal:11434"
    embed_coexist: bool = True
    llm_provider: str = "real"

    postgres_user: str = "evalon"
    postgres_password: str = "changeme"
    postgres_db: str = "evalon"
    postgres_host: str = "postgres"
    postgres_port: int = 5432
    database_url: str = "postgresql+asyncpg://evalon:changeme@postgres:5432/evalon"
    db_pool_size: int = 5
    db_max_overflow: int = 10

    redis_url: str = "redis://redis:6379/0"

    jwt_secret_key: str = "changeme"
    jwt_algorithm: str = "HS256"
    jwt_expire_hours: int = 24

    cors_origins: str = "http://localhost:3000"

    health_check_timeout_seconds: float = 2.0

    workspace_root: str = "/workspace/repos"
    max_repo_files: int = 5000
    clone_timeout_seconds: int = 120
    max_binary_file_mb: int = 1
    github_api_timeout_seconds: float = 5.0

    enable_semgrep: bool = False
    semgrep_timeout_seconds: int = 60
    semgrep_rules_dir: str = "rules"
    complexity_threshold: int = 10
    max_code_samples: int = 5
    max_sample_lines: int = 500
    prompt_budget_tokens: int = 2048

    agent_timeout_seconds: float = 90.0
    model_lock_timeout_seconds: float = 300.0

    @property
    def cors_origins_list(self) -> list[str]:
        """Split the comma-separated CORS_ORIGINS env value into a list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return the cached Settings instance."""
    return Settings()
