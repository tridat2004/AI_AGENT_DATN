from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ai-assignment-agent"
    app_env: str = "development"
    port: int = 8001
    # Shared with the core API, which sends it as X-API-Key. Empty: every caller is accepted (local use).
    ai_service_api_key: SecretStr | None = None
    # Which model backend serves every AI feature: hosted Gemini, or a local model through Ollama.
    llm_provider: Literal["gemini", "ollama"] = "gemini"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.8-flash"
    # Comma-separated models to switch to when the main one is rate limited, overloaded or slow.
    # Each Gemini model has its own quota.
    gemini_fallback_models: str = ""
    gemini_summary_max_output_tokens: int = 700
    gemini_project_risk_max_output_tokens: int = 700
    gemini_task_risk_max_output_tokens: int = 400
    ai_cache_ttl_seconds: float = 300.0
    ai_cache_max_entries: int = 200
    default_skill_weight: float = 0.5
    default_availability_weight: float = 0.3
    default_velocity_weight: float = 0.2
    gemini_timeout_seconds: float = 30.0
    agent_max_steps: int = 12
    agent_max_output_tokens: int = 2048
    # One-shot calls (skill import, summaries...): retries on 429/500/503, backoff doubles each time.
    llm_retries: int = 2
    llm_retry_backoff_seconds: float = 1.5
    # Cap for one call including its retries. Keep it below the 75s NestJS waits.
    llm_total_timeout_seconds: float = 60.0
    agent_rate_limit_retries: int = 2
    agent_rate_limit_backoff_seconds: float = 10.0
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b-instruct"
    ollama_timeout_seconds: float = 180.0
    ollama_num_ctx: int = 16384
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def provider_credentials(self):
        if self.llm_provider == "gemini" and not (self.gemini_api_key and self.gemini_api_key.get_secret_value()):
            raise ValueError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini")
        if self.app_env == "production" and not self.service_key:
            raise ValueError("AI_SERVICE_API_KEY is required when APP_ENV=production")
        return self

    @property
    def service_key(self) -> str:
        return self.ai_service_api_key.get_secret_value() if self.ai_service_api_key else ""

    @property
    def gemini_models(self) -> list[str]:
        """The main model first, then the fallbacks in order, without blanks or duplicates."""
        names = [self.gemini_model, *self.gemini_fallback_models.split(",")]
        return list(dict.fromkeys(name.strip() for name in names if name.strip()))

    @property
    def active_model(self) -> str:
        return self.ollama_model if self.llm_provider == "ollama" else self.gemini_model


settings = Settings()
