from datetime import datetime

import pytest

from the_new_world.config.default_config import DefaultConfig
from the_new_world.config.time_config import TimeConfig
from the_new_world.core.state.runtime_state import create_empty_runtime
from the_new_world.core.observability.trace_store import TraceStore
from the_new_world.core.events.dispatcher import EventDispatcher
from the_new_world.core.observability.event_logger import EventLogger
from the_new_world.supervisor.supervisor_kernel import SupervisorKernel
from the_new_world.supervisor.modules.input_interpreter import InputInterpreter
from the_new_world.supervisor.modules.emotion_insight_stub import EmotionInsightStub
from the_new_world.supervisor.modules.context_check_stub import ContextCheckStub
from the_new_world.runtime.orchestrator.runtime_orchestrator import RuntimeOrchestrator
from the_new_world.runtime.orchestrator.runtime_envelope import create_user_envelope


class TestLLMProvider:
    def test_mock_llm_provider_returns_response(self):
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.llm.base import LLMMessage, LLMRequest

        provider = MockLLMProvider("测试回复")
        request = LLMRequest(messages=[LLMMessage(role="user", content="hello")])
        response = provider.generate(request)

        assert response.success
        assert response.content == "测试回复"
        assert response.provider == "mock"
        assert response.model == "mock-llm"

    def test_llm_request_contains_messages(self):
        from the_new_world.llm.base import LLMMessage, LLMRequest

        request = LLMRequest(
            messages=[
                LLMMessage(role="system", content="system prompt"),
                LLMMessage(role="user", content="user message"),
            ],
            temperature=0.5,
            max_tokens=500,
        )

        assert len(request.messages) == 2
        assert request.messages[0].role == "system"
        assert request.messages[1].content == "user message"
        assert request.temperature == 0.5

    def test_llm_response_has_provider_and_model(self):
        from the_new_world.llm.base import LLMResponse

        r = LLMResponse(content="ok", provider="mock", model="mock-llm", success=True)
        assert r.provider == "mock"
        assert r.model == "mock-llm"

    def test_llm_config_defaults_to_disabled(self):
        from the_new_world.llm.llm_config import LLMConfig

        cfg = LLMConfig()
        assert cfg.enabled is False
        assert cfg.provider == "mock"
        assert cfg.fallback_to_template is True

    def test_llm_config_in_default_config(self):
        cfg = DefaultConfig()
        assert cfg.llm is not None
        assert cfg.llm.enabled is False
        assert cfg.llm.provider == "mock"


class TestPromptContract:
    def test_prompt_context_contains_persona_name(self):
        from the_new_world.prompts.prompt_context import PromptContext

        ctx = PromptContext(user_text="hello")
        assert ctx.persona_name == "沈鹿溪"

    def test_prompt_registry_returns_registered_template(self):
        from the_new_world.prompts.prompt_registry import PromptRegistry, PromptTemplate

        reg = PromptRegistry()
        tmpl = PromptTemplate(name="test", system="test sys", developer="test dev", user="{text}")
        reg.register(tmpl)

        got = reg.get("test")
        assert got.name == "test"
        assert got.system == "test sys"

    def test_prompt_registry_raises_for_missing(self):
        from the_new_world.prompts.prompt_registry import PromptRegistry

        reg = PromptRegistry()
        with pytest.raises(KeyError):
            reg.get("nonexistent")

    def test_response_prompt_forbids_state_write(self):
        from the_new_world.prompts.response_prompt import create_response_prompt

        tmpl = create_response_prompt()
        assert "写入记忆" in tmpl.developer or "memory" in tmpl.developer.lower()

    def test_proactive_prompt_limits_length(self):
        from the_new_world.prompts.response_prompt import create_proactive_prompt

        tmpl = create_proactive_prompt()
        assert "不超过" in tmpl.system or "2 句话" in tmpl.system


