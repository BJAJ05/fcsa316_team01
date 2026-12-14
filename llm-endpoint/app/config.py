"""Local runtime configuration for the Gemini gateway."""

import os

from pydantic import BaseModel, Field, SecretStr, ValidationError


class Settings(BaseModel):
    api_key: SecretStr = SecretStr("")
    model: str = Field(default="gemini-3.1-flash-lite", pattern=r"^gemini-[a-z0-9.-]+$")
    timeout: float = Field(default=20, gt=0, le=20)
    requests_per_minute: int = Field(default=4, ge=1)
    requests_per_day: int = Field(default=20, ge=1)
    max_concurrent: int = Field(default=1, ge=1)
    max_prompt_length: int = Field(default=6000, ge=1, le=24000)

    @classmethod
    def from_env(cls):
        names = {
            "api_key": "GEMINI_API_KEY",
            "model": "GEMINI_MODEL",
            "timeout": "GEMINI_TIMEOUT_SECONDS",
            "requests_per_minute": "LLM_REQUESTS_PER_MINUTE",
            "requests_per_day": "LLM_REQUESTS_PER_DAY",
            "max_concurrent": "LLM_MAX_CONCURRENT_REQUESTS",
            "max_prompt_length": "LLM_MAX_PROMPT_LENGTH",
        }
        try:
            return cls(**{key: os.environ[name].strip() for key, name in names.items()
                          if name in os.environ})
        except ValidationError:
            # Keep liveness available and report invalid local configuration via readiness.
            return None
