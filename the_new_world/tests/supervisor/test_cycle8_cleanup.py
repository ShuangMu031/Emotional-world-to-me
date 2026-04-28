from datetime import datetime, timedelta
from typing import Dict, Any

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
from the_new_world.supervisor.proactive_planner import ProactivePlanner
from the_new_world.runtime.orchestrator.runtime_orchestrator import RuntimeOrchestrator
from the_new_world.runtime.orchestrator.runtime_envelope import create_user_envelope
from the_new_world.runtime.foreground.foreground_loop import ForegroundLoop
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_PROJECT_ROOT = _HERE.parent.parent


def _make_state() -> RuntimeState:
    return create_empty_runtime(config=DefaultConfig(), time_config=TimeConfig())


def _make_orchestrator(trace_store: TraceStore = None) -> RuntimeOrchestrator:
    dispatcher = EventDispatcher()
    event_logger = EventLogger()
    ts = trace_store or TraceStore()
    supervisor = SupervisorKernel(trace_store=ts)
    supervisor.register_module(InputInterpreter())
    supervisor.register_module(EmotionInsightStub())
    supervisor.register_module(ContextCheckStub())
    return RuntimeOrchestrator(
        supervisor=supervisor,
        dispatcher=dispatcher,
        event_logger=event_logger,
        trace_store=ts,
    )


class TestMainPyIsRedirect:
    def test_main_py_only_imports_from_cli(self):
        main_path = _PROJECT_ROOT.parent / "main.py"
        content = main_path.read_text(encoding="utf-8")
        assert "from the_new_world.__main__ import main" in content
        assert "ForegroundLoop" not in content
        assert "BackgroundLoop" not in content


class TestForegroundLoopToFullDict:
    def test_handle_user_input_uses_to_full_dict(self):
        fg_path = _PROJECT_ROOT / "runtime" / "foreground" / "foreground_loop.py"
        content = fg_path.read_text(encoding="utf-8")
        assert "to_full_dict()" in content


class TestCLIDebugSeesPlannedSteps:
    def test_action_plan_to_full_dict_includes_planned_steps(self):
        from the_new_world.supervisor.action_plan import ActionPlan, ActionStep

        plan = ActionPlan(primary_goal="test")
        step = ActionStep(
            step_id="as_test",
            action_type="assemble_context",
            target="USER_INPUT",
            status="completed",
        )
        plan.planned_steps = [step]

        d = plan.to_full_dict()
        assert "planned_steps" in d
        assert len(d["planned_steps"]) == 1
        assert d["planned_steps"][0]["action_type"] == "assemble_context"

    def test_foreground_response_includes_planned_steps(self):
        trace = TraceStore()
        orchestrator = _make_orchestrator(trace_store=trace)
        state = _make_state()

        foreground = ForegroundLoop(
            state=state,
            orchestrator=orchestrator,
            trace_store=trace,
        )

        result = foreground.handle_user_input("hello test")

        action_plan = result.get("action_plan", {})
        assert isinstance(action_plan, dict)
        steps = action_plan.get("planned_steps", [])
        assert isinstance(steps, list)
        assert len(steps) > 0

        action_types = [s.get("action_type") for s in steps]
        assert "assemble_context" in action_types
        assert any(t in action_types for t in ("build_response", "writeback_memory"))


class TestInternalActionExecutorDeleted:
    def test_internal_action_executor_file_does_not_exist(self):
        exec_path = _PROJECT_ROOT / "runtime" / "actions" / "internal_action_executor.py"
        assert not exec_path.exists()

    def test_internal_action_executor_not_in_orchestrator(self):
        orch_path = _PROJECT_ROOT / "runtime" / "orchestrator" / "runtime_orchestrator.py"
        content = orch_path.read_text(encoding="utf-8")
        assert "InternalActionExecutor" not in content


class TestTraceIsolation:
    def test_orchestrator_error_closes_trace(self):
        trace = TraceStore()
        orchestrator = _make_orchestrator(trace_store=trace)
        state = _make_state()

        envelope = create_user_envelope(
            "hello",
            state.clock.real_now_time(),
            state.clock.world_now_time(),
        )

        result = orchestrator.handle_envelope(envelope, state)
        assert result.should_emit is not None

        assert trace.trace_depth == 0

    def test_orchestrator_result_has_execution_summary(self):
        trace = TraceStore()
        orchestrator = _make_orchestrator(trace_store=trace)
        state = _make_state()

        envelope = create_user_envelope(
            "hello",
            state.clock.real_now_time(),
            state.clock.world_now_time(),
        )

        result = orchestrator.handle_envelope(envelope, state)

        assert result.execution_summary
        assert "envelope_source" in result.execution_summary
        assert "context_layers" in result.execution_summary
        assert "decision" in result.execution_summary
        assert "writeback" in result.execution_summary


