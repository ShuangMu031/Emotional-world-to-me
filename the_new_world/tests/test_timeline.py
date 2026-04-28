import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from datetime import timedelta
from the_new_world.core.timeline.timeline_engine import TimelineEngine
from the_new_world.core.state.runtime_state import create_empty_runtime
from the_new_world.core.state.emotion_state import EmotionState
from the_new_world.core.state.session_state import SessionState
from the_new_world.shared.enums import SessionStatus
from the_new_world.config.time_config import TimeConfig


def test_timeline_default_rules():
    engine = TimelineEngine()
    rules = engine.list_rules()
    assert "session_idle_update" in rules
    assert "emotion_decay" in rules
    assert "short_term_memory_expiry" in rules
    assert "world_tick" in rules
    assert "plan_expiry_check" in rules
    print(f"[PASS] test_timeline_default_rules: {rules}")


def test_timeline_tick_applies_rules():
    engine = TimelineEngine()
    state = create_empty_runtime(time_config=TimeConfig())
    state.emotion_state.intensity = 0.8
    results = engine.tick(state, timedelta(seconds=60))
    assert len(results) > 0, "should apply at least some rules"
    rule_names = [r.rule_name for r in results]
    assert "emotion_decay" in rule_names, f"emotion_decay should be applied, got {rule_names}"
    assert "world_tick" in rule_names, f"world_tick should be applied, got {rule_names}"
    print(f"[PASS] test_timeline_tick_applies_rules: {rule_names}")


def test_timeline_emotion_decay():
    engine = TimelineEngine()
    state = create_empty_runtime(time_config=TimeConfig())
    state.emotion_state.intensity = 0.8
    engine.tick(state, timedelta(seconds=60))
    assert state.emotion_state.intensity < 0.8, f"intensity should decay: {state.emotion_state.intensity}"
    print(f"[PASS] test_timeline_emotion_decay: intensity={state.emotion_state.intensity:.4f}")


def test_timeline_session_idle():
    engine = TimelineEngine()
    state = create_empty_runtime(time_config=TimeConfig())
    state.session.is_user_present = True
    state.session.status = SessionStatus.ACTIVE
    engine.tick(state, timedelta(seconds=1))
    assert state.session.status.value in ("active", "idle")
    print(f"[PASS] test_timeline_session_idle: status={state.session.status.value}")


def test_timeline_add_remove_rule():
    from the_new_world.core.timeline.rules.base_rule import BaseRule
    from the_new_world.core.contracts.rule_contract import RuleOutput

    class TestRule(BaseRule):
        def name(self): return "test_custom"
        def applies_to(self, state): return True
        def apply(self, state, delta_seconds): return RuleOutput(rule_name="test_custom", target="test", changes=[])
        def priority(self): return 99

    engine = TimelineEngine()
    engine.add_rule(TestRule())
    assert "test_custom" in engine.list_rules()
    engine.remove_rule("test_custom")
    assert "test_custom" not in engine.list_rules()
    print("[PASS] test_timeline_add_remove_rule")


def test_timeline_world_tick_uses_world_now():
    engine = TimelineEngine()
    state = create_empty_runtime(time_config=TimeConfig(world_time_multiplier=1.0))
    state.clock.advance(timedelta(seconds=10))
    old_update = state.world_state.last_world_update_at
    engine.tick(state, timedelta(seconds=10))
    new_update = state.world_state.last_world_update_at
    assert new_update >= old_update
    print(f"[PASS] test_timeline_world_tick_uses_world_now")


if __name__ == "__main__":
    test_timeline_default_rules()
    test_timeline_tick_applies_rules()
    test_timeline_emotion_decay()
    test_timeline_session_idle()
    test_timeline_add_remove_rule()
    test_timeline_world_tick_uses_world_now()
    print("\nAll test_timeline tests passed!")
