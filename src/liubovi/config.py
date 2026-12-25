from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables. `.env.example` documents each one."""

    model_config = SettingsConfigDict(env_ignore_empty=True, extra="ignore")

    data_dir: Path = Path("data")
    allowed_hosts: str = "localhost,127.0.0.1"
    initiative_check_seconds: int = 60

    default_provider: Literal["local", "claude", "openai"] = "local"

    local_base_url: str = "http://host.docker.internal:11434/v1"
    local_api_key: str = "none"
    local_model: str = "qwen3:8b"
    # Ollama understands "none" as "do not think before answering".
    local_reasoning_effort: str = "none"

    anthropic_api_key: str = ""
    claude_model: str = "claude-opus-5-6"

    openai_api_key: str = ""
    openai_model: str = "gpt-5.6-terra"

    # Speech uses OpenAI when there is a key, unless a URL points elsewhere.
    stt_base_url: str = ""
    stt_model: str = "gpt-transcribe"
    tts_base_url: str = ""
    tts_model: str = "gpt-4o-mini-tts"
    tts_voice: str = "alloy"

    # Calls only exist with an OpenAI key.
    voice_call_model: str = "gpt-live-1.2"
