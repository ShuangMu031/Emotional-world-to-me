import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from the_new_world.runtime.bootstrap.startup import Startup
from the_new_world.memory.memory_entry import MemoryEntry
from the_new_world.memory.short_term_memory import ShortTermMemory
from the_new_world.memory.short_term_recall import ShortTermRecall, RecentContextBundle


def _startup(**kwargs):
    return Startup(load_memory=False, **kwargs)


def test_memory_entry_creation():
    entry = MemoryEntry(
        entry_id="test-1",
        turn_id=1,
        speaker="user",
        message="\u4f60\u597d",
        created_at_real=datetime.now(),
        created_at_world=datetime.now(),
        emotion_snapshot={"emotion": "neutral", "intensity": 0.3},
        tags=["user_input"],
        importance=0.5,
    )
    assert entry.entry_id == "test-1"
    assert entry.speaker == "user"
    assert entry.is_active is True
    assert not entry.is_expired(datetime.now())
    print("[PASS] test_memory_entry_creation")


def test_memory_entry_expiry():
    past = datetime.now() - timedelta(hours=2)
    entry = MemoryEntry(
        entry_id="test-2",
        turn_id=1,
        speaker="user",
        message="\u65e7\u6d88\u606f",
        created_at_real=past,
        created_at_world=past,
        expires_at_world=past + timedelta(minutes=30),
    )
    assert entry.is_expired(datetime.now())
    entry.deactivate()
    assert entry.is_active is False
    print("[PASS] test_memory_entry_expiry")


def test_memory_entry_boost():
    entry = MemoryEntry(
        entry_id="test-3",
        turn_id=1,
        speaker="assistant",
        message="\u6211\u5728",
        created_at_real=datetime.now(),
        created_at_world=datetime.now(),
        importance=0.5,
    )
    entry.boost_importance(0.3)
    assert entry.importance == 0.8
    print("[PASS] test_memory_entry_boost")


def test_short_term_memory_write():
    stm = ShortTermMemory()
    now = datetime.now()
    entry = stm.write(
        turn_id=1,
        speaker="user",
        message="\u4f60\u597d",
        real_now=now,
        world_now=now,
        tags=["user_input"],
    )
    assert entry.speaker == "user"
    assert stm.count == 1
    assert stm.active_count == 1
    print("[PASS] test_short_term_memory_write")


def test_short_term_memory_get_recent():
    stm = ShortTermMemory()
    now = datetime.now()
    for i in range(5):
        stm.write(turn_id=i+1, speaker="user" if i % 2 == 0 else "assistant",
                   message=f"msg{i}", real_now=now, world_now=now)
    recent = stm.get_recent(n=3)
    assert len(recent) == 3
    assert recent[-1].message == "msg4"
    print("[PASS] test_short_term_memory_get_recent")


def test_short_term_memory_get_by_speaker():
    stm = ShortTermMemory()
    now = datetime.now()
    stm.write(turn_id=1, speaker="user", message="hi", real_now=now, world_now=now)
    stm.write(turn_id=1, speaker="assistant", message="hello", real_now=now, world_now=now)
    stm.write(turn_id=2, speaker="user", message="how are you", real_now=now, world_now=now)

    user_entries = stm.get_latest_user(n=2)
    assert len(user_entries) == 2
    assert all(e.speaker == "user" for e in user_entries)

    asst_entries = stm.get_latest_assistant(n=2)
    assert len(asst_entries) == 1
    assert asst_entries[0].speaker == "assistant"
    print("[PASS] test_short_term_memory_get_by_speaker")


def test_short_term_memory_expire():
    stm = ShortTermMemory(default_ttl_seconds=60.0)
    now = datetime.now()
    old = now - timedelta(hours=2)
    stm.write(turn_id=1, speaker="user", message="old", real_now=old, world_now=old)
    stm.write(turn_id=2, speaker="user", message="new", real_now=now, world_now=now)

    expired = stm.expire_entries(now)
    assert len(expired) == 1
    assert expired[0].message == "old"
    assert stm.active_count == 1
    print("[PASS] test_short_term_memory_expire")


