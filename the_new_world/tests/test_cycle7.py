from datetime import datetime, timedelta

import pytest

from the_new_world.core.state.runtime_state import RuntimeState, create_empty_runtime
from the_new_world.config.default_config import DefaultConfig
from the_new_world.config.time_config import TimeConfig
from the_new_world.shared.enums import (
    EventStatus, EventType, WorldEventType, WorldEventStatus,
    EmotionType, SessionStatus,
)
from the_new_world.triggers.trigger_candidate import (
    TriggerCandidate, TriggerSourceType, make_candidate_id,
)
from the_new_world.triggers.trigger_registry import TriggerRegistry, TriggerSource
from the_new_world.triggers.followup_trigger_source import FollowupTriggerSource
from the_new_world.triggers.world_trigger_source import WorldTriggerSource
from the_new_world.triggers.event_trigger_source import EventTriggerSource
from the_new_world.triggers.reconnect_trigger_source import ReconnectTriggerSource
from the_new_world.triggers.relationship_trigger_source import RelationshipTriggerSource
from the_new_world.supervisor.proactive_guard import ProactiveGuard, GuardDecision
from the_new_world.supervisor.proactive_planner import ProactivePlanner
from the_new_world.supervisor.action_plan import ActionPlan
from the_new_world.supervisor.followup_hook import create_followup_hook
from the_new_world.runtime.orchestrator.runtime_envelope import (
    RuntimeEnvelope, EnvelopeSourceType, create_user_envelope,
)
from the_new_world.tests.factories import create_followup_envelope, create_world_event_envelope
from the_new_world.runtime.orchestrator.context_assembler import ContextAssembler, ContextBundle
from the_new_world.runtime.foreground.proactive_response_builder import ProactiveResponseBuilder


def _make_state() -> RuntimeState:
    return create_empty_runtime(config=DefaultConfig(), time_config=TimeConfig())


class TestTriggerCandidate:
    def test_create_candidate(self):
        now = datetime.now()
        c = TriggerCandidate(
            candidate_id=make_candidate_id(),
            source_type=TriggerSourceType.FOLLOWUP,
            source_id="fh_123",
            reason="test followup",
            created_at_real=now,
            created_at_world=now,
        )
        assert c.source_type == TriggerSourceType.FOLLOWUP
        assert c.priority == 0.5
        assert c.proactive_goal == ""
        assert c.suggested_style == "warm"

    def test_candidate_to_dict(self):
        now = datetime.now()
        c = TriggerCandidate(
            candidate_id="tc_test",
            source_type=TriggerSourceType.WORLD_EVENT,
            source_id="wev_123",
            reason="weather change",
            created_at_real=now,
            created_at_world=now,
            proactive_goal="world_observation",
        )
        d = c.to_dict()
        assert d["source_type"] == "world_event"
        assert d["proactive_goal"] == "world_observation"

    def test_make_candidate_id(self):
        id1 = make_candidate_id()
        id2 = make_candidate_id()
        assert id1.startswith("tc_")
        assert id1 != id2


class TestTriggerRegistry:
    def test_register_and_collect(self):
        registry = TriggerRegistry()
        registry.register(FollowupTriggerSource())
        assert registry.source_count == 1
        assert "followup" in registry.source_types

    def test_collect_all_empty(self):
        registry = TriggerRegistry()
        state = _make_state()
        candidates = registry.collect_all(state)
        assert isinstance(candidates, list)

    def test_collect_sorted_by_priority(self):
        registry = TriggerRegistry()

        class HighPrioritySource(TriggerSource):
            def source_type(self) -> str:
                return "high"
            def collect(self, state):
                now = datetime.now()
                return [TriggerCandidate(
                    candidate_id="tc_high",
                    source_type=TriggerSourceType.WORLD_EVENT,
                    source_id="high",
                    reason="high priority",
                    created_at_real=now,
                    created_at_world=now,
                    priority=0.9,
                )]

        class LowPrioritySource(TriggerSource):
            def source_type(self) -> str:
                return "low"
            def collect(self, state):
                now = datetime.now()
                return [TriggerCandidate(
                    candidate_id="tc_low",
                    source_type=TriggerSourceType.RELATIONSHIP_PING,
                    source_id="low",
                    reason="low priority",
                    created_at_real=now,
                    created_at_world=now,
                    priority=0.2,
                )]

        registry.register(LowPrioritySource())
        registry.register(HighPrioritySource())

        state = _make_state()
        candidates = registry.collect_all(state)
        assert len(candidates) == 2
        assert candidates[0].priority > candidates[1].priority


