from dataclasses import dataclass, field
from typing import Dict


@dataclass
class TierModelConfig:
    model: str = ""
    temperature: float = 0.4
    max_tokens: int = 800


@dataclass
class LLMConfig:
    enabled: bool = False
    provider: str = "mock"
    base_url: str = ""
    api_key_env: str = "SILICONFLOW_API_KEY"

    cheap: TierModelConfig = field(default_factory=lambda: TierModelConfig(
        model="Qwen/Qwen2.5-7B-Instruct",
        temperature=0.3,
        max_tokens=400,
    ))
    standard: TierModelConfig = field(default_factory=lambda: TierModelConfig(
        model="Qwen/Qwen2.5-72B-Instruct",
        temperature=0.4,
        max_tokens=800,
    ))
    top: TierModelConfig = field(default_factory=lambda: TierModelConfig(
        model="deepseek-ai/DeepSeek-V4-Flash",
        temperature=0.5,
        max_tokens=1200,
    ))

    timeout_seconds: int = 30
    fallback_to_template: bool = True
    strict_init: bool = False
    runtime_mode: str = "dev"

    retry_enabled: bool = True
    retry_max_429: int = 3
    retry_max_transient: int = 1

    TASK_TIER_MAP: Dict[str, str] = field(default_factory=lambda: {
        "emotion_insight": "cheap",
        "context_check": "cheap",
        "event_extraction": "cheap",
        "profile_summary": "cheap",
        "response_generation": "standard",
        "proactive_response": "standard",
    })