def test_short_term_memory_followup():
    stm = ShortTermMemory()
    now = datetime.now()
    stm.write(turn_id=1, speaker="assistant", message="\u6211\u5728",
              real_now=now, world_now=now, followup_hook_id="hook-1")
    stm.write(turn_id=2, speaker="assistant", message="\u55ef",
              real_now=now, world_now=now)

    with_followup = stm.get_entries_with_followup()
    assert len(with_followup) == 1
    assert with_followup[0].followup_hook_id == "hook-1"
    print("[PASS] test_short_term_memory_followup")


def test_short_term_memory_boost_followup():
    stm = ShortTermMemory()
    now = datetime.now()
    stm.write(turn_id=1, speaker="assistant", message="\u6211\u5728",
              real_now=now, world_now=now, followup_hook_id="hook-1", importance=0.5)
    stm.boost_followup_entries(delta=0.2)
    entries = stm.get_entries_with_followup()
    assert entries[0].importance == 0.7
    print("[PASS] test_short_term_memory_boost_followup")


def test_short_term_recall_bundle():
    stm = ShortTermMemory()
    now = datetime.now()
    stm.write(turn_id=1, speaker="user", message="\u6211\u597d\u96be\u8fc7",
              real_now=now, world_now=now,
              emotion_snapshot={"emotion": "sad", "intensity": 0.8})
    stm.write(turn_id=1, speaker="assistant", message="\u6211\u5728\u8fd9\u91cc",
              real_now=now, world_now=now,
              speak_mode="comfort_only", tags=["assistant_output", "comfort"],
              emotion_snapshot={"emotion": "sad", "intensity": 0.7})

    recall = ShortTermRecall()
    bundle = recall.recall(stm)

    assert len(bundle.recent_user_messages) == 1
    assert bundle.recent_user_messages[0] == "\u6211\u597d\u96be\u8fc7"
    assert len(bundle.recent_assistant_messages) == 1
    assert bundle.last_assistant_speak_mode == "comfort_only"
    assert bundle.recent_comfort_count == 1
    assert bundle.turn_count == 1
    print("[PASS] test_short_term_recall_bundle")


def test_short_term_recall_unfinished_threads():
    stm = ShortTermMemory()
    now = datetime.now()
    stm.write(turn_id=1, speaker="assistant", message="\u6211\u5728",
              real_now=now, world_now=now, followup_hook_id="hook-1",
              speak_mode="comfort_first")
    stm.write(turn_id=2, speaker="assistant", message="\u55ef",
              real_now=now, world_now=now)

    recall = ShortTermRecall()
    bundle = recall.recall(stm)

    assert len(bundle.recent_unfinished_threads) == 1
    assert bundle.recent_unfinished_threads[0]["followup_hook_id"] == "hook-1"
    assert bundle.last_assistant_had_followup is False
    print("[PASS] test_short_term_recall_unfinished_threads")


def test_foreground_loop_writes_memory():
    startup = _startup()
    startup.initialize()
    fg = startup.foreground
    state = startup.state

    assert state.short_term_memory.count == 0

    fg.handle_user_input("\u4f60\u597d")
    assert state.short_term_memory.count == 2

    user_entries = state.short_term_memory.get_latest_user(n=1)
    assert len(user_entries) == 1
    assert user_entries[0].message == "\u4f60\u597d"
    assert user_entries[0].speaker == "user"

    asst_entries = state.short_term_memory.get_latest_assistant(n=1)
    assert len(asst_entries) == 1
    assert asst_entries[0].speaker == "assistant"
    print("[PASS] test_foreground_loop_writes_memory")


