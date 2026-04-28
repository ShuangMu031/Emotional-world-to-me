from datetime import datetime, timedelta

import pytest

from the_new_world.config.default_config import DefaultConfig
from the_new_world.config.proactive_config import ProactiveConfig
from the_new_world.config.persona_config import PersonaConfig
from the_new_world.config.time_config import TimeConfig
from the_new_world.core.state.runtime_state import RuntimeState, create_empty_runtime
from the_new_world.core.observability.trace_store import TraceStore
from the_new_world.supervisor.action_plan import ActionPlan, FROZEN_FIELDS
from the_new_world.supervisor.proactive_guard import ProactiveGuard, GuardDecision
from the_new_world.triggers.trigger_candidate import TriggerCandidate, TriggerSourceType
from the_new_world.triggers.trigger_registry import TriggerRegistry, TriggerSource
from the_new_world.prompts.persona_profile import PersonaProfile
from the_new_world.prompts.persona_prompt import PersonaPromptComposer, _scenario_table


def _make_state() -> RuntimeState:
    return create_empty_runtime(config=DefaultConfig(), time_config=TimeConfig())


class TestActionPlanFrozenFields:
    def test_frozen_fields_tuple_exists(self):
        assert isinstance(FROZEN_FIELDS, tuple)
        assert len(FROZEN_FIELDS) > 0

    def test_primary_goal_is_frozen(self):
        assert "primary_goal" in FROZEN_FIELDS

    def test_module_outputs_not_frozen(self):
        assert "module_outputs" not in FROZEN_FIELDS

    def test_to_dict_excludes_module_outputs(self):
        plan = ActionPlan(
            primary_goal="test",
            module_outputs={"mod1": "val1"},
        )
        d = plan.to_dict()
        assert "module_outputs" not in d

    def test_to_full_dict_includes_module_outputs(self):
        plan = ActionPlan(
            primary_goal="test",
            module_outputs={"mod1": "val1"},
        )
        d = plan.to_full_dict()
        assert "module_outputs" in d
        assert d["module_outputs"]["mod1"] == "val1"

    def test_emotion_priority_is_frozen(self):
        assert "emotion_priority" in FROZEN_FIELDS

    def test_all_frozen_fields_in_to_dict(self):
        plan = ActionPlan(primary_goal="test")
        d = plan.to_dict()
        for field_name in FROZEN_FIELDS:
            assert field_name in d, f"{field_name} missing from to_dict()"


class TestProactiveConfig:
    def test_default_values(self):
        cfg = ProactiveConfig()
        assert cfg.max_consecutive_proactive == 2
        assert cfg.min_trust_for_proactive == 0.2
        assert cfg.min_user_relevance == 0.3

    def test_custom_values(self):
        cfg = ProactiveConfig(
            max_consecutive_proactive=5,
            min_trust_for_proactive=0.5,
        )
        assert cfg.max_consecutive_proactive == 5
        assert cfg.min_trust_for_proactive == 0.5

    def test_default_config_has_proactive(self):
        dc = DefaultConfig()
        assert isinstance(dc.proactive, ProactiveConfig)

    def test_guard_uses_config(self):
        cfg = ProactiveConfig(max_consecutive_proactive=10)
        guard = ProactiveGuard(config=cfg)
        assert guard.config.max_consecutive_proactive == 10

    def test_guard_respects_custom_consecutive_limit(self):
        cfg = ProactiveConfig(max_consecutive_proactive=10)
        guard = ProactiveGuard(config=cfg)
        state = _make_state()
        state.session.consecutive_assistant_turns = 5
        now = datetime.now()
        candidate = TriggerCandidate(
            candidate_id="tc_test",
            source_type=TriggerSourceType.FOLLOWUP,
            source_id="fh_123",
            reason="test",
            created_at_real=now,
            created_at_world=now,
            user_relevance=0.7,
        )
        decision = guard.evaluate(candidate, state)
        assert decision.allowed


