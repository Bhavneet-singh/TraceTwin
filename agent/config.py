"""Agent configuration via environment variables."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # LLM
    openai_api_key: str = ""
    agent_model: str = "gpt-4o-mini"
    agent_model_v2: str = "gpt-4o"
    agent_temperature: float = 0.7
    agent_max_tokens: int = 2048

    # TraceTwin
    tracetwin_capture_prompts: bool = False
    tracetwin_mock_llm: bool = True
    tracetwin_run_version: str = "v1"

    # SigNoz
    signoz_ui_url: str = "http://localhost:8080"
    otel_service_name: str = "tracetwin-research-agent"

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    @property
    def use_mock_llm(self) -> bool:
        """Use mock LLM when explicitly enabled or no API key is set."""
        return self.tracetwin_mock_llm or not self.openai_api_key

    def model_for_version(self, version: str | None = None) -> str:
        version = version or self.tracetwin_run_version
        if self.use_mock_llm:
            return "mock-llm-v2" if version == "v2" else "mock-llm-v1"
        return self.agent_model_v2 if version == "v2" else self.agent_model


settings = Settings()