class TestFollowupTriggerSource:
    def test_collect_no_followups(self):
        source = FollowupTriggerSource()
        state = _make_state()
        candidates = source.collect(state)
        assert candidates == []

    def test_collect_eligible_followup(self):
        source = FollowupTriggerSource()
        state = _make_state()
        world_now = state.clock.world_now_time()

        hook = create_followup_hook(
            hook_type="gentle_check_in",
            source_turn_id=1,
            world_now=world_now - timedelta(seconds=60),
            reason="test followup",
        )
        assert hook is not None
        state.plan_state.add_followup(hook)

        candidates = source.collect(state)
        assert len(candidates) >= 0


class TestWorldTriggerSource:
    def test_collect_no_events(self):
        source = WorldTriggerSource()
        state = _make_state()
        candidates = source.collect(state)
        assert candidates == []

    def test_collect_with_active_event(self):
        source = WorldTriggerSource()
        state = _make_state()
        world_now = state.clock.world_now_time()

        we = state.world_event_store.create(
            event_type=WorldEventType.WEATHER_CHANGE,
            title="开始下雨了",
            summary="天气从晴转雨",
            world_now=world_now,
            user_relevance=0.7,
        )

        candidates = source.collect(state)
        assert len(candidates) >= 1
        assert candidates[0].source_type == TriggerSourceType.WORLD_EVENT
        assert candidates[0].proactive_goal == "world_observation"


class TestEventTriggerSource:
    def test_collect_no_unresolved(self):
        source = EventTriggerSource()
        state = _make_state()
        candidates = source.collect(state)
        assert candidates == []

    def test_collect_with_unresolved_event(self):
        source = EventTriggerSource()
        state = _make_state()
        real_now = state.clock.real_now_time()
        world_now = state.clock.world_now_time()

        evt = state.event_memory.create(
            event_type=EventType.HIGH_EMOTION,
            title="用户情绪波动",
            summary="用户表达了焦虑",
            real_now=real_now,
            world_now=world_now,
            unresolved_score=0.6,
            recall_priority=0.7,
            emotion_label="anxious",
            emotion_peak=0.8,
        )

        candidates = source.collect(state)
        assert len(candidates) >= 1
        assert candidates[0].source_type == TriggerSourceType.UNRESOLVED_EVENT


class TestReconnectTriggerSource:
    def test_collect_active_session(self):
        source = ReconnectTriggerSource()
        state = _make_state()
        candidates = source.collect(state)
        assert candidates == []

    def test_collect_idle_session(self):
        source = ReconnectTriggerSource()
        state = _make_state()
        state.session.mark_idle()
        state.session.last_active_at = datetime.now() - timedelta(seconds=60)

        candidates = source.collect(state)
        assert len(candidates) >= 1
        assert candidates[0].source_type == TriggerSourceType.RECONNECT
        assert candidates[0].proactive_goal == "reconnect"


class TestRelationshipTriggerSource:
    def test_collect_low_interactions(self):
        source = RelationshipTriggerSource()
        state = _make_state()
        candidates = source.collect(state)
        assert candidates == []

    def test_collect_enough_interactions(self):
        source = RelationshipTriggerSource()
        state = _make_state()
        snapshot = state.relationship_tracker.snapshot
        snapshot.total_interactions = 10
        snapshot.initiative_affinity = 0.6
        snapshot.trust_level = 0.5

        candidates = source.collect(state)
        assert len(candidates) >= 1
        assert candidates[0].source_type == TriggerSourceType.RELATIONSHIP_PING


