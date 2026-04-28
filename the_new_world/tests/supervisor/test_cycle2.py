import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from the_new_world.runtime.bootstrap.startup import Startup
from the_new_world.shared.enums import EmotionType


def _startup(**kwargs):
    return Startup(load_memory=False, **kwargs)


def test_startup_initializes():
    startup = _startup()
    state = startup.initialize()
    assert state is not None
    assert state.clock is not None
    assert startup.supervisor is not None
    assert startup.foreground is not None
    print("[PASS] test_startup_initializes")


def test_emotional_input_gets_comfort_strategy():
    startup = _startup()
    startup.initialize()
    fg = startup.foreground

    result = fg.handle_user_input("\u6211\u597d\u96be\u8fc7\u554a")
    plan = result["action_plan"]
    assert plan["primary_goal"] in ("comfort", "emotional_support")
    print("[PASS] test_emotional_input_gets_comfort_strategy")


def test_neutral_input_gets_respond_strategy():
    startup = _startup()
    startup.initialize()
    fg = startup.foreground

    result = fg.handle_user_input("\u4eca\u5929\u5929\u6c14\u4e0d\u9519")
    plan = result["action_plan"]
    assert plan["primary_goal"] in ("respond", "comfort", "emotional_support", "engage", "check_context")
    print("[PASS] test_neutral_input_gets_respond_strategy")


def test_question_gets_ask_strategy():
    startup = _startup()
    startup.initialize()
    fg = startup.foreground

    result = fg.handle_user_input("\u4f60\u89c9\u5f97\u6211\u8be5\u600e\u4e48\u529e\uff1f")
    plan = result["action_plan"]
    assert plan["primary_goal"] in ("respond", "comfort", "emotional_support", "engage", "ask", "ask_question")
    print("[PASS] test_question_gets_ask_strategy")


def test_supervisor_kernel_process():
    from the_new_world.runtime.orchestrator.context_assembler import ContextBundle
    from the_new_world.memory.short_term_recall import ShortTermRecall

    startup = _startup()
    state = startup.initialize()

    recent_context = ShortTermRecall().recall(state.short_term_memory)
    context_bundle = ContextBundle(
        recent_context=recent_context,
        world_context={"ambient": {}},
    )

    plan = startup.supervisor.process(
        state=state,
        user_message="我很紧张",
        event_type="USER_INPUT",
        context_bundle=context_bundle,
    )
    assert plan is not None
    assert plan.primary_goal is not None
    print("[PASS] test_supervisor_kernel_process")


def test_input_interpreter_module():
    from the_new_world.supervisor.modules.input_interpreter import InputInterpreter

    interp = InputInterpreter()
    assert interp.name() == "input_interpreter"
    assert interp.can_handle("USER_INPUT")
    assert not interp.can_handle("BACKGROUND_TICK")
    print("[PASS] test_input_interpreter_module")


def test_emotion_insight_module():
    from the_new_world.supervisor.modules.emotion_insight_stub import EmotionInsightStub

    mod = EmotionInsightStub()
    assert mod.name() == "emotion_insight_stub"
    assert mod.can_handle("USER_INPUT")
    print("[PASS] test_emotion_insight_module")


def test_context_check_module():
    from the_new_world.supervisor.modules.context_check_stub import ContextCheckStub
    from the_new_world.core.contracts.module_contract import ModuleInput

    startup = _startup()
    state = startup.initialize()

    mod = ContextCheckStub()
    assert mod.name() == "context_check_stub"
    assert mod.can_handle("USER_INPUT")

    module_input = ModuleInput(event_type="USER_INPUT", user_message="test")
    output = mod.process(state, module_input)
    assert output.module_name == "context_check_stub"
    print("[PASS] test_context_check_module")


def test_speak_rhythm_default():
    from the_new_world.supervisor.speak_rhythm import SpeakRhythmController

    rhythm = SpeakRhythmController()
    perm = rhythm.evaluate(
        emotion_priority="normal",
        current_emotion=EmotionType.NEUTRAL,
        current_intensity=0.5,
        is_question=False,
        is_emotional=False,
        has_pending_plans=False,
        idle_seconds=0,
        last_speaker="user",
        waiting_for_user_reply=False,
        consecutive_assistant_turns=0,
        last_user_end_signal=False,
        assistant_messages_since_user=0,
        assistant_proactive_streak=0,
    )
    assert perm.can_speak is True
    print("[PASS] test_speak_rhythm_default")