def test_foreground_loop_memory_emotion_snapshot():
    startup = _startup()
    startup.initialize()
    fg = startup.foreground
    state = startup.state

    fg.handle_user_input("\u6211\u597d\u96be\u8fc7\u554a")
    asst_entries = state.short_term_memory.get_latest_assistant(n=1)
    assert len(asst_entries) == 1
    assert asst_entries[0].emotion_snapshot is not None
    assert "emotion" in asst_entries[0].emotion_snapshot
    print("[PASS] test_foreground_loop_memory_emotion_snapshot")


def test_foreground_loop_memory_tags():
    startup = _startup()
    startup.initialize()
    fg = startup.foreground
    state = startup.state

    fg.handle_user_input("\u6211\u597d\u96be\u8fc7\u554a")
    asst_entries = state.short_term_memory.get_latest_assistant(n=1)
    assert "assistant_output" in asst_entries[0].tags
    assert "comfort" in asst_entries[0].tags
    print("[PASS] test_foreground_loop_memory_tags")


def test_foreground_loop_memory_importance_by_emotion():
    startup = _startup()
    startup.initialize()
    fg = startup.foreground
    state = startup.state

    fg.handle_user_input("\u6211\u597d\u96be\u8fc7\u554a")
    asst_entries = state.short_term_memory.get_latest_assistant(n=1)
    assert asst_entries[0].importance >= 0.65
    print(f"[PASS] test_foreground_loop_memory_importance_by_emotion -> importance={asst_entries[0].importance}")


def test_supervisor_uses_recent_context():
    startup = _startup()
    startup.initialize()
    fg = startup.foreground
    state = startup.state

    fg.handle_user_input("\u6211\u597d\u96be\u8fc7\u554a")
    fg.handle_user_input("\u8fd8\u662f\u5f88\u96be\u8fc7")

    assert state.short_term_memory.count == 4
    recall = ShortTermRecall()
    bundle = recall.recall(state.short_term_memory)
    assert bundle.turn_count >= 2
    assert len(bundle.recent_user_messages) >= 2
    print("[PASS] test_supervisor_uses_recent_context")


def test_decision_merger_context_adjusts_comfort():
    from the_new_world.memory.short_term_recall import RecentContextBundle

    ctx = RecentContextBundle(
        recent_comfort_count=2,
        last_assistant_speak_mode="comfort_first",
    )

    from the_new_world.supervisor.decision_merger import DecisionMerger
    merger = DecisionMerger()
    result = merger._adjust_comfort_with_context(True, ctx)
    assert result is False

    result2 = merger._adjust_comfort_with_context(True, RecentContextBundle())
    assert result2 is True
    print("[PASS] test_decision_merger_context_adjusts_comfort")


def test_response_builder_context_aware():
    from the_new_world.runtime.foreground.response_builder import ResponseBuilder
    from the_new_world.supervisor.action_plan import ActionPlan
    from the_new_world.memory.short_term_recall import RecentContextBundle

    builder = ResponseBuilder()
    plan = ActionPlan(
        primary_goal="comfort",
        response_strategy="comfort",
        should_comfort=True,
        can_speak=True,
        speak_mode="comfort_first",
    )

    ctx = RecentContextBundle(recent_comfort_count=2)
    msg = builder.build("\u6211\u96be\u8fc7", plan, turn_context={"turn_id": 1}, recent_context=ctx)
    assert msg != ""
    assert "\u6211\u8fd8\u5728" in msg or "\u8fd8\u5728\u542c" in msg or "\u6211\u5728\u8fd9\u91cc" in msg
    print(f"[PASS] test_response_builder_context_aware -> msg={msg}")


