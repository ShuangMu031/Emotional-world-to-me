from the_new_world.core.state.runtime_state import create_empty_runtime
from the_new_world.core.timeline.timeline_engine import TimelineEngine
from the_new_world.config.default_config import DefaultConfig
from the_new_world.config.time_config import TimeConfig


def test_import_main_modules():
    from the_new_world.runtime.bootstrap.startup import Startup
    from the_new_world.runtime.foreground.foreground_loop import ForegroundLoop
    from the_new_world.runtime.background.background_loop import BackgroundLoop
    from the_new_world.supervisor.supervisor_kernel import SupervisorKernel
    from the_new_world.memory.short_term_memory import ShortTermMemory
    from the_new_world.memory.event_memory_store import EventMemoryStore
    from the_new_world.memory.long_term_memory_store import LongTermMemoryStore
    from the_new_world.world.world_runtime_state import WorldRuntimeState
    from the_new_world.world.world_event_store import WorldEventStore
    from the_new_world.world.world_event_generator import WorldEventGenerator


def test_create_runtime():
    state = create_empty_runtime()
    assert state is not None
    snap = state.snapshot()
    assert "emotion" in snap
    assert "event_memory" in snap
    assert "world" in snap


def test_timeline_engine_default():
    engine = TimelineEngine()
    rules = engine.list_rules()
    assert len(rules) > 0
    categories = engine.list_rules_by_category()
    assert "lifecycle" in categories
    assert "interaction" in categories
    assert "world" in categories


def test_config_defaults():
    config = DefaultConfig()
    assert config.system.system_name == "EmotionWorld"
    assert config.system.version == "0.3.0-cycle8-alpha"

    time_config = TimeConfig()
    assert time_config.background_tick_interval_seconds > 0


def test_data_paths():
    from the_new_world.persistence.data_paths import (
        DATA_ROOT, MEMORY_DIR, EVENTS_DIR, LONG_TERM_DIR,
        DIGESTS_DIR, PROFILES_DIR, WORLD_DIR, NPCS_DIR, WORLD_EVENTS_DIR,
    )
    assert "memory" in MEMORY_DIR
    assert "events" in EVENTS_DIR
    assert "long_term" in LONG_TERM_DIR
    assert "world" in WORLD_DIR


def test_orchestrator_modules_import():
    from the_new_world.runtime.orchestrator.runtime_envelope import (
        RuntimeEnvelope, EnvelopeSourceType, create_user_envelope,
    )
    from the_new_world.runtime.orchestrator.context_assembler import (
        ContextBundle, ContextAssembler,
    )
    from the_new_world.runtime.orchestrator.writeback_manager import (
        WritebackManager, WritebackSummary,
    )
    from the_new_world.runtime.orchestrator.runtime_orchestrator import (
        RuntimeOrchestrator, OrchestratorResult,
    )
    from the_new_world.runtime.orchestrator.outbound_dispatcher import (
        OutboundDispatcher,
    )
    from the_new_world.supervisor.proactive_planner import ProactivePlanner


def test_user_envelope_creation():
    from datetime import datetime
    from the_new_world.runtime.orchestrator.runtime_envelope import (
        create_user_envelope, EnvelopeSourceType,
    )
    now = datetime.now()
    envelope = create_user_envelope("hello", now, now)
    assert envelope.source_type == EnvelopeSourceType.USER_INPUT
    assert envelope.text == "hello"
    assert envelope.priority == 1.0
    assert envelope.requires_response is True


def test_followup_envelope_creation():
    from datetime import datetime
    from the_new_world.runtime.orchestrator.runtime_envelope import (
        EnvelopeSourceType,
    )
    from the_new_world.tests.factories import create_followup_envelope
    now = datetime.now()
    envelope = create_followup_envelope("hook_1", "comfort_check", "test", now, now)
    assert envelope.source_type == EnvelopeSourceType.FOLLOWUP_CANDIDATE
    assert envelope.related_followup_hook_id == "hook_1"


def test_context_assembler_builds():
    from the_new_world.runtime.orchestrator.context_assembler import ContextAssembler
    state = create_empty_runtime()
    assembler = ContextAssembler()
    from datetime import datetime
    from the_new_world.runtime.orchestrator.runtime_envelope import create_user_envelope
    now = datetime.now()
    envelope = create_user_envelope("test", now, now)
    bundle = assembler.build(state, envelope)
    assert bundle.recent_context is not None
    assert bundle.session_context is not None
    assert bundle.plan_context is not None


def test_orchestrator_full_user_input():
    from the_new_world.runtime.orchestrator.runtime_orchestrator import RuntimeOrchestrator
    from the_new_world.runtime.orchestrator.runtime_envelope import create_user_envelope, EnvelopeSourceType
    from the_new_world.supervisor.supervisor_kernel import SupervisorKernel
    from the_new_world.core.events.dispatcher import EventDispatcher
    from the_new_world.core.observability.event_logger import EventLogger
    from the_new_world.core.observability.trace_store import TraceStore
    from datetime import datetime

    state = create_empty_runtime()
    supervisor = SupervisorKernel()
    from the_new_world.supervisor.modules.input_interpreter import InputInterpreter
    supervisor.register_module(InputInterpreter())

    orchestrator = RuntimeOrchestrator(
        supervisor=supervisor,
        dispatcher=EventDispatcher(),
        event_logger=EventLogger(),
        trace_store=TraceStore(),
    )

    now = datetime.now()
    envelope = create_user_envelope("你好", now, now)
    result = orchestrator.handle_envelope(envelope, state)

    assert result.envelope_id == envelope.envelope_id
    assert result.action_plan is not None
    assert isinstance(result.should_emit, bool)
    assert result.writeback_summary is not None


def test_proactive_planner_followup():
    from the_new_world.supervisor.proactive_planner import ProactivePlanner
    from the_new_world.runtime.orchestrator.runtime_envelope import EnvelopeSourceType
    from the_new_world.tests.factories import create_followup_envelope
    from the_new_world.runtime.orchestrator.context_assembler import ContextBundle
    from datetime import datetime

    state = create_empty_runtime()
    planner = ProactivePlanner()
    now = datetime.now()
    envelope = create_followup_envelope("hook_1", "comfort_check", "test", now, now)
    bundle = ContextBundle()
    plan = planner.process_candidate(envelope, state, bundle)
    assert plan.primary_goal == "proactive_followup"
    assert plan.can_speak is True