class TestResponseBuilder:
    def test_response_builder_uses_template_when_llm_disabled(self):
        from the_new_world.supervisor.action_plan import ActionPlan
        from the_new_world.runtime.foreground.response_builder import ResponseBuilder

        builder = ResponseBuilder(llm_enabled=False)
        plan = ActionPlan(can_speak=True, primary_goal="respond", speak_mode="normal")

        result = builder.build("你好", plan)
        assert len(result) > 0
        assert "你好" in result

    def test_response_builder_uses_mock_llm_when_enabled(self):
        from the_new_world.supervisor.action_plan import ActionPlan
        from the_new_world.runtime.foreground.response_builder import ResponseBuilder
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.prompts.prompt_registry import PromptRegistry
        from the_new_world.prompts.response_prompt import create_response_prompt

        provider = MockLLMProvider("Mock LLM 回复")
        reg = PromptRegistry()
        reg.register(create_response_prompt())

        builder = ResponseBuilder(
            llm_provider=provider,
            prompt_registry=reg,
            llm_enabled=True,
        )
        plan = ActionPlan(can_speak=True, primary_goal="respond", speak_mode="normal")

        result = builder.build("你好", plan)
        assert "Mock LLM 回复" == result

    def test_response_builder_falls_back_when_llm_fails(self):
        from the_new_world.supervisor.action_plan import ActionPlan
        from the_new_world.runtime.foreground.response_builder import ResponseBuilder
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.prompts.prompt_registry import PromptRegistry
        from the_new_world.prompts.response_prompt import create_response_prompt

        class FailingProvider:
            def generate(self, request):
                raise RuntimeError("simulated failure")

        provider = FailingProvider()
        reg = PromptRegistry()
        reg.register(create_response_prompt())

        builder = ResponseBuilder(
            llm_provider=provider,
            prompt_registry=reg,
            llm_enabled=True,
        )
        plan = ActionPlan(can_speak=True, primary_goal="respond", speak_mode="normal")

        result = builder.build("你好", plan)
        assert len(result) > 0

    def test_llm_response_does_not_modify_action_plan(self):
        from the_new_world.supervisor.action_plan import ActionPlan
        from the_new_world.runtime.foreground.response_builder import ResponseBuilder
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.prompts.prompt_registry import PromptRegistry
        from the_new_world.prompts.response_prompt import create_response_prompt

        provider = MockLLMProvider("OK")
        reg = PromptRegistry()
        reg.register(create_response_prompt())

        builder = ResponseBuilder(llm_provider=provider, prompt_registry=reg, llm_enabled=True)
        plan = ActionPlan(can_speak=True, primary_goal="respond", speak_mode="normal")

        original_goal = plan.primary_goal
        builder.build("test", plan)

        assert plan.primary_goal == original_goal
        assert plan.can_speak is True


class TestProactiveResponseBuilder:
    def test_proactive_response_uses_mock_llm_when_enabled(self):
        from the_new_world.supervisor.action_plan import ActionPlan
        from the_new_world.runtime.foreground.proactive_response_builder import ProactiveResponseBuilder
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.prompts.prompt_registry import PromptRegistry
        from the_new_world.prompts.response_prompt import create_proactive_prompt

        provider = MockLLMProvider("主动提醒：别忘了那个任务。")
        reg = PromptRegistry()
        reg.register(create_proactive_prompt())

        builder = ProactiveResponseBuilder(
            llm_provider=provider,
            prompt_registry=reg,
            llm_enabled=True,
        )
        plan = ActionPlan(
            primary_goal="gentle_check_in",
            can_speak=True,
            speak_mode="gentle_presence",
            expression_style="gentle",
        )

        result = builder.build(plan)
        assert "主动提醒" in result

    def test_proactive_response_falls_back_to_template(self):
        from the_new_world.supervisor.action_plan import ActionPlan
        from the_new_world.runtime.foreground.proactive_response_builder import ProactiveResponseBuilder

        builder = ProactiveResponseBuilder(llm_enabled=False)
        plan = ActionPlan(
            primary_goal="gentle_check_in",
            can_speak=True,
            speak_mode="gentle_presence",
            expression_style="gentle",
        )

        result = builder.build(plan)
        assert len(result) > 0

    def test_proactive_response_is_short(self):
        from the_new_world.supervisor.action_plan import ActionPlan
        from the_new_world.runtime.foreground.proactive_response_builder import ProactiveResponseBuilder

        builder = ProactiveResponseBuilder(llm_enabled=False)
        plan = ActionPlan(
            primary_goal="gentle_check_in",
            can_speak=True,
            speak_mode="gentle_presence",
            expression_style="gentle",
        )

        result = builder.build(plan)
        assert "不用急着" in result or "我在" in result or "在。" in result or "在的" in result


