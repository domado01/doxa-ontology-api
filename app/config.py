from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # DoXA integration
    doxa_mode: str = "fallback"  # "fallback" | "rest" | "sdk"
    doxa_base_url: str = ""
    doxa_api_key: str = ""
    doxa_timeout: float = 60.0

    # Ontology IRIs
    ontology_base_uri: str = "http://example.org/doxa/"
    ontology_namespace: str = "http://example.org/doxa/ontology#"


@lru_cache
def get_settings() -> Settings:
    return Settings()
