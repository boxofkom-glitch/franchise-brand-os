from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_api_key: str = ""

    database_url: str = "sqlite:///./franchise_brand_os.db"

    supabase_url: str = ""
    supabase_key: str = ""
    asset_storage_backend: str = "local"
    local_asset_dir: str = "./generated_assets"

    ai_max_generations_per_project_per_day: int = 200
    ai_image_model: str = "gpt-image-1"
    ai_text_model: str = "gpt-4.1-mini"

    # Hard spend ceiling per project for image generation, set at the
    # user's explicit request ("pas plus que 1€ de crédit par concept").
    # Capped in USD slightly below 1.00 to stay under 1 EUR regardless of
    # EUR/USD exchange-rate drift (1 EUR ~= 1.08-1.10 USD as of writing).
    ai_max_spend_usd_per_project: float = 1.00

    # Deterministic business rules (never overridden by AI)
    food_cost_max: float = 0.30
    food_cost_target: float = 0.27


@lru_cache
def get_settings() -> Settings:
    return Settings()