class TestLLMFallback:
    def test_user_input_with_mock_llm_still_goes_through_orchestrator(self):
        from the_new_world.runtime.orchestrator.runtime_envelope import RuntimeEnvelope, EnvelopeSourceType

        trace = TraceStore()
        dispatcher = EventDispatcher()
        event_logger = EventLogger()
        supervisor = SupervisorKernel(trace_store=trace)
        supervisor.register_module(InputInterpreter())
        supervisor.register_module(EmotionInsightStub())
        supervisor.register_module(ContextCheckStub())

        orchestrator = RuntimeOrchestrator(
            supervisor=supervisor,
            dispatcher=dispatcher,
            event_logger=event_logger,
            trace_store=trace,
        )
        state = create_empty_runtime()

        envelope = RuntimeEnvelope(
            envelope_id="env_test_c9",
            source_type=EnvelopeSourceType.USER_INPUT,
            source_id="user",
            source_event_type="USER_INPUT",
            created_at_real=datetime.now(),
            created_at_world=datetime.now(),
            text="hello cycle9 test",
            priority=1.0,
            user_relevance=1.0,
        )

        result = orchestrator.handle_envelope(envelope, state)

        assert result.envelope_id == "env_test_c9"
        assert result.action_plan is not None

        bundles = result.context_bundle
        assert bundles.recent_context is not None
        assert bundles.session_context is not None

    def test_writeback_still_happens_after_llm_response(self):
        trace = TraceStore()
        dispatcher = EventDispatcher()
        event_logger = EventLogger()
        supervisor = SupervisorKernel(trace_store=trace)
        supervisor.register_module(InputInterpreter())
        supervisor.register_module(EmotionInsightStub())
        supervisor.register_module(ContextCheckStub())

        orchestrator = RuntimeOrchestrator(
            supervisor=supervisor,
            dispatcher=dispatcher,
            event_logger=event_logger,
            trace_store=trace,
        )
        state = create_empty_runtime()

        envelope = create_user_envelope(
            "test message",
            state.clock.real_now_time(),
            state.clock.world_now_time(),
        )

        result = orchestrator.handle_envelope(envelope, state)

        assert result.writeback_summary.user_memory_written is True
        user_msgs = state.short_term_memory.get_latest_user(1)
        assert len(user_msgs) == 1

    def test_action_plan_controls_should_emit_not_llm(self):
        from the_new_world.supervisor.action_plan import ActionPlan
        from the_new_world.runtime.foreground.response_builder import ResponseBuilder
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.prompts.prompt_registry import PromptRegistry
        from the_new_world.prompts.response_prompt import create_response_prompt

        provider = MockLLMProvider("some text")
        reg = PromptRegistry()
        reg.register(create_response_prompt())

        builder = ResponseBuilder(llm_provider=provider, prompt_registry=reg, llm_enabled=True)

        plan = ActionPlan(can_speak=False, primary_goal="wait", speak_mode="normal")
        result = builder.build("hello", plan)

        assert result == ""

    def test_runtime_orchestrator_respects_can_speak(self):
        trace = TraceStore()
        dispatcher = EventDispatcher()
        event_logger = EventLogger()
        supervisor = SupervisorKernel(trace_store=trace)
        supervisor.register_module(InputInterpreter())
        supervisor.register_module(EmotionInsightStub())
        supervisor.register_module(ContextCheckStub())

        orchestrator = RuntimeOrchestrator(
            supervisor=supervisor,
            dispatcher=dispatcher,
            event_logger=event_logger,
            trace_store=trace,
        )
        state = create_empty_runtime()

        envelope = create_user_envelope(
            "晚安，不说了",
            state.clock.real_now_time(),
            state.clock.world_now_time(),
        )

        result = orchestrator.handle_envelope(envelope, state)

        assert result.should_emit is not None


class TestEmotionInsightModule:
    def test_emotion_insight_stub_based(self):
        from the_new_world.core.contracts.module_contract import ModuleInput
        from the_new_world.supervisor.modules.emotion_insight_module import EmotionInsightModule

        state = create_empty_runtime()
        mod = EmotionInsightModule(llm_enabled=False)

        mi = ModuleInput(user_message="hello", event_type="USER_INPUT", context={})
        output = mod.process(state, mi)

        assert output is not None
        assert output.judgment == "emotional_unknown"

    def test_emotion_insight_with_mock_llm(self):
        from the_new_world.core.contracts.module_contract import ModuleInput
        from the_new_world.supervisor.modules.emotion_insight_module import EmotionInsightModule
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.llm.llm_router import LLMRouter
        from the_new_world.prompts.prompt_registry import PromptRegistry
        from the_new_world.prompts.emotion_prompt import create_emotion_prompt

        provider = MockLLMProvider()
        router = LLMRouter(provider=provider)
        reg = PromptRegistry()
        reg.register(create_emotion_prompt())

        state = create_empty_runtime()
        mod = EmotionInsightModule(llm_provider=provider, prompt_registry=reg, llm_enabled=True, llm_router=router)

        mi = ModuleInput(user_message="测试消息", event_type="USER_INPUT", context={})
        output = mod.process(state, mi)

        assert output is not None
        assert output.judgment == "neutral"

    def test_emotion_insight_falls_back_on_bad_json(self):
        from the_new_world.core.contracts.module_contract import ModuleInput
        from the_new_world.supervisor.modules.emotion_insight_module import EmotionInsightModule
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.llm.llm_router import LLMRouter
        from the_new_world.prompts.prompt_registry import PromptRegistry
        from the_new_world.prompts.emotion_prompt import create_emotion_prompt

        class BadJsonProvider:
            def generate(self, request):
                from the_new_world.llm.base import LLMResponse
                return LLMResponse(content="not valid json", provider="bad", model="bad", success=True)

        provider = BadJsonProvider()
        router = LLMRouter(provider=provider)
        reg = PromptRegistry()
        reg.register(create_emotion_prompt())

        state = create_empty_runtime()
        mod = EmotionInsightModule(llm_provider=provider, prompt_registry=reg, llm_enabled=True, llm_router=router)

        mi = ModuleInput(user_message="test", event_type="USER_INPUT", context={})
        output = mod.process(state, mi)

        assert output is not None
        assert output.judgment == "emotional_unknown"


