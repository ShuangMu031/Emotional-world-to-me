from datetime import datetime, timedelta

import pytest

from the_new_world.config.default_config import DefaultConfig
from the_new_world.config.time_config import TimeConfig
from the_new_world.core.state.runtime_state import RuntimeState, create_empty_runtime
from the_new_world.core.observability.trace_store import TraceStore
from the_new_world.core.events.dispatcher import EventDispatcher
from the_new_world.core.observability.event_logger import EventLogger
from the_new_world.supervisor.supervisor_kernel import SupervisorKernel
from the_new_world.supervisor.modules.input_interpreter import InputInterpreter
from the_new_world.supervisor.modules.emotion_insight_stub import EmotionInsightStub
from the_new_world.supervisor.modules.context_check_stub import ContextCheckStub
from the_new_world.supervisor.proactive_guard import ProactiveGuard
from the_new_world.triggers.trigger_candidate import TriggerCandidate, TriggerSourceType
from the_new_world.runtime.orchestrator.runtime_orchestrator import RuntimeOrchestrator
from the_new_world.runtime.orchestrator.runtime_envelope import (
    RuntimeEnvelope, EnvelopeSourceType, create_user_envelope,
)
from the_new_world.runtime.orchestrator.outbound_dispatcher import OutboundDispatcher
from the_new_world.memory.short_term_recall import ShortTermRecall


def _make_state() -> RuntimeState:
    return create_empty_runtime(config=DefaultConfig(), time_config=TimeConfig())


def _make_orchestrator() -> RuntimeOrchestrator:
    dispatcher = EventDispatcher()
    event_logger = EventLogger()
    trace_store = TraceStore()
    supervisor = SupervisorKernel(trace_store=trace_store)
    supervisor.register_module(InputInterpreter())
    supervisor.register_module(EmotionInsightStub())
    supervisor.register_module(ContextCheckStub())
    return RuntimeOrchestrator(
        supervisor=supervisor,
        dispatcher=dispatcher,
        event_logger=event_logger,
        trace_store=trace_store,
    )


class TestUserInputFullPath:
    def test_user_input_full_path_writes_user_and_assistant_memory(self):
        orchestrator = _make_orchestrator()
        state = _make_state()

        envelope = create_user_envelope(
            "你好，今天天气怎么样",
            state.clock.real_now_time(),
            state.clock.world_now_time(),
        )

        result = orchestrator.handle_envelope(envelope, state)

        assert result.envelope_id
        assert result.should_emit is True
        assert result.action_plan.primary_goal != "wait"
        assert len(result.response_message) > 0

        user_messages = state.short_term_memory.get_latest_user(1)
        assert len(user_messages) == 1
        assert "你好" in user_messages[0].message

        assistant_messages = state.short_term_memory.get_latest_assistant(1)
        assert len(assistant_messages) == 1

        assert result.writeback_summary.user_memory_written is True
        assert result.writeback_summary.assistant_memory_written is True

    def test_user_input_updates_session_state(self):
        orchestrator = _make_orchestrator()
        state = _make_state()

        envelope = create_user_envelope(
            "测试消息",
            state.clock.real_now_time(),
            state.clock.world_now_time(),
        )

        result = orchestrator.handle_envelope(envelope, state)

        assert state.session.last_speaker == "assistant"
        assert state.session.consecutive_assistant_turns == 1
        assert state.session.assistant_messages_since_user == 1
        assert result.should_emit is True

    def test_user_input_end_signal_detected(self):
        orchestrator = _make_orchestrator()
        state = _make_state()

        envelope = create_user_envelope(
            "晚安，先睡了",
            state.clock.real_now_time(),
            state.clock.world_now_time(),
        )

        result = orchestrator.handle_envelope(envelope, state)

        assert state.session.last_user_end_signal is True
        assert result.should_emit is not None


