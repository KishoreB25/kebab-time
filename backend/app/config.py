from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env", ".env.local", "../.env.local"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://twiggy:twiggy@localhost:5432/twiggy"
    test_database_url: str = "postgresql+psycopg://twiggy:twiggy@localhost:5433/twiggy_test"

    public_base_url: str = "http://localhost:8000"
    web_origin: str = "http://localhost:3000"

    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    llm_api_key: str = ""
    llm_model: str = "gemini-3.5-flash-lite"
    llm_price_in_per_m: float = 0.0
    llm_price_out_per_m: float = 0.0

    # Optional automatic fallback (e.g. OpenRouter when primary Gemini returns 429/5xx)
    fallback_llm_base_url: str = "https://openrouter.ai/api/v1"
    fallback_llm_api_key: str = ""
    fallback_llm_model: str = "deepseek/deepseek-v4.1-flash"
    fallback_llm_price_in_per_m: float = 0.0
    fallback_llm_price_out_per_m: float = 0.0

    @property
    def fallback_llm_enabled(self) -> bool:
        key = self.fallback_llm_api_key.strip()
        return bool(
            key
            and not key.startswith("replace-")
            and self.fallback_llm_base_url.strip()
            and self.fallback_llm_model.strip()
        )

    confirm_ttl_seconds: int = 300
    sim_step_seconds: int = 30
    travel_kmph: float = 25.0
    weather_enabled: bool = True
    eval_token_rate_limit_per_min: int = 120
    google_client_id: str = ""

    @property
    def google_auth_enabled(self) -> bool:
        cid = self.google_client_id.strip()
        return bool(cid and not cid.startswith("replace-"))

    @property
    def allowed_origins(self) -> list[str]:
        # WHY: Restrict CORS strictly to configured frontend origins; reject blank entries and wildcards.
        return [
            origin.strip().rstrip("/")
            for origin in self.web_origin.split(",")
            if origin.strip() and origin.strip() != "*"
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
