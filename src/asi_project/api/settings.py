"""Konfiguracja API ze zmiennych środowiskowych (pydantic-settings)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PersistenceMode = Literal["sql", "disabled"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        protected_namespaces=(),
    )

    # Brak wartości domyślnej: usługa nie wystartuje bez skonfigurowanego tokenu.
    api_key: SecretStr = Field(min_length=1)
    model_path: str = "data/06_models/production/model/model.joblib"
    persistence: PersistenceMode = "disabled"
    database_url: str = "sqlite:///./data/predictions.db"


@lru_cache
def get_settings() -> Settings:
    return Settings()