def test_response_builder_emotion_continue():
    from the_new_world.runtime.foreground.response_builder import ResponseBuilder
    from the_new_world.supervisor.action_plan import ActionPlan
    from the_new_world.memory.short_term_recall import RecentContextBundle

    builder = ResponseBuilder()
    plan = ActionPlan(
        primary_goal="comfort",
        response_strategy="comfort",
        should_comfort=True,
        can_speak=True,
        speak_mode="comfort_first",
    )

    ctx = RecentContextBundle(
        recent_comfort_count=0,
        last_assistant_speak_mode="comfort_first",
    )
    msg = builder.build("\u8fd8\u662f\u96be\u8fc7", plan, turn_context={"turn_id": 2}, recent_context=ctx)
    assert msg != ""
    print(f"[PASS] test_response_builder_emotion_continue -> msg={msg}")


def test_short_term_memory_max_entries():
    stm = ShortTermMemory(max_entries=3)
    now = datetime.now()
    for i in range(5):
        stm.write(turn_id=i+1, speaker="user", message=f"msg{i}",
                  real_now=now, world_now=now)
    assert stm.count <= 3
    print("[PASS] test_short_term_memory_max_entries")


def test_memory_rules_registered():
    startup = _startup()
    state = startup.initialize()
    from the_new_world.core.timeline.timeline_engine import TimelineEngine
    engine = TimelineEngine()
    rule_names = engine.list_rules()
    assert "short_term_memory_expiry" in rule_names
    assert "followup_entry_extension" in rule_names
    assert "active_thread_boost" in rule_names
    assert "memory_expiry" not in rule_names
    print(f"[PASS] test_memory_rules_registered -> rules={rule_names}")


def test_short_term_memory_expiry_rule():
    from the_new_world.core.timeline.rules.memory_rules import ShortTermMemoryExpiryRule
    startup = _startup()
    state = startup.initialize()

    now = datetime.now()
    old = now - timedelta(hours=2)
    state.short_term_memory.write(turn_id=1, speaker="user", message="old",
                                   real_now=old, world_now=old)
    state.short_term_memory.write(turn_id=2, speaker="user", message="new",
                                   real_now=now, world_now=now)

    rule = ShortTermMemoryExpiryRule()
    assert rule.applies_to(state)
    result = rule.apply(state, 60.0)
    assert result.rule_name == "short_term_memory_expiry"
    assert result.changes[0]["expired_count"] >= 1
    print("[PASS] test_short_term_memory_expiry_rule")


def test_followup_entry_extension_rule():
    from the_new_world.core.timeline.rules.memory_rules import FollowupEntryExtensionRule
    startup = _startup()
    state = startup.initialize()

    now = datetime.now()
    near_expiry = now + timedelta(minutes=3)
    entry = MemoryEntry(
        entry_id="stm_test_ext",
        turn_id=1,
        speaker="assistant",
        message="\u6211\u5728",
        created_at_real=now,
        created_at_world=now,
        followup_hook_id="hook-1",
        expires_at_world=near_expiry,
    )
    state.short_term_memory.add_entry(entry)

    rule = FollowupEntryExtensionRule()
    assert rule.applies_to(state)
    result = rule.apply(state, 60.0)
    assert result.rule_name == "followup_entry_extension"
    assert result.changes[0]["count"] >= 1
    print("[PASS] test_followup_entry_extension_rule")


def test_active_thread_boost_rule():
    from the_new_world.core.timeline.rules.memory_rules import ActiveThreadBoostRule
    startup = _startup()
    state = startup.initialize()

    now = datetime.now()
    state.short_term_memory.write(
        turn_id=1, speaker="assistant", message="\u6211\u5728",
        real_now=now, world_now=now,
        tags=["assistant_output", "has_followup"],
        emotion_snapshot={"emotion": state.emotion_state.current_emotion.value, "intensity": 0.5},
    )

    rule = ActiveThreadBoostRule()
    assert rule.applies_to(state)
    result = rule.apply(state, 60.0)
    assert result.rule_name == "active_thread_boost"
    assert result.changes[0]["count"] >= 1
    print("[PASS] test_active_thread_boost_rule")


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
    print(f"\n=== Cycle 3 Smoke Tests: {passed} passed, {failed} failed ===")
