from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = Field(default="ai-monitoring-platform", alias="APP_NAME")
    app_env: str = Field(default="dev", alias="APP_ENV")
    app_debug: bool = Field(default=False, alias="APP_DEBUG")

    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")

    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")

    risk_alert_threshold: float = Field(default=0.75, alias="RISK_ALERT_THRESHOLD")
    risk_elevated_threshold: float = Field(default=0.45, alias="RISK_ELEVATED_THRESHOLD")
    memory_window: int = Field(default=10, alias="MEMORY_WINDOW")

    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    cors_origins: str = Field(default="http://localhost:5173,http://localhost:3000", alias="CORS_ORIGINS")

    ros2_bridge_enabled: bool = Field(default=False, alias="ROS2_BRIDGE_ENABLED")

    @field_validator("risk_alert_threshold", "risk_elevated_threshold")
    @classmethod
    def threshold_bounds(cls, value: float) -> float:
        if value < 0.0 or value > 1.0:
            raise ValueError("Risk thresholds must be between 0 and 1.")
        return value

    @field_validator("memory_window")
    @classmethod
    def memory_window_positive(cls, value: int) -> int:
        if value < 1:
            raise ValueError("MEMORY_WINDOW must be at least 1.")
        return value

    @property
    def parsed_cors_origins(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def llm_enabled(self) -> bool:
        return bool(self.openai_api_key.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