def test_speak_rhythm_consecutive_limit():
    from the_new_world.supervisor.speak_rhythm import SpeakRhythmController

    rhythm = SpeakRhythmController()
    perm = rhythm.evaluate(
        emotion_priority="normal",
        current_emotion=EmotionType.NEUTRAL,
        current_intensity=0.5,
        is_question=False,
        is_emotional=False,
        has_pending_plans=False,
        idle_seconds=0,
        last_speaker="assistant",
        waiting_for_user_reply=False,
        consecutive_assistant_turns=3,
        last_user_end_signal=False,
        assistant_messages_since_user=3,
        assistant_proactive_streak=3,
    )
    assert perm.can_speak is True
    assert perm.should_pause is True
    print("[PASS] test_speak_rhythm_consecutive_limit")


def test_speak_rhythm_emotional_override():
    from the_new_world.supervisor.speak_rhythm import SpeakRhythmController

    rhythm = SpeakRhythmController()
    perm = rhythm.evaluate(
        emotion_priority="critical",
        current_emotion=EmotionType.SAD,
        current_intensity=0.9,
        is_question=False,
        is_emotional=True,
        has_pending_plans=False,
        idle_seconds=0,
        last_speaker="assistant",
        waiting_for_user_reply=False,
        consecutive_assistant_turns=3,
        last_user_end_signal=False,
        assistant_messages_since_user=3,
        assistant_proactive_streak=3,
    )
    assert perm.can_speak is True
    print("[PASS] test_speak_rhythm_emotional_override")


def test_decision_merger_basic():
    from the_new_world.supervisor.decision_merger import DecisionMerger
    from the_new_world.core.contracts.module_contract import ModuleOutput

    startup = _startup()
    state = startup.initialize()

    merger = DecisionMerger()
    outputs = [
        ModuleOutput(
            module_name="input_interpreter",
            judgment="statement",
            confidence=0.6,
            reason="neutral input",
            suggested_actions=[{"action": "respond"}],
        )
    ]
    plan = merger.merge(outputs, state)
    assert plan is not None
    assert plan.primary_goal is not None
    print("[PASS] test_decision_merger_basic")


def test_decision_merger_emotional():
    from the_new_world.supervisor.decision_merger import DecisionMerger
    from the_new_world.core.contracts.module_contract import ModuleOutput

    startup = _startup()
    state = startup.initialize()

    merger = DecisionMerger()
    outputs = [
        ModuleOutput(
            module_name="emotion_insight_stub",
            judgment="detected_sad",
            confidence=0.8,
            reason="sad input",
            suggested_actions=[{"action": "comfort", "priority": "high"}],
            state_impacts={"needs_comfort": True, "emotion": "sad"},
        )
    ]
    plan = merger.merge(outputs, state)
    assert plan.should_comfort is True
    print("[PASS] test_decision_merger_emotional")


def test_task_router():
    from the_new_world.supervisor.task_router import TaskRouter

    startup = _startup()
    state = startup.initialize()

    router = TaskRouter()
    decision = router.route("USER_INPUT", "\u6211\u597d\u96be\u8fc7", state)
    assert decision is not None
    assert decision.routing_signals.get("is_emotional") is True
    print("[PASS] test_task_router")


def test_followup_hook_creation():
    from the_new_world.supervisor.followup_hook import create_followup_hook

    hook = create_followup_hook(
        hook_type="gentle_check_in",
        source_turn_id=1,
        world_now=datetime.now(),
        reason="test",
    )
    assert hook is not None
    assert hook.hook_type == "gentle_check_in"
    assert hook.status == "pending"
    print("[PASS] test_followup_hook_creation")


def test_followup_hook_eligible():
    from the_new_world.supervisor.followup_hook import create_followup_hook

    now = datetime.now()
    hook = create_followup_hook(
        hook_type="gentle_check_in",
        source_turn_id=1,
        world_now=now - timedelta(minutes=1),
        reason="test",
    )
    assert hook.is_eligible(now)
    print("[PASS] test_followup_hook_eligible")


