import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

HOME = Path(os.environ.get("KEEPERS_HOME", Path.home() / ".keepers"))


class Settings(BaseSettings):
    # Settings come from the environment, then .env in the current folder, then .env in the library.
    model_config = SettingsConfigDict(env_prefix="KEEPERS_", env_file=(HOME / ".env", ".env"), extra="ignore")

    home: Path = HOME
    host: str = "127.0.0.1"
    port: int = 8765

    vision: Literal["off", "ollama", "openai"] = "off"
    vision_model: str = "qwen2.5vl:7b"
    chat_model: str = "qwen3:8b"
    ollama_url: str = "http://localhost:11434/v1"
    openai_url: str = "https://api.openai.com/v1"
    openai_api_key: str | None = None

    visual_search: bool = True
    burst_seconds: float = 2.0
    burst_distance: int = 22
    duplicate_distance: int = 6
    blur_threshold: float = 60.0
    highlight_clip: float = 0.04
    shadow_clip: float = 0.45

    @property
    def db(self) -> Path:
        return self.home / "library.db"

    @property
    def cache(self) -> Path:
        return self.home / "cache"

    @property
    def llm_url(self) -> str:
        return self.ollama_url if self.vision == "ollama" else self.openai_url


@lru_cache
def settings() -> Settings:
    s = Settings()
    s.cache.mkdir(parents=True, exist_ok=True)
    return s