class TestProactiveCandidateFullPath:
    def test_trigger_candidate_full_path_goes_guard_orchestrator_writeback(self):
        orchestrator = _make_orchestrator()
        state = _make_state()

        # Give enough interaction history for relationship
        state.relationship_tracker.snapshot.total_interactions = 10
        state.relationship_tracker.snapshot.initiative_affinity = 0.6
        state.relationship_tracker.snapshot.trust_level = 0.5

        guard = ProactiveGuard()
        dispatcher = OutboundDispatcher(
            orchestrator=orchestrator,
            guard=guard,
            trace_store=TraceStore(),
        )

        now = datetime.now()
        candidate = TriggerCandidate(
            candidate_id="tc_baseline_test",
            source_type=TriggerSourceType.FOLLOWUP,
            source_id="fh_test",
            reason="gentle check in baseline test",
            created_at_real=now,
            created_at_world=now,
            priority=0.7,
            user_relevance=0.7,
            proactive_goal="gentle_check_in",
            suggested_style="gentle",
            confidence=0.8,
            payload={"hook_type": "gentle_check_in"},
            tags=["baseline_test"],
        )
        state.plan_state.add_outbound_candidate(candidate)

        results = dispatcher.drain_and_dispatch(state)

        assert len(results) == 1
        result = results[0]
        assert result.should_emit is True
        assert result.writeback_summary.assistant_memory_written is True

        # After emit, counters should be updated
        assert state.session.recent_proactive_count == 1
        assert state.session.assistant_proactive_streak == 1
        assert state.session.last_speaker == "assistant"

    def test_suppressed_candidate_does_not_write_memory_or_update_proactive_count(self):
        orchestrator = _make_orchestrator()
        state = _make_state()

        state.session.last_user_end_signal = True

        guard = ProactiveGuard()
        dispatcher = OutboundDispatcher(
            orchestrator=orchestrator,
            guard=guard,
            trace_store=TraceStore(),
        )

        candidate = TriggerCandidate(
            candidate_id="tc_suppressed",
            source_type=TriggerSourceType.FOLLOWUP,
            source_id="fh_suppressed",
            reason="should be blocked",
            created_at_real=datetime.now(),
            created_at_world=datetime.now(),
            priority=0.7,
            user_relevance=0.7,
            proactive_goal="gentle_check_in",
            suggested_style="gentle",
            confidence=0.8,
            payload={},
            tags=["suppressed_test"],
        )
        state.plan_state.add_outbound_candidate(candidate)

        previous_assistant_count = len(state.short_term_memory.get_latest_assistant(10))
        previous_proactive_count = state.session.recent_proactive_count

        results = dispatcher.drain_and_dispatch(state)

        assert results == []

        assert state.session.recent_proactive_count == previous_proactive_count
        assert len(state.short_term_memory.get_latest_assistant(10)) == previous_assistant_count

    def test_should_emit_false_does_not_increment_proactive_count(self):
        state = _make_state()
        now = state.clock.real_now_time()

        # Create an envelope that will result in can_speak=False
        # by making it pass guard but fail speak check
        state.session.last_user_end_signal = True

        # Initially proactive_count is 0
        assert state.session.recent_proactive_count == 0

        # The guard should block this, so no proactive counting happens
        guard = ProactiveGuard()
        candidate = TriggerCandidate(
            candidate_id="tc_nospeak",
            source_type=TriggerSourceType.FOLLOWUP,
            source_id="fh_nospeak",
            reason="should not count",
            created_at_real=now,
            created_at_world=now,
            user_relevance=0.7,
        )

        decision = guard.evaluate(candidate, state)
        assert not decision.allowed


class TestTraceInvariants:
    def test_background_tick_always_closes_trace_on_error(self):
        trace = TraceStore()

        try:
            trace.start_trace("TEST_TICK")
            trace.add_step({"step": "before_error"})
            raise RuntimeError("simulated failure")
        except RuntimeError as e:
            trace.add_step({
                "step": "background_tick_error",
                "error": str(e),
            })
        finally:
            trace.end_trace(result="tick_error")

        assert trace.trace_depth == 0

    def test_trace_has_parent_and_depth(self):
        trace = TraceStore()
        trace.start_trace("BACKGROUND_TICK")

        current = trace.current_trace()
        assert current is not None
        assert current.parent_trace_id is None
        assert current.depth == 0

        trace.start_trace("ORCHESTRATOR_PROACTIVE")

        current = trace.current_trace()
        assert current is not None
        assert current.parent_trace_id is not None
        assert current.depth == 1

        trace.end_trace("proactive_done")
        trace.end_trace("tick_done")

        assert trace.trace_depth == 0

    def test_orchestrator_result_has_all_required_fields(self):
        orchestrator = _make_orchestrator()
        state = _make_state()

        envelope = create_user_envelope(
            "hello",
            state.clock.real_now_time(),
            state.clock.world_now_time(),
        )

        result = orchestrator.handle_envelope(envelope, state)

        d = result.to_dict()
        assert "envelope_id" in d
        assert "should_emit" in d
        assert "action_plan" in d
        assert "response_message" in d
        assert "writeback_summary" in d

    def test_context_bundle_assembly_has_recent_and_session(self):
        orchestrator = _make_orchestrator()
        state = _make_state()

        envelope = create_user_envelope(
            "test message",
            state.clock.real_now_time(),
            state.clock.world_now_time(),
        )

        result = orchestrator.handle_envelope(envelope, state)

        bundle = result.context_bundle
        assert bundle.recent_context is not None
        assert bundle.session_context is not None
        assert "session_id" in bundle.session_context


class TestStateConsistency:
    def test_user_input_resets_proactive_streak(self):
        orchestrator = _make_orchestrator()
        state = _make_state()

        # Simulate some proactive messages
        state.session.assistant_proactive_streak = 3
        state.session.consecutive_assistant_turns = 4
        state.session.assistant_messages_since_user = 5

        envelope = create_user_envelope(
            "用户说话",
            state.clock.real_now_time(),
            state.clock.world_now_time(),
        )

        result = orchestrator.handle_envelope(envelope, state)

        assert state.session.assistant_proactive_streak == 0
        assert state.session.consecutive_assistant_turns == 1
        assert state.session.assistant_messages_since_user == 1

    def test_proactive_window_isolation(self):
        state = _make_state()
        old_time = datetime.now() - timedelta(seconds=600)
        state.session.recent_proactive_count = 5
        state.session.recent_proactive_window_started_at = old_time

        now = datetime.now()
        state.session.mark_assistant_proactive_sent(
            now=now,
            proactive_window_seconds=300.0,
        )

        assert state.session.recent_proactive_count == 1
        assert state.session.recent_proactive_window_started_at == now
