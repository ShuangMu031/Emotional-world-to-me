"""C11 真实 API 集成测试。

默认 skip。仅当环境变量 SILICONFLOW_API_KEY 与 SILICONFLOW_BASE_URL
都已配置时运行。

跑法：
    .venv/bin/python -m pytest the_new_world/tests/test_cycle11_integration.py \\
        -v -m integration

或者直接（pytest 默认会因 skipif 自动跳过）：
    .venv/bin/python -m pytest the_new_world/tests/test_cycle11_integration.py
"""

import os
from pathlib import Path

import pytest

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[3] / ".env")
except Exception:
    pass


_HAS_API = bool(
    os.environ.get("SILICONFLOW_API_KEY") and os.environ.get("SILICONFLOW_BASE_URL")
)

integration = pytest.mark.integration

skip_no_api = pytest.mark.skipif(
    not _HAS_API,
    reason="SILICONFLOW_API_KEY / SILICONFLOW_BASE_URL not set in env",
)


@integration
@skip_no_api
class TestRealAPIEndToEnd:
    def test_full_user_input_loop_with_real_api(self):
        from the_new_world.config.default_config import DefaultConfig
        from the_new_world.config.time_config import TimeConfig
        from the_new_world.runtime.bootstrap.startup import Startup

        cfg = DefaultConfig()
        cfg.llm.enabled = True
        cfg.llm.provider = "siliconflow"

        startup = Startup(config=cfg, time_config=TimeConfig(), load_memory=False)
        state = startup.initialize()

        result = startup.foreground.handle_user_input("你好")
        assert result is not None
        assert "response_message" in result or "envelope_id" in result

    def test_emotion_insight_returns_valid_json(self):
        from the_new_world.llm.base import LLMMessage, LLMRequest
        from the_new_world.llm.json_utils import parse_json_object_safely
        from the_new_world.llm.llm_config import LLMConfig
        from the_new_world.llm.task_type import LLMTaskType
        from the_new_world.llm.tiered_provider import TieredProvider
        from the_new_world.prompts.default_registry import default_prompt_registry

        cfg = LLMConfig(
            provider="siliconflow",
            base_url=os.environ["SILICONFLOW_BASE_URL"],
            api_key_env="SILICONFLOW_API_KEY",
        )
        cfg.cheap.model = os.environ.get("SF_MODEL_CHEAP", "Qwen/Qwen2.5-7B-Instruct")
        cfg.standard.model = os.environ.get("SF_MODEL_STANDARD", "Qwen/Qwen2.5-72B-Instruct")
        cfg.top.model = os.environ.get("SF_MODEL_TOP", "deepseek-ai/DeepSeek-V4-Flash")

        tiered = TieredProvider(cfg)
        registry = default_prompt_registry()
        template = registry.get("emotion_insight")

        request = LLMRequest(
            messages=[
                LLMMessage(role="system", content=template.system),
                LLMMessage(role="user", content=template.user.format(user_text="我今天有点焦虑")),
            ],
            response_format="json",
            metadata=dict(template.metadata_dict()),
        )

        response = tiered.generate_for_task(LLMTaskType.EMOTION_INSIGHT, request)
        assert response.success, f"real API call failed: {response.error}"

        parsed, mode = parse_json_object_safely(response.content)
        assert mode != "failed", f"json parse failed: {response.content!r}"

        for field in ("primary_emotion", "intensity", "needs_support", "risk_level", "short_reason"):
            assert field in parsed, f"missing field: {field}"

    def test_response_generation_returns_text(self):
        from the_new_world.llm.base import LLMMessage, LLMRequest
        from the_new_world.llm.llm_config import LLMConfig
        from the_new_world.llm.task_type import LLMTaskType
        from the_new_world.llm.tiered_provider import TieredProvider
        from the_new_world.prompts.default_registry import default_prompt_registry

        cfg = LLMConfig(
            provider="siliconflow",
            base_url=os.environ["SILICONFLOW_BASE_URL"],
            api_key_env="SILICONFLOW_API_KEY",
        )
        cfg.cheap.model = os.environ.get("SF_MODEL_CHEAP", "Qwen/Qwen2.5-7B-Instruct")
        cfg.standard.model = os.environ.get("SF_MODEL_STANDARD", "Qwen/Qwen2.5-72B-Instruct")
        cfg.top.model = os.environ.get("SF_MODEL_TOP", "deepseek-ai/DeepSeek-V4-Flash")

        tiered = TieredProvider(cfg)
        registry = default_prompt_registry()
        template = registry.get("response_builder")

        system_text = template.system.format(
            persona_name="沈鹿溪",
            persona_alias="鹿溪",
            persona_shell="密室逃脱NPC / 兼职配音演员",
            voice_texture="清亮但略带沙哑",
        )

        request = LLMRequest(
            messages=[
                LLMMessage(role="system", content=system_text),
                LLMMessage(role="developer", content=template.developer),
                LLMMessage(
                    role="user",
                    content=template.user.format(
                        user_text="今天有点累",
                        action_goal="respond",
                        speak_mode="normal",
                        should_comfort="False",
                        should_ask_question="False",
                        recent_context_summary="",
                        event_context_summary="",
                        world_context_summary="",
                        profile_context_summary="",
                        tool_results_summary="",
                    ),
                ),
            ],
            metadata=dict(template.metadata_dict()),
        )

        response = tiered.generate_for_task(LLMTaskType.RESPONSE_GENERATION, request)
        assert response.success, f"real API call failed: {response.error}"
        assert response.content.strip(), "empty content"