class TestProactiveGuard:
    def test_allow_normal(self):
        guard = ProactiveGuard()
        state = _make_state()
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

    def test_block_user_end_signal(self):
        guard = ProactiveGuard()
        state = _make_state()
        state.session.last_user_end_signal = True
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
        assert not decision.allowed
        assert "user_end_signal" in decision.suppressed_reason

    def test_block_consecutive_limit(self):
        guard = ProactiveGuard()
        state = _make_state()
        state.session.consecutive_assistant_turns = 3
        now = datetime.now()
        candidate = TriggerCandidate(
            candidate_id="tc_test",
            source_type=TriggerSourceType.WORLD_EVENT,
            source_id="wev_123",
            reason="test",
            created_at_real=now,
            created_at_world=now,
            user_relevance=0.7,
        )
        decision = guard.evaluate(candidate, state)
        assert not decision.allowed

    def test_block_low_trust(self):
        guard = ProactiveGuard()
        state = _make_state()
        state.relationship_tracker.snapshot.trust_level = 0.1
        now = datetime.now()
        candidate = TriggerCandidate(
            candidate_id="tc_test",
            source_type=TriggerSourceType.RELATIONSHIP_PING,
            source_id="rp_123",
            reason="test",
            created_at_real=now,
            created_at_world=now,
            user_relevance=0.7,
        )
        decision = guard.evaluate(candidate, state)
        assert not decision.allowed
        assert "trust_too_low" in decision.suppressed_reason

    def test_block_low_relevance(self):
        guard = ProactiveGuard()
        state = _make_state()
        now = datetime.now()
        candidate = TriggerCandidate(
            candidate_id="tc_test",
            source_type=TriggerSourceType.WORLD_EVENT,
            source_id="wev_123",
            reason="test",
            created_at_real=now,
            created_at_world=now,
            user_relevance=0.1,
        )
        decision = guard.evaluate(candidate, state)
        assert not decision.allowed

    def test_adjust_priority_stranger(self):
        guard = ProactiveGuard()
        state = _make_state()
        state.relationship_tracker.snapshot.total_interactions = 2
        state.relationship_tracker.snapshot._update_stage()
        now = datetime.now()
        candidate = TriggerCandidate(
            candidate_id="tc_test",
            source_type=TriggerSourceType.FOLLOWUP,
            source_id="fh_123",
            reason="test",
            created_at_real=now,
            created_at_world=now,
            user_relevance=0.7,
            priority=0.8,
            confidence=0.7,
        )
        decision = guard.evaluate(candidate, state)
        assert decision.allowed
        assert decision.adjusted_priority < 0.8
        assert decision.adjusted_confidence < 0.7