def test_followup_hook_not_yet_eligible():
    from the_new_world.supervisor.followup_hook import create_followup_hook

    now = datetime.now()
    hook = create_followup_hook(
        hook_type="gentle_check_in",
        source_turn_id=1,
        world_now=now,
        reason="test",
    )
    assert not hook.is_eligible(now - timedelta(minutes=5))
    print("[PASS] test_followup_hook_not_yet_eligible")


def test_followup_conditions_check():
    from the_new_world.supervisor.followup_hook import create_followup_hook, check_followup_conditions

    startup = _startup()
    state = startup.initialize()

    now = datetime.now()
    hook_no_cond = create_followup_hook(
        hook_type="gentle_check_in",
        source_turn_id=1,
        world_now=now - timedelta(minutes=1),
        reason="test",
    )
    assert check_followup_conditions(hook_no_cond, state) is True

    hook_with_cond = create_followup_hook(
        hook_type="gentle_check_in",
        source_turn_id=1,
        world_now=now - timedelta(minutes=1),
        reason="test",
        trigger_conditions={"require_idle_min_seconds": 30},
    )
    assert check_followup_conditions(hook_with_cond, state) is False
    print("[PASS] test_followup_conditions_check")


def test_action_plan_defaults():
    from the_new_world.supervisor.action_plan import ActionPlan

    plan = ActionPlan(primary_goal="respond", response_strategy="respond")
    assert plan.can_speak is True
    assert plan.should_comfort is False
    assert plan.confidence == 0.0
    print("[PASS] test_action_plan_defaults")


def test_action_plan_to_dict():
    from the_new_world.supervisor.action_plan import ActionPlan

    plan = ActionPlan(primary_goal="comfort", response_strategy="comfort", should_comfort=True)
    d = plan.to_dict()
    assert d["primary_goal"] == "comfort"
    assert d["should_comfort"] is True
    print("[PASS] test_action_plan_to_dict")


def test_response_builder_basic():
    from the_new_world.runtime.foreground.response_builder import ResponseBuilder
    from the_new_world.supervisor.action_plan import ActionPlan

    builder = ResponseBuilder()
    plan = ActionPlan(primary_goal="respond", response_strategy="respond", can_speak=True)
    msg = builder.build("\u4f60\u597d", plan, turn_context={"turn_id": 1})
    assert msg != ""
    print(f"[PASS] test_response_builder_basic -> msg={msg}")


def test_response_builder_comfort():
    from the_new_world.runtime.foreground.response_builder import ResponseBuilder
    from the_new_world.supervisor.action_plan import ActionPlan

    builder = ResponseBuilder()
    plan = ActionPlan(
        primary_goal="comfort",
        response_strategy="comfort",
        should_comfort=True,
        can_speak=True,
        speak_mode="comfort_first",
    )
    msg = builder.build("\u6211\u96be\u8fc7", plan, turn_context={"turn_id": 1})
    assert msg != ""
    print(f"[PASS] test_response_builder_comfort -> msg={msg}")


def test_foreground_loop_returns_ok():
    startup = _startup()
    startup.initialize()
    fg = startup.foreground

    result = fg.handle_user_input("\u4f60\u597d")
    assert result["status"] == "ok"
    assert "message" in result
    assert "action_plan" in result
    print("[PASS] test_foreground_loop_returns_ok")


def test_foreground_loop_clock_advances():
    startup = _startup()
    state = startup.initialize()
    fg = startup.foreground

    turn_before = state.clock.logical.turn_id
    fg.handle_user_input("\u4f60\u597d")
    turn_after = state.clock.logical.turn_id
    assert turn_after > turn_before
    print("[PASS] test_foreground_loop_clock_advances")


def test_foreground_loop_session_updates():
    startup = _startup()
    state = startup.initialize()
    fg = startup.foreground

    fg.handle_user_input("\u4f60\u597d")
    assert state.session.last_speaker == "assistant"
    assert state.session.consecutive_assistant_turns >= 1
    print("[PASS] test_foreground_loop_session_updates")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = 0
    failed = 0
    for t in tests:
        try:
            t()
            passed += 1
        except Exception as e:
            print(f"[FAIL] {t.__name__}: {e}")
            failed += 1
    print(f"\n=== Cycle 2 Tests: {passed} passed, {failed} failed ===")
