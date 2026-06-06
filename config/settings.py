"""Accio platform configuration."""
from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Central configuration loaded from .env file."""

    # LLM
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    llm_model: str = "anthropic/claude-sonnet-4-20250514"
    llm_temperature: float = 0.3
    llm_max_tokens: int = 4096

    # Beehiiv
    beehiiv_api_key: str = ""
    beehiiv_publication_id: str = ""
    beehiiv_base_url: str = "https://api.beehiiv.com/v2"

    # Google / market data
    google_api_key: str = ""

    # Social
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_username: str = ""
    reddit_password: str = ""
    linkedin_access_token: str = ""
    twitter_bearer_token: str = ""

    # Database
    database_url: str = "sqlite:///accio.db"

    # Email alerts
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    alert_recipients: str = ""

    # Scheduling
    timezone: str = "America/New_York"

    # Dashboard. Must be set in .env for login protection.
    dashboard_port: int = 8501
    dashboard_password: str = ""

    # Paths
    data_dir: Path = Path("data")
    output_dir: Path = Path("output")
    feedback_dir: Path = Path("feedback")
    templates_dir: Path = Path("templates")
    log_dir: Path = Path("logs")

    # Pipeline
    confidence_threshold: float = 0.7
    max_signals_per_newsletter: int = 7
    max_signals_midweek: int = 3
    max_signals_deep_dive: int = 1
    min_signal_quality_score: float = 0.35
    max_ranked_signals_for_agents: int = 30

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()

for d in [settings.data_dir, settings.output_dir, settings.feedback_dir, settings.templates_dir, settings.log_dir]:
    d.mkdir(parents=True, exist_ok=True)