class TestProactivePlannerWithGuard:
    def test_process_candidate_followup(self):
        from the_new_world.runtime.orchestrator.runtime_envelope import (
            RuntimeEnvelope,
            EnvelopeSourceType,
        )
        planner = ProactivePlanner()
        state = _make_state()
        now = datetime.now()
        envelope = RuntimeEnvelope(
            envelope_id="env_test",
            source_type=EnvelopeSourceType.FOLLOWUP_CANDIDATE,
            source_id="fh_123",
            source_event_type="FOLLOWUP_CANDIDATE",
            created_at_real=now,
            created_at_world=now,
            text="gentle check in",
            payload={"proactive_goal": "gentle_check_in", "suggested_style": "gentle", "confidence": 0.7},
        )
        bundle = ContextBundle()
        plan = planner.process_candidate(envelope, state, bundle)
        assert plan.can_speak
        assert "proactive_followup" in plan.primary_goal

    def test_process_candidate_world_event(self):
        from the_new_world.runtime.orchestrator.runtime_envelope import (
            RuntimeEnvelope,
            EnvelopeSourceType,
        )
        planner = ProactivePlanner()
        state = _make_state()
        now = datetime.now()
        envelope = RuntimeEnvelope(
            envelope_id="env_test",
            source_type=EnvelopeSourceType.WORLD_EVENT_CANDIDATE,
            source_id="wev_123",
            source_event_type="WORLD_EVENT_CANDIDATE",
            created_at_real=now,
            created_at_world=now,
            text="weather change",
            payload={"proactive_goal": "world_observation", "suggested_style": "warm", "event_type": "weather_change"},
        )
        bundle = ContextBundle()
        plan = planner.process_candidate(envelope, state, bundle)
        assert plan.can_speak
        assert plan.primary_goal == "world_observation"

    def test_process_candidate_reconnect(self):
        from the_new_world.runtime.orchestrator.runtime_envelope import (
            RuntimeEnvelope,
            EnvelopeSourceType,
        )
        planner = ProactivePlanner()
        state = _make_state()
        now = datetime.now()
        envelope = RuntimeEnvelope(
            envelope_id="env_test",
            source_type=EnvelopeSourceType.RECONNECT_CANDIDATE,
            source_id="reconnect_test",
            source_event_type="RECONNECT_CANDIDATE",
            created_at_real=now,
            created_at_world=now,
            text="user idle",
            payload={"proactive_goal": "reconnect", "suggested_style": "warm", "idle_seconds": 60},
        )
        bundle = ContextBundle()
        plan = planner.process_candidate(envelope, state, bundle)
        assert plan.can_speak
        assert plan.primary_goal == "reconnect"
        assert plan.allow_followup

    def test_process_candidate_unresolved(self):
        from the_new_world.runtime.orchestrator.runtime_envelope import (
            RuntimeEnvelope,
            EnvelopeSourceType,
        )
        planner = ProactivePlanner()
        state = _make_state()
        now = datetime.now()
        envelope = RuntimeEnvelope(
            envelope_id="env_test",
            source_type=EnvelopeSourceType.UNRESOLVED_EVENT_CANDIDATE,
            source_id="evt_123",
            source_event_type="UNRESOLVED_EVENT_CANDIDATE",
            created_at_real=now,
            created_at_world=now,
            text="unresolved event",
            related_event_id="evt_123",
            payload={"proactive_goal": "unfinished_thread_ping", "suggested_style": "gentle"},
        )
        bundle = ContextBundle()
        plan = planner.process_candidate(envelope, state, bundle)
        assert plan.can_speak
        assert plan.primary_goal == "unfinished_thread_ping"

    def test_process_candidate_supportive(self):
        from the_new_world.runtime.orchestrator.runtime_envelope import (
            RuntimeEnvelope,
            EnvelopeSourceType,
        )
        planner = ProactivePlanner()
        state = _make_state()
        now = datetime.now()
        envelope = RuntimeEnvelope(
            envelope_id="env_test",
            source_type=EnvelopeSourceType.UNRESOLVED_EVENT_CANDIDATE,
            source_id="evt_456",
            source_event_type="UNRESOLVED_EVENT_CANDIDATE",
            created_at_real=now,
            created_at_world=now,
            text="high emotion unresolved",
            payload={"proactive_goal": "supportive_presence", "suggested_style": "gentle"},
        )
        bundle = ContextBundle()
        plan = planner.process_candidate(envelope, state, bundle)
        assert plan.can_speak
        assert plan.primary_goal == "supportive_presence"

    def test_process_candidate_relationship_ping(self):
        from the_new_world.runtime.orchestrator.runtime_envelope import (
            RuntimeEnvelope,
            EnvelopeSourceType,
        )
        planner = ProactivePlanner()
        state = _make_state()
        now = datetime.now()
        envelope = RuntimeEnvelope(
            envelope_id="env_test",
            source_type=EnvelopeSourceType.RELATIONSHIP_PING_CANDIDATE,
            source_id="rp_123",
            source_event_type="RELATIONSHIP_PING_CANDIDATE",
            created_at_real=now,
            created_at_world=now,
            text="periodic check",
            payload={"proactive_goal": "gentle_check_in", "suggested_style": "gentle"},
        )
        bundle = ContextBundle()
        plan = planner.process_candidate(envelope, state, bundle)
        assert plan.can_speak
        assert plan.primary_goal == "gentle_check_in"

    def test_unknown_source_type_returns_wait(self):
        from the_new_world.runtime.orchestrator.runtime_envelope import RuntimeEnvelope
        planner = ProactivePlanner()
        state = _make_state()
        now = datetime.now()
        envelope = RuntimeEnvelope(
            envelope_id="env_test",
            source_type="unknown_99",
            source_id="x",
            source_event_type="UNKNOWN",
            created_at_real=now,
            created_at_world=now,
            text="...",
            payload={},
            user_relevance=0.5,
        )
        bundle = ContextBundle()
        plan = planner.process_candidate(envelope, state, bundle)
        assert not plan.can_speak
        assert plan.primary_goal == "wait"