class TestLegacyProactiveTrigger:
    def test_proactive_planner_only_has_process_candidate(self):
        pp_path = _PROJECT_ROOT / "supervisor" / "proactive_planner.py"
        content = pp_path.read_text(encoding="utf-8")
        assert "process_candidate" in content
        assert "process_trigger" not in content
        assert "_make_gentle_check_in" not in content


class TestToolsReadme:
    def test_tools_readme_says_cycle10(self):
        readme_path = _PROJECT_ROOT / "tools" / "README.md"
        content = readme_path.read_text(encoding="utf-8")
        assert "周期十" in content
        assert "周期八不实现工具调用" in content


class TestStubComments:
    def test_emotion_insight_stub_has_cycle9_comment(self):
        stub_path = _PROJECT_ROOT / "supervisor" / "modules" / "emotion_insight_stub.py"
        content = stub_path.read_text(encoding="utf-8")
        assert "cycle9" in content.lower() or "LLM" in content

    def test_context_check_stub_has_cycle9_comment(self):
        stub_path = _PROJECT_ROOT / "supervisor" / "modules" / "context_check_stub.py"
        content = stub_path.read_text(encoding="utf-8")
        assert "cycle9" in content.lower() or "LLM" in content


class TestSupervisorRequiresContextBundle:
    def test_supervisor_no_context_bundle_raises_value_error(self):
        from the_new_world.supervisor.supervisor_kernel import SupervisorKernel

        kernel = SupervisorKernel()
        state = _make_state()

        with pytest.raises(ValueError, match="ContextBundle"):
            kernel.process(state=state, user_message="hello")


class TestProactivePlannerHasNoGuardDependency:
    def test_planner_file_has_no_guard_import(self):
        pp_path = _PROJECT_ROOT / "supervisor" / "proactive_planner.py"
        content = pp_path.read_text(encoding="utf-8")
        assert "ProactiveGuard" not in content
        assert "GuardDecision" not in content

    def test_planner_init_has_no_guard_param(self):
        from the_new_world.supervisor.proactive_planner import ProactivePlanner
        import inspect
        sig = inspect.signature(ProactivePlanner.__init__)
        params = list(sig.parameters.keys())
        assert "guard" not in params


class TestContractDocsNoShouldDispatch:
    def test_runtime_contracts_does_not_reference_should_dispatch(self):
        contracts_path = _PROJECT_ROOT / "RUNTIME_CONTRACTS.md"
        content = contracts_path.read_text(encoding="utf-8")
        assert "_should_dispatch" not in content

    def test_invariants_does_not_reference_should_dispatch(self):
        invariants_path = _PROJECT_ROOT / "INVARIANTS.md"
        content = invariants_path.read_text(encoding="utf-8")
        assert "_should_dispatch" not in content

    def test_runtime_contracts_has_guard_evaluate(self):
        contracts_path = _PROJECT_ROOT / "RUNTIME_CONTRACTS.md"
        content = contracts_path.read_text(encoding="utf-8")
        assert "ProactiveGuard.evaluate" in content


class TestErrorTracing:
    def test_bridge_world_events_error_is_traced(self):
        bg_path = _PROJECT_ROOT / "runtime" / "background" / "background_loop.py"
        content = bg_path.read_text(encoding="utf-8")
        assert "world_event_bridge_error" in content
        assert "WORLD_EVENT_BRIDGE_ERROR" in content
        assert "except Exception as e:" in content
        assert "pass" not in content.split("_bridge_world_events")[1].split("def ")[0]

    def test_proactive_callback_error_is_traced(self):
        bg_path = _PROJECT_ROOT / "runtime" / "background" / "background_loop.py"
        content = bg_path.read_text(encoding="utf-8")
        assert "proactive_callback_error" in content
        assert "PROACTIVE_CALLBACK_ERROR" in content
        assert "envelope_id" in content


class TestTurnIdSemanticsDocumented:
    def test_runtime_contracts_documents_turn_id(self):
        contracts_path = _PROJECT_ROOT / "RUNTIME_CONTRACTS.md"
        content = contracts_path.read_text(encoding="utf-8")
        assert "turn_id" in content
        assert "消息事件序号" in content or "message event" in content.lower()
        assert "mark_user_event" in content
        assert "mark_assistant_event" in content

    def test_supervisor_no_fallback_recall(self):
        kernel_path = _PROJECT_ROOT / "supervisor" / "supervisor_kernel.py"
        content = kernel_path.read_text(encoding="utf-8")
        assert "ShortTermRecall" not in content
        assert "StartupContextBuilder" not in content
        assert "self._recall" not in content
        assert "ContextBundle" in content