class TestContextCheckModule:
    def test_context_check_stub_based(self):
        from the_new_world.core.contracts.module_contract import ModuleInput
        from the_new_world.supervisor.modules.context_check_module import ContextCheckModule

        state = create_empty_runtime()
        mod = ContextCheckModule(llm_enabled=False)

        mi = ModuleInput(user_message="hello", event_type="USER_INPUT", context={})
        output = mod.process(state, mi)

        assert output is not None
        assert output.judgment == "clean_context"

    def test_context_check_with_mock_llm(self):
        from the_new_world.core.contracts.module_contract import ModuleInput
        from the_new_world.supervisor.modules.context_check_module import ContextCheckModule
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.llm.llm_router import LLMRouter
        from the_new_world.prompts.prompt_registry import PromptRegistry
        from the_new_world.prompts.context_check_prompt import create_context_check_prompt

        provider = MockLLMProvider()
        router = LLMRouter(provider=provider)
        reg = PromptRegistry()
        reg.register(create_context_check_prompt())

        state = create_empty_runtime()
        mod = ContextCheckModule(llm_provider=provider, prompt_registry=reg, llm_enabled=True, llm_router=router)

        mi = ModuleInput(user_message="test", event_type="USER_INPUT", context={})
        output = mod.process(state, mi)

        assert output is not None
        assert output.judgment == "checked"
        assert output.state_impacts.get("needs_world_context") is True


class TestOpenAICompatibleProvider:
    def test_provider_returns_failure_when_not_configured(self):
        from the_new_world.llm.openai_compatible_provider import OpenAICompatibleConfig, OpenAICompatibleProvider
        from the_new_world.llm.base import LLMMessage, LLMRequest

        config = OpenAICompatibleConfig(base_url="")
        provider = OpenAICompatibleProvider(config=config)

        request = LLMRequest(messages=[LLMMessage(role="user", content="hello")])
        response = provider.generate(request)

        assert response.success is False
        assert "not_configured" in response.error.lower()


class TestTieredProvider:
    def test_tiered_provider_routes_by_task_type(self):
        from the_new_world.llm.tiered_provider import TieredProvider
        from the_new_world.llm.llm_config import LLMConfig, TierModelConfig
        from the_new_world.llm.base import LLMMessage, LLMRequest, LLMResponse
        from the_new_world.llm.task_type import LLMTaskType

        class SpyProvider:
            def __init__(self, name):
                self.name = name
                self.calls = []

            def generate(self, request):
                self.calls.append(request)
                return LLMResponse(
                    content=f"from_{self.name}",
                    provider=self.name,
                    model=self.name,
                    success=True,
                )

        cfg = LLMConfig(
            provider="siliconflow",
            base_url="https://fake.api/v1",
            api_key_env="TEST_KEY",
            cheap=TierModelConfig(model="cheap-model"),
            standard=TierModelConfig(model="standard-model"),
            top=TierModelConfig(model="top-model"),
        )

        tiered = TieredProvider(cfg)

        spy_cheap = SpyProvider("cheap")
        spy_standard = SpyProvider("standard")
        spy_top = SpyProvider("top")
        tiered._providers["cheap"] = spy_cheap
        tiered._providers["standard"] = spy_standard
        tiered._providers["top"] = spy_top
        tiered._initialized = True

        request = LLMRequest(messages=[LLMMessage(role="user", content="test")])

        r1 = tiered.generate_for_task(LLMTaskType.EMOTION_INSIGHT, request)
        assert r1.provider == "cheap"
        assert r1.raw["requested_tier"] == "cheap"
        assert r1.raw["actual_tier"] == "cheap"
        assert r1.raw["fallback_tier_used"] is False

        r2 = tiered.generate_for_task(LLMTaskType.RESPONSE_GENERATION, request)
        assert r2.provider == "standard"
        assert r2.raw["requested_tier"] == "standard"
        assert r2.raw["actual_tier"] == "standard"
        assert r2.raw["fallback_tier_used"] is False

    def test_tiered_provider_no_config_returns_failure(self):
        from the_new_world.llm.tiered_provider import TieredProvider
        from the_new_world.llm.llm_config import LLMConfig, TierModelConfig
        from the_new_world.llm.base import LLMMessage, LLMRequest
        from the_new_world.llm.task_type import LLMTaskType

        cfg = LLMConfig(provider="siliconflow")
        tiered = TieredProvider(cfg)

        request = LLMRequest(messages=[LLMMessage(role="user", content="test")])
        response = tiered.generate_for_task(LLMTaskType.RESPONSE_GENERATION, request)

        assert response.success is False

    def test_tiered_provider_falls_back_tier(self):
        from the_new_world.llm.tiered_provider import TieredProvider
        from the_new_world.llm.llm_config import LLMConfig, TierModelConfig
        from the_new_world.llm.base import LLMMessage, LLMRequest, LLMResponse
        from the_new_world.llm.task_type import LLMTaskType

        cfg = LLMConfig(
            provider="siliconflow",
            base_url="https://fake.api/v1",
            cheap=TierModelConfig(model="cheap-model"),
            standard=TierModelConfig(model=""),  # 没有 standard
            top=TierModelConfig(model=""),
        )

        tiered = TieredProvider(cfg)

        spy = type("Spy", (), {
            "generate": lambda self, req: LLMResponse(content="from_cheap", provider="cheap", model="cheap", success=True)
        })()
        tiered._providers["cheap"] = spy
        tiered._providers["standard"] = None
        tiered._providers["top"] = None
        tiered._initialized = True

        request = LLMRequest(messages=[LLMMessage(role="user", content="test")])
        response = tiered.generate_for_task(LLMTaskType.RESPONSE_GENERATION, request)

        assert response.success
        assert response.provider == "cheap"