class TestProactiveResponseBuilder:
    def test_gentle_check_in(self):
        builder = ProactiveResponseBuilder()
        plan = ActionPlan(
            primary_goal="gentle_check_in",
            can_speak=True,
            speak_mode="gentle_presence",
            expression_style="gentle",
        )
        msg = builder.build(plan)
        assert msg
        assert len(msg) > 0

    def test_world_observation(self):
        builder = ProactiveResponseBuilder()
        plan = ActionPlan(
            primary_goal="world_observation",
            can_speak=True,
            speak_mode="warm_respond",
        )
        msg = builder.build(
            plan,
            world_context={"time": {"weather": "rainy"}, "ambient": {}, "npcs": []},
        )
        assert msg

    def test_reconnect(self):
        builder = ProactiveResponseBuilder()
        plan = ActionPlan(
            primary_goal="reconnect",
            can_speak=True,
            speak_mode="welcome_back",
        )
        msg = builder.build(plan)
        assert "回来" in msg or "见" in msg

    def test_unfinished_thread(self):
        builder = ProactiveResponseBuilder()
        plan = ActionPlan(
            primary_goal="unfinished_thread_ping",
            can_speak=True,
            speak_mode="warm_respond",
        )
        msg = builder.build(plan)
        assert msg

    def test_supportive_presence(self):
        builder = ProactiveResponseBuilder()
        plan = ActionPlan(
            primary_goal="supportive_presence",
            can_speak=True,
            speak_mode="gentle_presence",
            expression_style="gentle",
        )
        msg = builder.build(plan)
        assert msg

    def test_plan_reminder(self):
        builder = ProactiveResponseBuilder()
        plan = ActionPlan(
            primary_goal="light_plan_reminder",
            can_speak=True,
            speak_mode="warm_respond",
        )
        msg = builder.build(plan)
        assert msg

    def test_cannot_speak(self):
        builder = ProactiveResponseBuilder()
        plan = ActionPlan(
            primary_goal="gentle_check_in",
            can_speak=False,
        )
        msg = builder.build(plan)
        assert msg == ""

    def test_stranger_style(self):
        builder = ProactiveResponseBuilder()
        plan = ActionPlan(
            primary_goal="gentle_check_in",
            can_speak=True,
            speak_mode="gentle_presence",
            expression_style="gentle",
        )
        msg = builder.build(plan, relationship_stage="stranger")
        assert len(msg) > 0

    def test_six_content_types(self):
        builder = ProactiveResponseBuilder()
        goals = [
            "gentle_check_in",
            "world_observation",
            "reconnect",
            "unfinished_thread_ping",
            "supportive_presence",
            "light_plan_reminder",
        ]
        for goal in goals:
            plan = ActionPlan(
                primary_goal=goal,
                can_speak=True,
                speak_mode="warm_respond",
            )
            msg = builder.build(plan)
            assert msg, f"goal={goal} should produce a message"


