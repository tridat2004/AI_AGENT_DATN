from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ai-assignment-agent"
    app_env: str = "development"
    port: int = 8001
    openai_api_key: SecretStr
    openai_model: str = "gpt-5.4-mini"
    openai_summary_max_output_tokens: int = 700
    openai_project_risk_max_output_tokens: int = 700
    openai_task_risk_max_output_tokens: int = 400
    openai_cache_ttl_seconds: float = 300.0
    openai_cache_max_entries: int = 200
    default_skill_weight: float = 0.5
    default_availability_weight: float = 0.3
    default_velocity_weight: float = 0.2
    openai_timeout_seconds: float = 30.0
    openai_max_retries: int = 1
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