class TestLLMConfigTiers:
    def test_llm_config_has_three_tiers(self):
        from the_new_world.llm.llm_config import LLMConfig

        cfg = LLMConfig()
        assert cfg.cheap.model != ""
        assert cfg.standard.model != ""
        assert cfg.top.model != ""

    def test_llm_config_task_tier_map_maps_tasks(self):
        from the_new_world.llm.llm_config import LLMConfig

        cfg = LLMConfig()
        assert cfg.TASK_TIER_MAP["emotion_insight"] == "cheap"
        assert cfg.TASK_TIER_MAP["response_generation"] == "standard"

    def test_llm_config_strict_init_default_false(self):
        from the_new_world.llm.llm_config import LLMConfig

        cfg = LLMConfig()
        assert cfg.strict_init is False
        assert cfg.runtime_mode == "dev"

    def test_tier_model_config_defaults(self):
        from the_new_world.llm.llm_config import TierModelConfig

        t = TierModelConfig()
        assert t.model == ""
        assert t.temperature == 0.4
        assert t.max_tokens == 800


class TestMockLLMJsonOutput:
    def test_mock_llm_returns_json_for_emotion_insight(self):
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.llm.base import LLMMessage, LLMRequest
        import json

        provider = MockLLMProvider()
        request = LLMRequest(
            messages=[LLMMessage(role="user", content="test")],
            response_format="json",
            metadata={"_task_type": "emotion_insight"},
        )
        response = provider.generate(request)

        assert response.success
        parsed = json.loads(response.content)
        assert "primary_emotion" in parsed
        assert "intensity" in parsed
        assert "risk_level" in parsed

    def test_mock_llm_returns_json_for_context_check(self):
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.llm.base import LLMMessage, LLMRequest
        import json

        provider = MockLLMProvider()
        request = LLMRequest(
            messages=[LLMMessage(role="user", content="test")],
            response_format="json",
            metadata={"_task_type": "context_check"},
        )
        response = provider.generate(request)

        assert response.success
        parsed = json.loads(response.content)
        assert "needs_memory_recall" in parsed
        assert "needs_world_context" in parsed

    def test_mock_llm_returns_proactive_response(self):
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.llm.base import LLMMessage, LLMRequest

        provider = MockLLMProvider()
        request = LLMRequest(
            messages=[LLMMessage(role="user", content="test")],
            metadata={"_task_type": "proactive_response", "proactive_goal": "gentle_check_in"},
        )
        response = provider.generate(request)

        assert response.success
        assert len(response.content) > 0

    def test_mock_llm_returns_default_text_when_no_task(self):
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.llm.base import LLMMessage, LLMRequest

        provider = MockLLMProvider()
        request = LLMRequest(
            messages=[LLMMessage(role="user", content="test")],
        )
        response = provider.generate(request)

        assert response.success
        assert response.content == "我先帮你把这件事捋清楚。"