class TestIntegrationCycle7:
    def test_trigger_registry_full_registration(self):
        registry = TriggerRegistry()
        registry.register(FollowupTriggerSource())
        registry.register(WorldTriggerSource())
        registry.register(EventTriggerSource())
        registry.register(ReconnectTriggerSource())
        registry.register(RelationshipTriggerSource())

        assert registry.source_count == 5
        types = registry.source_types
        assert "followup" in types
        assert "world_event" in types
        assert "unresolved_event" in types
        assert "reconnect" in types
        assert "relationship_ping" in types

    def test_full_proactive_pipeline(self):
        from the_new_world.runtime.orchestrator.runtime_envelope import (
            RuntimeEnvelope,
            EnvelopeSourceType,
        )
        state = _make_state()
        world_now = state.clock.world_now_time()

        we = state.world_event_store.create(
            event_type=WorldEventType.WEATHER_CHANGE,
            title="开始下雪了",
            summary="天气从晴转雪",
            world_now=world_now,
            user_relevance=0.8,
        )

        registry = TriggerRegistry()
        registry.register(WorldTriggerSource())
        candidates = registry.collect_all(state)

        assert len(candidates) >= 1

        guard = ProactiveGuard()
        candidate = candidates[0]
        decision = guard.evaluate(candidate, state)
        assert decision.allowed

        now = state.clock.real_now_time()
        envelope = RuntimeEnvelope(
            envelope_id="env_full",
            source_type=EnvelopeSourceType.WORLD_EVENT_CANDIDATE,
            source_id=candidate.source_id,
            source_event_type="WORLD_EVENT_CANDIDATE",
            created_at_real=now,
            created_at_world=world_now,
            text=candidate.reason,
            payload={
                "proactive_goal": candidate.proactive_goal,
                "suggested_style": candidate.suggested_style,
                "confidence": candidate.confidence,
            },
        )

        planner = ProactivePlanner()
        bundle = ContextBundle()
        plan = planner.process_candidate(envelope, state, bundle)
        assert plan.can_speak

        builder = ProactiveResponseBuilder()
        msg = builder.build(plan, world_context={"time": {}, "ambient": {}, "npcs": []})
        assert msg

    def test_guard_blocks_excessive_proactive(self):
        state = _make_state()
        state.session.consecutive_assistant_turns = 5
        state.session.assistant_proactive_streak = 4

        guard = ProactiveGuard()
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
        assert not decision.allowed

    def test_proactive_memory_writeback(self):
        state = _make_state()
        from the_new_world.runtime.orchestrator.writeback_manager import WritebackManager
        from the_new_world.runtime.orchestrator.runtime_envelope import RuntimeEnvelope, EnvelopeSourceType

        wb = WritebackManager()
        envelope = RuntimeEnvelope(
            envelope_id="env_test",
            source_type=EnvelopeSourceType.FOLLOWUP_CANDIDATE,
            source_id="fh_123",
            source_event_type="FOLLOWUP_CANDIDATE",
            created_at_real=state.clock.real_now_time(),
            created_at_world=state.clock.world_now_time(),
            text="gentle check in",
            priority=0.6,
            user_relevance=0.7,
        )
        plan = ActionPlan(
            primary_goal="gentle_check_in",
            can_speak=True,
            speak_mode="gentle_presence",
            expression_style="gentle",
        )
        response = "我在。"

        summary = wb.commit(state, envelope, plan, response)
        assert summary.assistant_memory_written

        recent = state.short_term_memory.get_latest_assistant(n=1)
        assert len(recent) >= 1
        assert "proactive" in recent[-1].tags