@integration
class TestPromptHashStability:
    def test_prompt_hashes_are_stable_across_calls(self):
        from the_new_world.prompts.default_registry import default_prompt_registry

        reg1 = default_prompt_registry()
        reg2 = default_prompt_registry()
        for name in reg1.list_names():
            assert reg1.get_metadata(name).prompt_hash == reg2.get_metadata(name).prompt_hash

    def test_prompt_hashes_change_when_content_changes(self):
        from the_new_world.prompts.prompt_registry import PromptTemplate

        a = PromptTemplate(name="t", system="A", developer="", user="")
        b = PromptTemplate(name="t", system="B", developer="", user="")
        assert a.prompt_hash != b.prompt_hash

    def test_prompt_metadata_dict_keys(self):
        from the_new_world.prompts.prompt_registry import PromptTemplate

        t = PromptTemplate(name="t", system="x", developer="y", user="z", version="v1")
        m = t.metadata_dict()
        assert m["_prompt_id"] == "t"
        assert m["_prompt_version"] == "v1"
        assert len(m["_prompt_hash"]) == 16


@integration
class TestRetryConfigPlumbing:
    def test_retry_config_plumbed_through_tiered_provider(self):
        from the_new_world.llm.llm_config import LLMConfig
        from the_new_world.llm.tiered_provider import TieredProvider

        cfg = LLMConfig(
            provider="siliconflow",
            base_url="https://example.invalid/v1",
            api_key_env="DUMMY_KEY",
            retry_max_429=5,
            retry_max_transient=2,
        )
        os_env_backup = os.environ.get("DUMMY_KEY")
        os.environ["DUMMY_KEY"] = "x"
        try:
            tiered = TieredProvider(cfg)
            tiered.initialize()
            inner = tiered.providers["standard"]
            assert inner is not None
            assert inner._config.retry.max_retries_429 == 5
            assert inner._config.retry.max_retries_transient == 2
        finally:
            if os_env_backup is None:
                del os.environ["DUMMY_KEY"]
            else:
                os.environ["DUMMY_KEY"] = os_env_backup