class TestLLMRouterTrace:
    def test_llm_router_records_latency(self):
        from the_new_world.llm.llm_router import LLMRouter
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.llm.base import LLMMessage, LLMRequest
        from the_new_world.llm.task_type import LLMTaskType

        class SpyTraceStore:
            def __init__(self):
                self.steps = []

            def add_step(self, step):
                self.steps.append(step)

        spy = SpyTraceStore()
        provider = MockLLMProvider()
        router = LLMRouter(provider=provider, trace_store=spy)

        request = LLMRequest(messages=[LLMMessage(role="user", content="hello")])
        response = router.generate(LLMTaskType.RESPONSE_GENERATION, request, trace_id="test-001")

        assert response.success
        assert len(spy.steps) == 1
        step = spy.steps[0]
        assert "latency_ms" in step
        assert step["latency_ms"] >= 0
        assert step["response_format"] is None
        assert step["input_message_count"] == 1
        assert step["trace_id"] == "test-001"
        assert len(step["content_preview"]) > 0

    def test_llm_router_trace_includes_format_and_message_count(self):
        from the_new_world.llm.llm_router import LLMRouter
        from the_new_world.llm.mock_provider import MockLLMProvider
        from the_new_world.llm.base import LLMMessage, LLMRequest
        from the_new_world.llm.task_type import LLMTaskType

        class SpyTraceStore:
            def __init__(self):
                self.steps = []

            def add_step(self, step):
                self.steps.append(step)

        spy = SpyTraceStore()
        provider = MockLLMProvider()
        router = LLMRouter(provider=provider, trace_store=spy)

        request = LLMRequest(
            messages=[
                LLMMessage(role="system", content="sys"),
                LLMMessage(role="user", content="hello"),
            ],
            response_format="json",
        )
        router.generate(LLMTaskType.EMOTION_INSIGHT, request)

        step = spy.steps[0]
        assert step["response_format"] == "json"
        assert step["input_message_count"] == 2


class TestEmotionInsightValidation:
    def test_emotion_insight_clamps_intensity(self):
        from the_new_world.supervisor.modules.emotion_insight_module import EmotionInsightModule

        parsed = {"primary_emotion": "happy", "intensity": 5.0, "risk_level": "low"}
        result = EmotionInsightModule._validate_insight(parsed)
        assert result.intensity == 1.0

    def test_emotion_insight_clamps_negative_intensity(self):
        from the_new_world.supervisor.modules.emotion_insight_module import EmotionInsightModule

        parsed = {"primary_emotion": "sad", "intensity": -0.5, "risk_level": "low"}
        result = EmotionInsightModule._validate_insight(parsed)
        assert result.intensity == 0.0

    def test_emotion_insight_invalid_risk_level_defaults_low(self):
        from the_new_world.supervisor.modules.emotion_insight_module import EmotionInsightModule

        parsed = {"primary_emotion": "anxious", "intensity": 0.5, "risk_level": "extreme"}
        result = EmotionInsightModule._validate_insight(parsed)
        assert result.risk_level == "low"

    def test_emotion_insight_missing_fields_get_defaults(self):
        from the_new_world.supervisor.modules.emotion_insight_module import EmotionInsightModule

        parsed = {}
        result = EmotionInsightModule._validate_insight(parsed)
        assert result.primary_emotion == "neutral"
        assert result.intensity == 0.0
        assert result.needs_support is False
        assert result.risk_level == "low"
        assert result.short_reason == ""


class TestSafeBool:
    def test_safe_bool_true_bool(self):
        from the_new_world.llm.base import safe_bool
        assert safe_bool(True) is True

    def test_safe_bool_false_bool(self):
        from the_new_world.llm.base import safe_bool
        assert safe_bool(False) is False

    def test_safe_bool_string_true(self):
        from the_new_world.llm.base import safe_bool
        assert safe_bool("true") is True
        assert safe_bool("True") is True
        assert safe_bool("yes") is True
        assert safe_bool("1") is True

    def test_safe_bool_string_false_is_true_with_builtin(self):
        from the_new_world.llm.base import safe_bool
        assert bool("false") is True
        assert safe_bool("false") is False

    def test_safe_bool_int(self):
        from the_new_world.llm.base import safe_bool
        assert safe_bool(1) is True
        assert safe_bool(0) is False

    def test_safe_bool_none_returns_default(self):
        from the_new_world.llm.base import safe_bool
        assert safe_bool(None, default=False) is False
        assert safe_bool(None, default=True) is True

    def test_safe_bool_list_returns_default(self):
        from the_new_world.llm.base import safe_bool
        assert safe_bool([], default=False) is False


