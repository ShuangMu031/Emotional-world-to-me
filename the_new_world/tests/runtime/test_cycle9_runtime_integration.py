import os

from the_new_world.config.default_config import DefaultConfig
from the_new_world.llm.llm_config import TierModelConfig


_ENV_KEYS_TO_SAVE = [
    "SILICONFLOW_API_KEY",
    "SILICONFLOW_BASE_URL",
    "SF_MODEL_CHEAP",
    "SF_MODEL_STANDARD",
    "SF_MODEL_TOP",
    "RUNTIME_MODE",
    "STRICT_LLM_INIT",
]


def _clear_sf_env():
    saved = {}
    for k in _ENV_KEYS_TO_SAVE:
        saved[k] = os.environ.get(k)
        if k in os.environ:
            del os.environ[k]
    return saved


def _restore_sf_env(saved):
    for k, v in saved.items():
        if v is not None:
            os.environ[k] = v
        elif k in os.environ:
            del os.environ[k]


class TestStartupLLMRuntime:
    def test_startup_with_llm_enabled_uses_mock_response_builder(self):
        saved = _clear_sf_env()
        try:
            cfg = DefaultConfig()
            cfg.llm.enabled = True
            cfg.llm.provider = "mock"
            cfg.llm.base_url = ""

            from the_new_world.runtime.bootstrap.startup import Startup
            startup = Startup(config=cfg, load_memory=False)
            startup._skip_env_load = True
            state = startup.initialize()

            assert startup.llm_provider is not None
            from the_new_world.llm.mock_provider import MockLLMProvider
            assert isinstance(startup.llm_provider, MockLLMProvider)
            assert startup.prompt_registry is not None

            result = startup.foreground.handle_user_input("测试 LLM 接入")
            assert result["status"] == "ok"
            assert result["message"] == "我先帮你把这件事捋清楚。"
        finally:
            _restore_sf_env(saved)

    def test_startup_with_llm_disabled_uses_template_response_builder(self):
        cfg = DefaultConfig()
        cfg.llm.enabled = False

        from the_new_world.runtime.bootstrap.startup import Startup
        startup = Startup(config=cfg, load_memory=False)
        state = startup.initialize()

        result = startup.foreground.handle_user_input("你好")
        assert result["status"] == "ok"
        assert len(result["message"]) > 0

    def test_orchestrator_with_llm_enabled_still_writes_memory(self):
        cfg = DefaultConfig()
        cfg.llm.enabled = True
        cfg.llm.provider = "mock"

        from the_new_world.runtime.bootstrap.startup import Startup
        startup = Startup(config=cfg, load_memory=False)
        state = startup.initialize()

        user_msgs_before = len(state.short_term_memory.get_latest_user(10))
        result = startup.foreground.handle_user_input("测试消息写入")
        user_msgs_after = len(state.short_term_memory.get_latest_user(10))

        assert user_msgs_after > user_msgs_before
        assert result["should_emit"] is True

    def test_llm_enabled_does_not_change_should_emit_authority(self):
        cfg = DefaultConfig()
        cfg.llm.enabled = True
        cfg.llm.provider = "mock"

        from the_new_world.runtime.bootstrap.startup import Startup
        startup = Startup(config=cfg, load_memory=False)
        state = startup.initialize()

        result = startup.foreground.handle_user_input("晚安，先睡了")
        assert result["should_emit"] is not None

    def test_llm_failure_falls_back_to_template_in_runtime(self):
        class FailingProvider:
            def generate(self, request):
                raise RuntimeError("simulated failure")

        cfg = DefaultConfig()
        cfg.llm.enabled = True
        cfg.llm.provider = "mock"

        from the_new_world.runtime.bootstrap.startup import Startup
        startup = Startup(config=cfg, load_memory=False)
        state = startup.initialize()

        startup._llm_provider = FailingProvider()
        startup._orchestrator._response_builder._llm_provider = FailingProvider()
        startup._orchestrator._response_builder._llm_enabled = True

        result = startup.foreground.handle_user_input("测试 fallback")
        assert result["status"] == "ok"
        assert len(result["message"]) > 0

    def test_startup_registers_llm_modules_when_enabled(self):
        cfg = DefaultConfig()
        cfg.llm.enabled = True

        from the_new_world.runtime.bootstrap.startup import Startup
        startup = Startup(config=cfg, load_memory=False)
        state = startup.initialize()

        module_names = startup.supervisor.router.list_modules()
        assert "emotion_insight_module" in module_names
        assert "context_check_module" in module_names

    def test_startup_registers_stub_modules_when_llm_disabled(self):
        cfg = DefaultConfig()
        cfg.llm.enabled = False

        from the_new_world.runtime.bootstrap.startup import Startup
        startup = Startup(config=cfg, load_memory=False)
        state = startup.initialize()

        module_names = startup.supervisor.router.list_modules()
        assert "emotion_insight_stub" in module_names
        assert "context_check_stub" in module_names
        assert "emotion_insight_module" not in module_names

    def test_startup_creates_llm_router(self):
        saved = _clear_sf_env()
        try:
            cfg = DefaultConfig()
            cfg.llm.enabled = True
            cfg.llm.provider = "mock"
            cfg.llm.base_url = ""

            from the_new_world.runtime.bootstrap.startup import Startup
            startup = Startup(config=cfg, load_memory=False)
            state = startup.initialize()

            assert startup.llm_router is not None
            assert startup.orchestrator.llm_router is not None
        finally:
            _restore_sf_env(saved)

    def test_siliconflow_provider_builds_when_configured(self):
        saved = _clear_sf_env()
        os.environ["SILICONFLOW_BASE_URL"] = "https://api.test.example.com/v1"
        os.environ["SILICONFLOW_API_KEY"] = "test-key-123"
        try:
            cfg = DefaultConfig()
            cfg.llm.enabled = True
            cfg.llm.provider = "siliconflow"
            cfg.llm.base_url = "https://api.test.example.com/v1"
            cfg.llm.strict_init = False

            from the_new_world.runtime.bootstrap.startup import Startup
            startup = Startup(config=cfg, load_memory=False)
            startup._skip_env_load = True
            state = startup.initialize()

            from the_new_world.llm.tiered_provider import TieredProvider
            assert isinstance(startup.llm_provider, TieredProvider)
        finally:
            _restore_sf_env(saved)

    def test_mock_provider_stays_mock_even_with_env(self):
        saved = _clear_sf_env()
        os.environ["SILICONFLOW_BASE_URL"] = "https://api.test.example.com/v1"
        os.environ["SILICONFLOW_API_KEY"] = "test-key-123"
        try:
            cfg = DefaultConfig()
            cfg.llm.enabled = True
            cfg.llm.provider = "mock"

            from the_new_world.runtime.bootstrap.startup import Startup
            startup = Startup(config=cfg, load_memory=False)
            startup._skip_env_load = True
            state = startup.initialize()

            from the_new_world.llm.mock_provider import MockLLMProvider
            assert isinstance(startup.llm_provider, MockLLMProvider)
        finally:
            _restore_sf_env(saved)

    def test_strict_init_raises_when_key_missing(self):
        saved = _clear_sf_env()
        try:
            cfg = DefaultConfig()
            cfg.llm.enabled = True
            cfg.llm.provider = "siliconflow"
            cfg.llm.base_url = ""
            cfg.llm.strict_init = True

            from the_new_world.runtime.bootstrap.startup import Startup
            from the_new_world.llm.errors import LLMProviderError

            startup = Startup(config=cfg, load_memory=False)
            startup._skip_env_load = True
            with __import__("pytest").raises(LLMProviderError):
                startup.initialize()
        finally:
            _restore_sf_env(saved)