@integration
class TestRetryBehavior:
    def test_retry_on_429_then_success(self):
        from the_new_world.llm.base import LLMMessage, LLMRequest, LLMResponse
        from the_new_world.llm.openai_compatible_provider import (
            OpenAICompatibleConfig,
            OpenAICompatibleProvider,
            RetryConfig,
        )

        sleep_calls = []

        provider = OpenAICompatibleProvider(
            config=OpenAICompatibleConfig(
                base_url="https://example.invalid/v1",
                api_key_env="DUMMY_KEY",
                retry=RetryConfig(max_retries_429=2, max_retries_transient=1),
            ),
            sleep_func=lambda s: sleep_calls.append(s),
        )

        os.environ["DUMMY_KEY"] = "x"
        try:
            attempts = {"n": 0}

            def fake_call_once(req, key):
                attempts["n"] += 1
                if attempts["n"] < 3:
                    return LLMResponse(
                        content="",
                        provider="openai_compatible",
                        model="m",
                        success=False,
                        error="http_429_rate_limited",
                    )
                return LLMResponse(
                    content="ok",
                    provider="openai_compatible",
                    model="m",
                    success=True,
                )

            provider._call_once = fake_call_once
            request = LLMRequest(messages=[LLMMessage(role="user", content="hi")])
            response = provider.generate(request)

            assert response.success
            assert response.raw["retry_count"] == 2
            assert response.raw["retry_reasons"] == ["http_429_rate_limited", "http_429_rate_limited"]
            assert sleep_calls == [1.0, 2.0]
        finally:
            del os.environ["DUMMY_KEY"]

    def test_retry_disabled_does_not_retry(self):
        from the_new_world.llm.base import LLMMessage, LLMRequest, LLMResponse
        from the_new_world.llm.openai_compatible_provider import (
            OpenAICompatibleConfig,
            OpenAICompatibleProvider,
            RetryConfig,
        )

        provider = OpenAICompatibleProvider(
            config=OpenAICompatibleConfig(
                base_url="https://example.invalid/v1",
                api_key_env="DUMMY_KEY",
                retry=RetryConfig(enabled=False),
            ),
            sleep_func=lambda s: None,
        )

        os.environ["DUMMY_KEY"] = "x"
        try:
            attempts = {"n": 0}

            def fake_call_once(req, key):
                attempts["n"] += 1
                return LLMResponse(
                    content="",
                    provider="openai_compatible",
                    model="m",
                    success=False,
                    error="http_429_rate_limited",
                )

            provider._call_once = fake_call_once
            response = provider.generate(LLMRequest(messages=[LLMMessage(role="user", content="hi")]))

            assert not response.success
            assert attempts["n"] == 1
            assert response.raw["retry_count"] == 0
        finally:
            del os.environ["DUMMY_KEY"]


@integration
class TestRuntimeModeBehavior:
    def test_runtime_mode_dev_does_not_force_strict_init(self):
        from the_new_world.config.default_config import DefaultConfig
        from the_new_world.config.time_config import TimeConfig
        from the_new_world.runtime.bootstrap.startup import Startup

        os.environ.pop("STRICT_LLM_INIT", None)
        os.environ["RUNTIME_MODE"] = "dev"
        try:
            cfg = DefaultConfig()
            cfg.llm.enabled = True
            cfg.llm.provider = "mock"
            startup = Startup(config=cfg, time_config=TimeConfig(), load_memory=False)
            startup._skip_env_load = True
            startup._apply_env_to_config()
            startup.initialize()
            assert startup._config.llm.runtime_mode == "dev"
            assert startup._config.llm.strict_init is False
        finally:
            del os.environ["RUNTIME_MODE"]

    def test_runtime_mode_prod_forces_strict_init_when_unset(self):
        from the_new_world.config.default_config import DefaultConfig
        from the_new_world.config.time_config import TimeConfig
        from the_new_world.runtime.bootstrap.startup import Startup

        os.environ.pop("STRICT_LLM_INIT", None)
        os.environ["RUNTIME_MODE"] = "prod"
        try:
            cfg = DefaultConfig()
            cfg.llm.enabled = True
            cfg.llm.provider = "mock"
            startup = Startup(config=cfg, time_config=TimeConfig(), load_memory=False)
            startup._skip_env_load = True
            startup._apply_env_to_config()
            startup.initialize()
            assert startup._config.llm.runtime_mode == "prod"
            assert startup._config.llm.strict_init is True
        finally:
            del os.environ["RUNTIME_MODE"]

    def test_explicit_strict_overrides_prod_default(self):
        from the_new_world.config.default_config import DefaultConfig
        from the_new_world.config.time_config import TimeConfig
        from the_new_world.runtime.bootstrap.startup import Startup

        os.environ["RUNTIME_MODE"] = "prod"
        os.environ["STRICT_LLM_INIT"] = "false"
        try:
            cfg = DefaultConfig()
            cfg.llm.enabled = True
            cfg.llm.provider = "mock"
            startup = Startup(config=cfg, time_config=TimeConfig(), load_memory=False)
            startup._skip_env_load = True
            startup._apply_env_to_config()
            startup.initialize()
            assert startup._config.llm.strict_init is False
        finally:
            del os.environ["RUNTIME_MODE"]
            del os.environ["STRICT_LLM_INIT"]
