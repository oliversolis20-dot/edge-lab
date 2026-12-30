from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./edgelab.db"
    admin_token: str = ""           # protege /api/keys y /api/ai
    secret_key: str = ""            # Fernet; cifra las claves guardadas
    odds_api_key: str = ""; api_football_key: str = ""; anthropic_api_key: str = ""
    ai_model: str = "claude-sonnet-5-6"
    ai_daily_limit: int = 100
    allowed_origins: str = ""       # separados por coma; vacío = solo mismo origen
    odds_minutes: int = 180         # The Odds API gratis: 500 créditos/mes
    enable_jobs: bool = True
    web_dir: str = "../web"
@lru_cache
def settings() -> Settings: return Settings()