class TestTieredProviderFallbackTrace:
    def test_fallback_tier_records_actual_tier(self):
        from the_new_world.llm.tiered_provider import TieredProvider
        from the_new_world.llm.llm_config import LLMConfig, TierModelConfig
        from the_new_world.llm.base import LLMMessage, LLMRequest, LLMResponse
        from the_new_world.llm.task_type import LLMTaskType

        cfg = LLMConfig(
            provider="siliconflow",
            base_url="https://fake.api/v1",
            cheap=TierModelConfig(model="cheap-model"),
            standard=TierModelConfig(model=""),
            top=TierModelConfig(model=""),
        )

        tiered = TieredProvider(cfg)

        spy = type("Spy", (), {
            "generate": lambda self, req: LLMResponse(content="from_cheap", provider="cheap", model="cheap", success=True)
        })()
        tiered._providers["cheap"] = spy
        tiered._providers["standard"] = None
        tiered._providers["top"] = None
        tiered._initialized = True

        request = LLMRequest(messages=[LLMMessage(role="user", content="test")])
        response = tiered.generate_for_task(LLMTaskType.RESPONSE_GENERATION, request)

        assert response.success
        assert response.raw["requested_tier"] == "standard"
        assert response.raw["actual_tier"] == "cheap"
        assert response.raw["fallback_tier_used"] is True

    def test_tiered_provider_injects_temperature_and_max_tokens(self):
        from the_new_world.llm.tiered_provider import TieredProvider
        from the_new_world.llm.llm_config import LLMConfig, TierModelConfig
        from the_new_world.llm.base import LLMMessage, LLMRequest, LLMResponse
        from the_new_world.llm.task_type import LLMTaskType

        cfg = LLMConfig(
            provider="siliconflow",
            base_url="https://fake.api/v1",
            cheap=TierModelConfig(model="cheap-model", temperature=0.1, max_tokens=100),
            standard=TierModelConfig(model="std-model", temperature=0.5, max_tokens=500),
            top=TierModelConfig(model="top-model", temperature=0.9, max_tokens=1000),
        )

        tiered = TieredProvider(cfg)

        captured = {}

        spy = type("Spy", (), {
            "generate": lambda self, req: (
                captured.update({"temperature": req.temperature, "max_tokens": req.max_tokens}),
                LLMResponse(content="ok", provider="spy", model="spy", success=True),
            )[1]
        })()
        tiered._providers["cheap"] = spy
        tiered._providers["standard"] = spy
        tiered._providers["top"] = spy
        tiered._initialized = True

        request = LLMRequest(messages=[LLMMessage(role="user", content="test")])
        tiered.generate_for_task(LLMTaskType.EMOTION_INSIGHT, request)

        assert captured["temperature"] == 0.1
        assert captured["max_tokens"] == 100

        tiered.generate_for_task(LLMTaskType.RESPONSE_GENERATION, request)

        assert captured["temperature"] == 0.5
        assert captured["max_tokens"] == 500


class TestSafeFloat:
    def test_safe_float_string_number(self):
        from the_new_world.llm.safe_parse import safe_float
        assert safe_float("0.8") == 0.8

    def test_safe_float_non_numeric_string_returns_default(self):
        from the_new_world.llm.safe_parse import safe_float
        assert safe_float("中等", default=0.0) == 0.0

    def test_safe_float_clamp_max(self):
        from the_new_world.llm.safe_parse import safe_float
        assert safe_float(2.0, default=0.0, min_value=0.0, max_value=1.0) == 1.0

    def test_safe_float_clamp_min(self):
        from the_new_world.llm.safe_parse import safe_float
        assert safe_float(-1.0, default=0.0, min_value=0.0, max_value=1.0) == 0.0

    def test_safe_float_none_returns_default(self):
        from the_new_world.llm.safe_parse import safe_float
        assert safe_float(None, default=0.5) == 0.5


class TestJsonFencedBlock:
    def test_parse_fenced_json_block(self):
        from the_new_world.llm.json_utils import parse_json_object_safely
        text = '```json\n{"needs_support": true}\n```'
        parsed, mode = parse_json_object_safely(text)
        assert mode == "fenced"
        assert parsed["needs_support"] is True

    def test_parse_fenced_no_language_tag(self):
        from the_new_world.llm.json_utils import parse_json_object_safely
        text = '```\n{"key": "value"}\n```'
        parsed, mode = parse_json_object_safely(text)
        assert mode == "fenced"
        assert parsed["key"] == "value"

    def test_parse_direct_json(self):
        from the_new_world.llm.json_utils import parse_json_object_safely
        text = '{"primary_emotion": "sad"}'
        parsed, mode = parse_json_object_safely(text)
        assert mode == "direct"
        assert parsed["primary_emotion"] == "sad"

    def test_parse_json_with_prefix_text(self):
        from the_new_world.llm.json_utils import parse_json_object_safely
        text = '好的，分析如下：\n{"primary_emotion": "anxious"}'
        parsed, mode = parse_json_object_safely(text)
        assert mode == "extracted"
        assert parsed["primary_emotion"] == "anxious"

    def test_parse_json_failed(self):
        from the_new_world.llm.json_utils import parse_json_object_safely
        text = "这段话没有JSON"
        parsed, mode = parse_json_object_safely(text)
        assert mode == "failed"
        assert parsed == {}