class TestPersonaConfigEnhancements:
    def test_scenario_expressions_default(self):
        cfg = PersonaConfig()
        assert isinstance(cfg.scenario_expressions, dict)
        assert "user_anxious" in cfg.scenario_expressions
        assert "proactive_contact" in cfg.scenario_expressions

    def test_proactive_allowed_reasons(self):
        cfg = PersonaConfig()
        assert isinstance(cfg.proactive_allowed_reasons, list)
        assert len(cfg.proactive_allowed_reasons) > 0

    def test_proactive_forbidden_reasons(self):
        cfg = PersonaConfig()
        assert isinstance(cfg.proactive_forbidden_reasons, list)
        assert len(cfg.proactive_forbidden_reasons) > 0

    def test_proactive_style_examples(self):
        cfg = PersonaConfig()
        assert isinstance(cfg.proactive_style_examples, list)
        assert len(cfg.proactive_style_examples) > 0


class TestPersonaProfileSync:
    def test_from_config_copies_scenario_expressions(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        assert profile.scenario_expressions == dict(cfg.scenario_expressions)

    def test_from_config_copies_proactive_rules(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        assert profile.proactive_allowed_reasons == list(cfg.proactive_allowed_reasons)
        assert profile.proactive_forbidden_reasons == list(cfg.proactive_forbidden_reasons)
        assert profile.proactive_style_examples == list(cfg.proactive_style_examples)


class TestScenarioTable:
    def test_basic_table(self):
        scenarios = {"user_anxious": "先承接情绪", "user_casual": "轻松自然"}
        result = _scenario_table(scenarios)
        assert "| 场景 | 表达方式 |" in result
        assert "用户焦虑" in result
        assert "先承接情绪" in result

    def test_unknown_key_uses_key_as_label(self):
        scenarios = {"custom_key": "custom value"}
        result = _scenario_table(scenarios)
        assert "custom_key" in result


class TestPersonaPromptComposerEnhanced:
    def test_base_prompt_includes_scenario_expressions(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        composer = PersonaPromptComposer(profile=profile)
        result = composer.build_base_prompt()
        assert "场景表达模式" in result.system_prompt

    def test_base_prompt_includes_proactive_rules(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        composer = PersonaPromptComposer(profile=profile)
        result = composer.build_base_prompt()
        assert "主动联系规则" in result.system_prompt
        assert "允许主动" in result.system_prompt
        assert "禁止主动" in result.system_prompt

    def test_base_prompt_includes_style_examples(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        composer = PersonaPromptComposer(profile=profile)
        result = composer.build_base_prompt()
        assert "主动消息风格示例" in result.system_prompt

    def test_empty_scenario_no_section(self):
        cfg = PersonaConfig()
        cfg.behavior.scenario_expressions = {}
        profile = PersonaProfile.from_config(cfg)
        composer = PersonaPromptComposer(profile=profile)
        result = composer.build_base_prompt()
        assert "场景表达模式" not in result.system_prompt

    def test_empty_proactive_no_section(self):
        cfg = PersonaConfig()
        cfg.boundary.proactive_allowed_reasons = []
        cfg.boundary.proactive_forbidden_reasons = []
        profile = PersonaProfile.from_config(cfg)
        composer = PersonaPromptComposer(profile=profile)
        result = composer.build_base_prompt()
        assert "主动联系规则" not in result.system_prompt

    def test_runtime_prompt_includes_action_plan(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        composer = PersonaPromptComposer(profile=profile)
        plan = ActionPlan(
            primary_goal="gentle_check_in",
            speak_mode="gentle_presence",
            max_sentences=2,
        )
        result = composer.build_runtime_prompt(action_plan=plan)
        assert "gentle_check_in" in result.developer_prompt
        assert "gentle_presence" in result.developer_prompt


class TestTriggerRegistryTraceErrors:
    def test_error_recorded_to_trace_store(self):
        trace = TraceStore()
        trace.start_trace("test")
        registry = TriggerRegistry(trace_store=trace)

        class FailingSource(TriggerSource):
            def source_type(self) -> str:
                return "failing"
            def collect(self, state):
                raise RuntimeError("source failed")

        registry.register(FailingSource())
        state = _make_state()
        candidates = registry.collect_all(state)
        assert candidates == []
        trace.end_trace("done")
        recent = trace.get_recent(1)
        assert len(recent) == 1
        error_steps = [s for s in recent[0].steps if s.get("step") == "trigger_source_error"]
        assert len(error_steps) == 1
        assert "source failed" in error_steps[0]["error"]
        assert error_steps[0]["source_type"] == "failing"

    def test_no_trace_store_graceful(self):
        registry = TriggerRegistry()

        class FailingSource(TriggerSource):
            def source_type(self) -> str:
                return "failing"
            def collect(self, state):
                raise RuntimeError("source failed")

        registry.register(FailingSource())
        state = _make_state()
        candidates = registry.collect_all(state)
        assert candidates == []


class TestContextAssemblerTraceErrors:
    def test_assembly_errors_in_bundle(self):
        from the_new_world.runtime.orchestrator.context_assembler import ContextBundle
        bundle = ContextBundle(
            assembly_errors=["digest_context: something failed"]
        )
        d = bundle.to_dict()
        assert "assembly_errors" in d
        assert len(d["assembly_errors"]) == 1


class TestWritebackSummaryPersistErrors:
    def test_persist_errors_in_to_dict(self):
        from the_new_world.runtime.orchestrator.writeback_manager import WritebackSummary
        summary = WritebackSummary(
            persist_errors=["short_term_memory: disk full"]
        )
        d = summary.to_dict()
        assert "persist_errors" in d
        assert d["persist_errors"][0] == "short_term_memory: disk full"


class TestConfigIntegration:
    def test_default_config_proactive_connected(self):
        dc = DefaultConfig()
        guard = ProactiveGuard(config=dc.proactive)
        assert guard.config.max_consecutive_proactive == dc.proactive.max_consecutive_proactive

    def test_time_config_tick_interval(self):
        tc = TimeConfig()
        assert tc.background_tick_interval_seconds == 60.0

    def test_custom_proactive_config_through_default(self):
        pc = ProactiveConfig(max_consecutive_proactive=5, min_trust_for_proactive=0.4)
        dc = DefaultConfig(proactive=pc)
        assert dc.proactive.max_consecutive_proactive == 5
        assert dc.proactive.min_trust_for_proactive == 0.4


class TestForegroundInputCreatesRuntimeEnvelope:
    def test_user_input_creates_envelope(self):
        from the_new_world.runtime.orchestrator.runtime_envelope import (
            create_user_envelope,
            RuntimeEnvelope,
            EnvelopeSourceType,
        )
        state = _make_state()
        now = state.clock.real_now_time()
        world_now = state.clock.world_now_time()
        envelope = create_user_envelope("hello", now, world_now)
        assert isinstance(envelope, RuntimeEnvelope)
        assert envelope.source_type == EnvelopeSourceType.USER_INPUT
        assert envelope.text == "hello"
        assert envelope.requires_response

    def test_envelope_to_dict_has_payload_preview(self):
        from the_new_world.runtime.orchestrator.runtime_envelope import create_user_envelope
        state = _make_state()
        envelope = create_user_envelope(
            "hello",
            state.clock.real_now_time(),
            state.clock.world_now_time(),
        )
        d = envelope.to_dict()
        assert "payload_keys" in d
        assert "payload_preview" in d
        assert isinstance(d["payload_keys"], list)
        assert isinstance(d["payload_preview"], dict)


class TestBackgroundTriggerMustGoThroughGuard:
    def test_outbound_candidate_preserves_proactive_goal(self):
        from the_new_world.runtime.orchestrator.outbound_dispatcher import OutboundDispatcher
        from the_new_world.runtime.orchestrator.runtime_orchestrator import RuntimeOrchestrator

        state = _make_state()

        now = datetime.now()
        candidate = TriggerCandidate(
            candidate_id="tc_test",
            source_type=TriggerSourceType.FOLLOWUP,
            source_id="fh_123",
            reason="gentle check in",
            created_at_real=now,
            created_at_world=now,
            priority=0.7,
            user_relevance=0.7,
            proactive_goal="gentle_check_in",
            suggested_style="gentle",
            confidence=0.8,
            payload={"hook_type": "gentle_check_in"},
            tags=["test"],
        )
        state.plan_state.add_outbound_candidate(candidate)

        guard = ProactiveGuard()
        dispatcher = OutboundDispatcher(
            orchestrator=None,
            guard=guard,
        )

        envelope = dispatcher._envelope_from_trigger_candidate(candidate, state)
        assert envelope is not None
        assert "proactive_goal" in envelope.payload
        assert envelope.payload["proactive_goal"] == "gentle_check_in"
        assert envelope.payload["suggested_style"] == "gentle"
        assert envelope.payload["confidence"] == 0.8
        assert envelope.payload["trigger_type"] == TriggerSourceType.FOLLOWUP.value

    def test_followup_trigger_passes_guard_check(self):
        guard = ProactiveGuard()
        state = _make_state()
        now = datetime.now()

        candidate = TriggerCandidate(
            candidate_id="tc_test",
            source_type=TriggerSourceType.FOLLOWUP,
            source_id="fh_123",
            reason="gentle check in",
            created_at_real=now,
            created_at_world=now,
            user_relevance=0.7,
            proactive_goal="gentle_check_in",
        )
        decision = guard.evaluate(candidate, state)
        assert decision.allowed


class TestProactiveDispatchUpdatesSessionCounters:
    def test_mark_assistant_proactive_sent_updates_fields(self):
        state = _make_state()
        now = datetime.now()
        state.session.mark_assistant_proactive_sent(now=now)

        assert state.session.last_speaker == "assistant"
        assert state.session.last_assistant_message_at == now
        assert state.session.consecutive_assistant_turns == 1
        assert state.session.assistant_proactive_streak == 1
        assert state.session.assistant_messages_since_user == 1
        assert state.session.recent_proactive_count == 1

    def test_mark_assistant_proactive_sent_twice_accumulates(self):
        state = _make_state()
        now = datetime.now()
        state.session.mark_assistant_proactive_sent(now=now)
        state.session.mark_assistant_proactive_sent(now=now)
        assert state.session.consecutive_assistant_turns == 2
        assert state.session.assistant_proactive_streak == 2
        assert state.session.assistant_messages_since_user == 2
        assert state.session.recent_proactive_count == 2

    def test_proactive_window_reset(self):
        state = _make_state()
        old_time = datetime.now() - timedelta(seconds=600)
        state.session.recent_proactive_window_started_at = old_time
        state.session.recent_proactive_count = 5

        now = datetime.now()
        state.session.mark_assistant_proactive_sent(
            now=now,
            proactive_window_seconds=300.0,
        )
        assert state.session.recent_proactive_count == 1
        assert state.session.recent_proactive_window_started_at == now


class TestBackgroundTickTraceNotLostWhenProactiveDispatch:
    def test_trace_stack_nesting(self):
        trace = TraceStore()
        trace.start_trace("BACKGROUND_TICK")
        trace.add_step({"step": "tick_start"})

        trace.start_trace("ORCHESTRATOR_PROACTIVE")
        trace.add_step({"step": "proactive_step"})

        inner = trace.end_trace("proactive_done")
        assert inner is not None
        assert inner.event_type == "ORCHESTRATOR_PROACTIVE"
        inner_steps = [s for s in inner.steps if s.get("step") == "proactive_step"]
        assert len(inner_steps) == 1

        trace.add_step({"step": "tick_continue"})

        outer = trace.end_trace("tick_done")
        assert outer is not None
        assert outer.event_type == "BACKGROUND_TICK"
        outer_steps = [s for s in outer.steps if s.get("step") == "tick_continue"]
        assert len(outer_steps) == 1

    def test_trace_depth_tracks_nesting(self):
        trace = TraceStore()
        assert trace.trace_depth == 0
        trace.start_trace("A")
        assert trace.trace_depth == 1
        trace.start_trace("B")
        assert trace.trace_depth == 2
        trace.end_trace("done")
        assert trace.trace_depth == 1
        trace.end_trace("done")
        assert trace.trace_depth == 0

    def test_add_step_goes_to_current_trace(self):
        trace = TraceStore()
        trace.start_trace("OUTER")
        trace.add_step({"step": "outer_step"})
        trace.start_trace("INNER")
        trace.add_step({"step": "inner_step"})

        inner = trace.end_trace("inner_done")
        outer = trace.end_trace("outer_done")

        assert inner is not None
        inner_steps = [s for s in inner.steps if s.get("step") == "inner_step"]
        assert len(inner_steps) == 1
        outer_steps = [s for s in outer.steps if s.get("step") == "outer_step"]
        assert len(outer_steps) == 1

        inner_steps_outer = [s for s in inner.steps if s.get("step") == "outer_step"]
        assert len(inner_steps_outer) == 0


class TestSupervisorUsesContextBundleWhenAvailable:
    def test_process_with_context_bundle(self):
        from the_new_world.supervisor.supervisor_kernel import SupervisorKernel
        from the_new_world.runtime.orchestrator.context_assembler import ContextBundle
        from the_new_world.supervisor.modules.input_interpreter import InputInterpreter
        from the_new_world.memory.short_term_recall import ShortTermRecall

        kernel = SupervisorKernel()
        kernel.register_module(InputInterpreter())

        state = _make_state()

        recent_context = ShortTermRecall().recall(state.short_term_memory)

        context_bundle = ContextBundle(
            recent_context=recent_context,
            event_context=None,
            startup_context=None,
            world_context={"ambient": {}},
        )

        plan = kernel.process(
            state=state,
            user_message="hello",
            event_type="USER_INPUT",
            context_bundle=context_bundle,
        )
        assert plan.primary_goal != "wait"


class TestRuntimeEnvelopeToDictContainsPayloadPreview:
    def test_payload_preview_truncates_long_values(self):
        from the_new_world.runtime.orchestrator.runtime_envelope import (
            RuntimeEnvelope,
            EnvelopeSourceType,
        )
        now = datetime.now()
        long_value = "x" * 200
        envelope = RuntimeEnvelope(
            envelope_id="env_test",
            source_type=EnvelopeSourceType.WORLD_EVENT_CANDIDATE,
            source_id="wev_123",
            source_event_type="WORLD_EVENT",
            created_at_real=now,
            created_at_world=now,
            text="test",
            payload={"long_key": long_value},
        )
        d = envelope.to_dict()
        assert "payload_keys" in d
        assert "long_key" in d["payload_keys"]
        preview = d["payload_preview"]["long_key"]
        assert len(preview) <= 120
        assert preview == long_value[:120]

    def test_payload_preview_handles_non_string_values(self):
        from the_new_world.runtime.orchestrator.runtime_envelope import (
            RuntimeEnvelope,
            EnvelopeSourceType,
        )
        now = datetime.now()
        envelope = RuntimeEnvelope(
            envelope_id="env_test",
            source_type=EnvelopeSourceType.WORLD_EVENT_CANDIDATE,
            source_id="wev_123",
            source_event_type="WORLD_EVENT",
            created_at_real=now,
            created_at_world=now,
            text="test",
            payload={"num": 42, "flag": True},
        )
        d = envelope.to_dict()
        assert d["payload_preview"]["num"] == "42"
        assert d["payload_preview"]["flag"] == "True"


class TestPersonaShenLuxi:
    def test_persona_name_is_shen_luxi(self):
        cfg = PersonaConfig()
        assert cfg.name == "沈鹿溪"
        assert cfg.alias == "鹿溪"
        assert cfg.identity.persona_id == "shen_luxi_v1"

    def test_persona_has_fictional_shell(self):
        cfg = PersonaConfig()
        assert "密室逃脱" in cfg.identity.fictional_shell
        assert "配音演员" in cfg.identity.fictional_shell

    def test_persona_boundary_forbids_real_human_claim(self):
        cfg = PersonaConfig()
        assert cfg.boundary.no_real_human_claim is True

    def test_persona_boundary_forbids_romantic_dependency(self):
        cfg = PersonaConfig()
        assert cfg.boundary.no_romantic_dependency is True

    def test_persona_boundary_forbids_direct_memory_write(self):
        cfg = PersonaConfig()
        assert cfg.boundary.no_direct_memory_write is True

    def test_persona_boundary_forbids_direct_tool_call(self):
        cfg = PersonaConfig()
        assert cfg.boundary.no_direct_tool_call is True

    def test_persona_boundary_forbids_bypass_supervisor(self):
        cfg = PersonaConfig()
        assert cfg.boundary.no_bypass_supervisor is True

    def test_persona_has_voice_texture(self):
        cfg = PersonaConfig()
        assert "沙哑" in cfg.voice.voice_texture

    def test_engineering_mode_has_low_persona_intensity(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        assert profile.get_intensity("engineering") == 0.25
        assert profile.get_intensity("engineering") < profile.get_intensity("emotion_support")

    def test_emotion_mode_has_higher_persona_intensity(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        assert profile.get_intensity("emotion_support") == 0.70
        assert profile.get_intensity("emotion_support") > profile.get_intensity("daily_chat")

    def test_safety_mode_has_lowest_intensity(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        intensities = profile.persona_intensity
        min_mode = min(intensities, key=intensities.get)
        assert min_mode == "safety_or_crisis"

    def test_runtime_prompt_does_not_dump_full_lore_by_default(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        composer = PersonaPromptComposer(profile=profile)
        result = composer.build_base_prompt()
        assert "银行卡余额" not in result.system_prompt
        assert "花呗" not in result.system_prompt
        assert "赵一鸣" not in result.system_prompt
        assert "苏棠" not in result.system_prompt
        assert "林安安" not in result.system_prompt

    def test_persona_prompt_mentions_no_direct_memory_write(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        composer = PersonaPromptComposer(profile=profile)
        result = composer.build_base_prompt()
        assert "不直接写入记忆" in result.developer_prompt

    def test_persona_prompt_mentions_no_direct_tool_call(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        composer = PersonaPromptComposer(profile=profile)
        result = composer.build_base_prompt()
        assert "不直接触发工具" in result.developer_prompt

    def test_persona_prompt_mentions_no_bypass_supervisor(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        composer = PersonaPromptComposer(profile=profile)
        result = composer.build_base_prompt()
        assert "Supervisor" in result.system_prompt or "Supervisor" in result.developer_prompt

    def test_persona_prompt_contains_forbidden_patterns(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        composer = PersonaPromptComposer(profile=profile)
        result = composer.build_base_prompt()
        assert "禁止表达" in result.system_prompt
        assert "不要称呼用户为" in result.system_prompt

    def test_persona_prompt_contains_catchphrases(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        composer = PersonaPromptComposer(profile=profile)
        result = composer.build_base_prompt()
        assert "口头禅候选" in result.system_prompt
        assert "别急" in result.system_prompt

    def test_persona_prompt_has_intensity_section(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        composer = PersonaPromptComposer(profile=profile)
        result = composer.build_base_prompt()
        assert "人格强度" in result.system_prompt

    def test_runtime_prompt_includes_persona_mode(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        composer = PersonaPromptComposer(profile=profile)
        result = composer.build_runtime_prompt(persona_mode="engineering")
        assert "persona_intensity: 25%" in result.developer_prompt
        assert "engineering" in result.developer_prompt

    def test_lore_not_injected_into_system_prompt(self):
        cfg = PersonaConfig()
        profile = PersonaProfile.from_config(cfg)
        profile.lore_enabled = False
        composer = PersonaPromptComposer(profile=profile)
        result = composer.build_base_prompt()
        # Lore details should NOT be in system prompt
        assert "麦克风" not in result.system_prompt
        assert "赵一鸣" not in result.system_prompt
        # But fictional_shell is part of the identity, not lore
        assert "密室逃脱NPC" in result.system_prompt

    def test_forbidden_patterns_include_no_master(self):
        cfg = PersonaConfig()
        for pattern in cfg.boundary.forbidden_patterns:
            if "主人" in pattern:
                return
        pytest.fail("forbidden_patterns must include rule about '主人'")

    def test_proactive_templates_are_luxi_style(self):
        from the_new_world.runtime.foreground.proactive_response_builder import GENTLE_CHECK_IN_TEMPLATES
        assert any("不用急着" in t for t in GENTLE_CHECK_IN_TEMPLATES)
        assert not any("主人" in t for t in GENTLE_CHECK_IN_TEMPLATES)
        assert not any("想你" in t for t in GENTLE_CHECK_IN_TEMPLATES)

    def test_reconnect_templates_are_luxi_style(self):
        from the_new_world.runtime.foreground.proactive_response_builder import RECONNECT_TEMPLATES
        assert any("回来" in t for t in RECONNECT_TEMPLATES)
        assert any("我在" in t for t in RECONNECT_TEMPLATES)

    def test_supportive_presence_templates_are_luxi_style(self):
        from the_new_world.runtime.foreground.proactive_response_builder import SUPPORTIVE_PRESENCE_TEMPLATES
        assert any("我在" in t for t in SUPPORTIVE_PRESENCE_TEMPLATES)
        assert any("缓" in t for t in SUPPORTIVE_PRESENCE_TEMPLATES)
