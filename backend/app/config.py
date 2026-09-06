"""Application configuration for Fantasy IQ."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-based application settings."""

    # Database
    DATABASE_URL: str

    SUPABASE_URL: str
    SUPABASE_ANON_KEY: str | None = None
    SUPABASE_BROWSER_KEY: str | None = None
    SUPABASE_SERVICE_ROLE_KEY: str | None = None
    SUPABASE_SECRET_KEY: str | None = None
    FANTASY_IQ_APP_URL: str = "http://localhost:3000"

    # AI Advisor
    FANTASY_IQ_AI_PROVIDER: str = "mock"
    FANTASY_IQ_AI_TIMEOUT_SECONDS: int = 30
    FANTASY_IQ_AI_CACHE_TTL_SECONDS: int = 600
    FANTASY_IQ_NEWS_CACHE_TTL_SECONDS: int = 900
    FANTASY_IQ_NEWS_FEEDS: str = (
        "https://www.espn.com/espn/rss/nfl/news,"
        "https://www.cbssports.com/rss/headlines/nfl"
    )

    # Ollama
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "llama3.2:3b"

    # OpenRouter
    OPENROUTER_API_KEY: str | None = None
    OPENROUTER_MODEL: str = "openrouter/auto"
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
    )


settings = Settings()