class TestLLMRouter:
    def test_llm_router_calls_provider(self):
        from the_new_world.llm.llm_router import LLMRouter
        from the_new_world.llm.task_type import LLMTaskType
        from the_new_world.llm.base import LLMMessage, LLMRequest
        from the_new_world.llm.mock_provider import MockLLMProvider

        provider = MockLLMProvider("路由回复")
        router = LLMRouter(provider=provider)

        request = LLMRequest(messages=[LLMMessage(role="user", content="hello")])
        response = router.generate(LLMTaskType.RESPONSE_GENERATION, request)

        assert response.success
        assert response.content == "路由回复"
        assert response.provider == "mock"

    def test_llm_router_falls_back(self):
        from the_new_world.llm.llm_router import LLMRouter
        from the_new_world.llm.task_type import LLMTaskType
        from the_new_world.llm.base import LLMMessage, LLMRequest
        from the_new_world.llm.mock_provider import MockLLMProvider

        class Failing:
            def generate(self, request):
                from the_new_world.llm.base import LLMResponse
                return LLMResponse(content="", success=False, error="fail")

        fallback = MockLLMProvider("fallback reply")
        router = LLMRouter(provider=Failing(), fallback_provider=fallback)

        request = LLMRequest(messages=[LLMMessage(role="user", content="hello")])
        response = router.generate(LLMTaskType.RESPONSE_GENERATION, request)

        assert response.success
        assert response.content == "fallback reply"

    def test_llm_router_traces_calls(self):
        from the_new_world.llm.llm_router import LLMRouter
        from the_new_world.llm.task_type import LLMTaskType
        from the_new_world.llm.base import LLMMessage, LLMRequest
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.core.observability.trace_store import TraceStore

        provider = MockLLMProvider("ok")
        trace = TraceStore()
        router = LLMRouter(provider=provider, trace_store=trace)

        trace.start_trace("test")
        request = LLMRequest(messages=[LLMMessage(role="user", content="hello")])
        router.generate(LLMTaskType.EMOTION_INSIGHT, request)

        current = trace.current_trace()
        llm_steps = [s for s in current.steps if s.get("step") == "llm_call"]
        assert len(llm_steps) >= 1
        assert llm_steps[0]["task_type"] == "emotion_insight"

        trace.end_trace("done")
        assert trace.trace_depth == 0

    def test_llm_router_dispatches_to_tiered_provider(self):
        from the_new_world.llm.llm_router import LLMRouter
        from the_new_world.llm.task_type import LLMTaskType
        from the_new_world.llm.base import LLMMessage, LLMRequest, LLMResponse
        from the_new_world.llm.tiered_provider import TieredProvider
        from the_new_world.llm.llm_config import LLMConfig, TierModelConfig

        class FakeTiered:
            def __init__(self):
                self.last_task_type = None

            def generate_for_task(self, task_type, request):
                self.last_task_type = task_type.value
                return LLMResponse(
                    content="tiered response",
                    provider="fake_tiered",
                    model="fake",
                    success=True,
                    raw={"tier": "cheap"},
                )

            def generate(self, request):
                return LLMResponse(content="direct", success=True)

            def initialize(self):
                pass

        fake = FakeTiered()
        router = LLMRouter(provider=fake)

        request = LLMRequest(messages=[LLMMessage(role="user", content="test")])
        response = router.generate(LLMTaskType.EMOTION_INSIGHT, request)

        assert response.success
        assert fake.last_task_type == "emotion_insight"
        assert response.content == "tiered response"
