import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotenv import load_dotenv
from pathlib import Path


def _env_float(key: str, default: float) -> float:
    val = os.environ.get(key, "")
    if val:
        try:
            return float(val)
        except ValueError:
            pass
    return default


def _env_int(key: str, default: int) -> int:
    val = os.environ.get(key, "")
    if val:
        try:
            return int(val)
        except ValueError:
            pass
    return default


def main():
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if env_path.exists():
        load_dotenv(env_path)
        print(f"[env] loaded: {env_path}")
    else:
        print(f"[env] not found: {env_path}")
        sys.exit(1)

    from the_new_world.llm.llm_config import LLMConfig, TierModelConfig
    from the_new_world.llm.tiered_provider import TieredProvider
    from the_new_world.llm.base import LLMMessage, LLMRequest
    from the_new_world.llm.task_type import LLMTaskType
    from the_new_world.llm.json_utils import parse_json_object_safely

    base_url = os.environ.get("SILICONFLOW_BASE_URL", "")
    api_key = os.environ.get("SILICONFLOW_API_KEY", "")

    if not base_url or not api_key:
        print("[error] SILICONFLOW_BASE_URL or SILICONFLOW_API_KEY missing")
        sys.exit(1)

    runtime_mode = os.environ.get("RUNTIME_MODE", "dev")
    strict_init = os.environ.get("STRICT_LLM_INIT", "false").lower() in ("true", "1", "yes")
    timeout = _env_int("SF_TIMEOUT_SECONDS", 30)

    print(f"[config] base_url: {base_url}")
    print(f"[config] api_key: {'***' + api_key[-4:] if len(api_key) > 4 else '***'}")
    print(f"[config] runtime_mode: {runtime_mode}")
    print(f"[config] strict_init: {strict_init}")
    print(f"[config] timeout: {timeout}s")

    cfg = LLMConfig(
        provider="siliconflow",
        base_url=base_url,
        api_key_env="SILICONFLOW_API_KEY",
        timeout_seconds=timeout,
        cheap=TierModelConfig(
            model=os.environ.get("SF_MODEL_CHEAP", "Qwen/Qwen2.5-7B-Instruct"),
            temperature=_env_float("SF_CHEAP_TEMPERATURE", 0.3),
            max_tokens=_env_int("SF_CHEAP_MAX_TOKENS", 400),
        ),
        standard=TierModelConfig(
            model=os.environ.get("SF_MODEL_STANDARD", "Qwen/Qwen2.5-72B-Instruct"),
            temperature=_env_float("SF_STANDARD_TEMPERATURE", 0.4),
            max_tokens=_env_int("SF_STANDARD_MAX_TOKENS", 800),
        ),
        top=TierModelConfig(
            model=os.environ.get("SF_MODEL_TOP", "deepseek-ai/DeepSeek-V4-Flash"),
            temperature=_env_float("SF_TOP_TEMPERATURE", 0.5),
            max_tokens=_env_int("SF_TOP_MAX_TOKENS", 1200),
        ),
    )

    print(f"[config] cheap: {cfg.cheap.model} temp={cfg.cheap.temperature} tokens={cfg.cheap.max_tokens}")
    print(f"[config] standard: {cfg.standard.model} temp={cfg.standard.temperature} tokens={cfg.standard.max_tokens}")
    print(f"[config] top: {cfg.top.model} temp={cfg.top.temperature} tokens={cfg.top.max_tokens}")

    tiered = TieredProvider(cfg)
    print("[init] TieredProvider created")

    tasks = [
        (
            LLMTaskType.EMOTION_INSIGHT,
            LLMRequest(
                messages=[
                    LLMMessage(role="system", content="你是情绪分析助手，返回JSON。"),
                    LLMMessage(role="user", content="我今天有点焦虑，工作压力很大。"),
                ],
                response_format="json",
                temperature=cfg.cheap.temperature,
                max_tokens=cfg.cheap.max_tokens,
            ),
        ),
        (
            LLMTaskType.CONTEXT_CHECK,
            LLMRequest(
                messages=[
                    LLMMessage(role="system", content="你是上下文检查助手，返回JSON。"),
                    LLMMessage(role="user", content="用户说：帮我看看上次说的那个项目进展。"),
                ],
                response_format="json",
                temperature=cfg.cheap.temperature,
                max_tokens=cfg.cheap.max_tokens,
            ),
        ),
        (
            LLMTaskType.RESPONSE_GENERATION,
            LLMRequest(
                messages=[
                    LLMMessage(role="system", content="你是沈鹿溪，长期陪伴型助手。"),
                    LLMMessage(role="user", content="我今天有点累。"),
                ],
                temperature=cfg.standard.temperature,
                max_tokens=cfg.standard.max_tokens,
            ),
        ),
    ]

    all_ok = True

    for task_type, request in tasks:
        print(f"\n{'='*60}")
        print(f"[task] {task_type.value}")
        try:
            response = tiered.generate_for_task(task_type, request)

            print(f"  provider: {response.provider}")
            print(f"  model: {response.model}")
            print(f"  success: {response.success}")
            print(f"  requested_tier: {response.raw.get('requested_tier', 'N/A')}")
            print(f"  actual_tier: {response.raw.get('actual_tier', 'N/A')}")
            print(f"  fallback_tier_used: {response.raw.get('fallback_tier_used', 'N/A')}")

            if response.error:
                print(f"  error: {response.error}")

            content_preview = response.content[:200] if response.content else "(empty)"
            print(f"  content: {content_preview}")

            if response.success and response.content:
                if request.response_format == "json":
                    parsed, json_parse_mode = parse_json_object_safely(response.content)
                    print(f"  json_parse_mode: {json_parse_mode}")
                    if json_parse_mode != "failed":
                        print(f"  json_valid: True")
                        print(f"  json_keys: {list(parsed.keys())}")
                    else:
                        print(f"  json_valid: False")
                        all_ok = False
            else:
                if not response.success:
                    all_ok = False

        except Exception as e:
            print(f"  [exception] {type(e).__name__}: {e}")
            all_ok = False

    print(f"\n{'='*60}")
    if all_ok:
        print("[result] ALL CHECKS PASSED")
    else:
        print("[result] SOME CHECKS FAILED")
    print(f"{'='*60}")

    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