class TestResponseFormatMapping:
    def test_json_maps_to_json_object(self):
        from the_new_world.llm.openai_compatible_provider import OpenAICompatibleProvider, OpenAICompatibleConfig
        from the_new_world.llm.base import LLMMessage, LLMRequest
        import json as _json

        provider = OpenAICompatibleProvider(OpenAICompatibleConfig(
            base_url="https://fake.api/v1",
            api_key_env="TEST_KEY_FOR_MAPPING",
            model="test-model",
        ))

        captured_body = {}

        original_dumps = _json.dumps

        def mock_dumps(obj, **kwargs):
            nonlocal captured_body
            captured_body = obj
            return original_dumps(obj, **kwargs)

        import unittest.mock
        with unittest.mock.patch.dict("os.environ", {"TEST_KEY_FOR_MAPPING": "sk-test"}):
            with unittest.mock.patch("json.dumps", side_effect=mock_dumps):
                with unittest.mock.patch("urllib.request.urlopen") as mock_urlopen:
                    mock_resp = unittest.mock.MagicMock()
                    mock_resp.read.return_value = _json.dumps({
                        "choices": [{"message": {"content": "ok"}}]
                    }).encode()
                    mock_resp.__enter__ = lambda s: s
                    mock_resp.__exit__ = unittest.mock.MagicMock(return_value=False)
                    mock_urlopen.return_value = mock_resp

                    request = LLMRequest(
                        messages=[LLMMessage(role="user", content="test")],
                        response_format="json",
                    )
                    provider.generate(request)

        assert captured_body["response_format"] == {"type": "json_object"}


class TestEmptyContentFailure:
    def test_empty_content_returns_failure(self):
        from the_new_world.llm.openai_compatible_provider import OpenAICompatibleProvider, OpenAICompatibleConfig
        from the_new_world.llm.base import LLMMessage, LLMRequest
        import json as _json
        import unittest.mock

        provider = OpenAICompatibleProvider(OpenAICompatibleConfig(
            base_url="https://fake.api/v1",
            api_key_env="TEST_KEY_EMPTY",
            model="test-model",
        ))

        with unittest.mock.patch.dict("os.environ", {"TEST_KEY_EMPTY": "sk-test"}):
            with unittest.mock.patch("urllib.request.urlopen") as mock_urlopen:
                mock_resp = unittest.mock.MagicMock()
                mock_resp.read.return_value = _json.dumps({
                    "choices": [{"message": {"content": ""}}]
                }).encode()
                mock_resp.__enter__ = lambda s: s
                mock_resp.__exit__ = unittest.mock.MagicMock(return_value=False)
                mock_urlopen.return_value = mock_resp

                request = LLMRequest(messages=[LLMMessage(role="user", content="test")])
                response = provider.generate(request)

        assert response.success is False
        assert response.error == "empty_content"


class TestActualTierTrace:
    def test_fallback_tier_trace_in_router(self):
        from the_new_world.llm.llm_router import LLMRouter
        from the_new_world.llm.tiered_provider import TieredProvider
        from the_new_world.llm.llm_config import LLMConfig, TierModelConfig
        from the_new_world.llm.base import LLMMessage, LLMRequest, LLMResponse
        from the_new_world.llm.task_type import LLMTaskType

        cfg = LLMConfig(
            provider="siliconflow",
            base_url="https://fake.api/v1",
            cheap=TierModelConfig(model="cheap-model"),
            standard=TierModelConfig(model=""),
            top=TierModelConfig(model=""),
        )

        tiered = TieredProvider(cfg)

        spy = type("Spy", (), {
            "generate": lambda self, req: LLMResponse(content="from_cheap", provider="cheap", model="cheap", success=True)
        })()
        tiered._providers["cheap"] = spy
        tiered._providers["standard"] = None
        tiered._providers["top"] = None
        tiered._initialized = True

        class SpyTraceStore:
            def __init__(self):
                self.steps = []
            def add_step(self, step):
                self.steps.append(step)

        trace = SpyTraceStore()
        router = LLMRouter(provider=tiered, trace_store=trace)

        request = LLMRequest(messages=[LLMMessage(role="user", content="test")])
        router.generate(LLMTaskType.RESPONSE_GENERATION, request)

        step = trace.steps[0]
        assert step["requested_tier"] == "standard"
        assert step["tier"] == "cheap"
        assert step["fallback_tier_used"] is True
