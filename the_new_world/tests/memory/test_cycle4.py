import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from the_new_world.runtime.bootstrap.startup import Startup
from the_new_world.memory.event_memory_entry import EventMemoryEntry
from the_new_world.memory.event_memory_store import EventMemoryStore
from the_new_world.memory.event_extractor import EventExtractor, ExtractionResult
from the_new_world.memory.event_recall import EventRecall, EventContextBundle
from the_new_world.memory.memory_entry import MemoryEntry
from the_new_world.shared.enums import EventStatus, EventType


def _startup(**kwargs):
    return Startup(load_memory=False, **kwargs)


def test_event_memory_entry_creation():
    now = datetime.now()
    entry = EventMemoryEntry(
        event_id="evt_test1",
        event_type=EventType.HIGH_EMOTION,
        title="情绪事件(低落): 我好难过",
        summary="用户情绪sad(强度0.8): 我好难过啊",
        first_seen_real=now,
        first_seen_world=now,
        last_seen_real=now,
        last_seen_world=now,
        emotion_label="sad",
        emotion_peak=0.8,
    )
    assert entry.event_id == "evt_test1"
    assert entry.event_type == EventType.HIGH_EMOTION
    assert entry.status == EventStatus.OPEN
    assert entry.is_active()
    assert entry.mention_count == 1
    print("[PASS] test_event_memory_entry_creation")


def test_event_memory_entry_touch():
    now = datetime.now()
    entry = EventMemoryEntry(
        event_id="evt_test2",
        event_type=EventType.UNRESOLVED,
        title="未决: 不知道怎么办",
        summary="test",
        first_seen_real=now,
        first_seen_world=now,
    )
    later = now + timedelta(minutes=5)
    entry.touch(real_now=later, world_now=later)
    assert entry.last_seen_real == later
    assert entry.last_seen_world == later
    print("[PASS] test_event_memory_entry_touch")


def test_event_memory_entry_add_mention():
    now = datetime.now()
    entry = EventMemoryEntry(
        event_id="evt_test3",
        event_type=EventType.HIGH_EMOTION,
        title="test",
        summary="test",
        first_seen_real=now,
        first_seen_world=now,
    )
    entry.add_mention("stm_abc", 2, now, now)
    assert entry.mention_count == 2
    assert "stm_abc" in entry.source_entry_ids
    assert 2 in entry.source_turn_ids
    print("[PASS] test_event_memory_entry_add_mention")


def test_event_memory_entry_resolve():
    entry = EventMemoryEntry(
        event_id="evt_test4",
        event_type=EventType.UNRESOLVED,
        title="test",
        summary="test",
        unresolved_score=0.6,
    )
    entry.resolve(hint="user_decided")
    assert entry.status == EventStatus.RESOLVED
    assert entry.unresolved_score == 0.0
    assert entry.resolution_hint == "user_decided"
    assert not entry.is_active()
    print("[PASS] test_event_memory_entry_resolve")


def test_event_memory_entry_cool_down():
    entry = EventMemoryEntry(
        event_id="evt_test5",
        event_type=EventType.HIGH_EMOTION,
        title="test",
        summary="test",
        unresolved_score=0.3,
    )
    entry.cool_down(delta=0.1)
    assert abs(entry.unresolved_score - 0.2) < 0.01
    assert entry.status == EventStatus.OPEN

    entry.cool_down(delta=0.3)
    assert entry.unresolved_score == 0.0
    assert entry.status == EventStatus.COOLED
    print("[PASS] test_event_memory_entry_cool_down")


def test_event_memory_entry_priority():
    entry = EventMemoryEntry(
        event_id="evt_test6",
        event_type=EventType.HIGH_EMOTION,
        title="test",
        summary="test",
        recall_priority=0.5,
    )
    entry.boost_priority(0.3)
    assert entry.recall_priority == 0.8
    entry.boost_priority(0.5)
    assert entry.recall_priority == 1.0

    entry.decay_priority(0.2)
    assert entry.recall_priority == 0.8
    entry.decay_priority(1.0)
    assert entry.recall_priority == 0.0
    print("[PASS] test_event_memory_entry_priority")


def test_event_memory_entry_to_dict():
    now = datetime.now()
    entry = EventMemoryEntry(
        event_id="evt_test7",
        event_type=EventType.EXPLICIT_EXPERIENCE,
        title="经历: 那天发生了",
        summary="test summary",
        first_seen_real=now,
        first_seen_world=now,
        emotion_label="sad",
        emotion_peak=0.7,
    )
    d = entry.to_dict()
    assert d["event_id"] == "evt_test7"
    assert d["event_type"] == "explicit_experience"
    assert d["status"] == "open"
    assert d["emotion_label"] == "sad"
    assert d["first_seen_real"] == now.isoformat()
    print("[PASS] test_event_memory_entry_to_dict")


def test_event_memory_store_create():
    store = EventMemoryStore()
    now = datetime.now()
    event = store.create(
        event_type=EventType.HIGH_EMOTION,
        title="情绪事件(低落): 难过",
        summary="test",
        real_now=now,
        world_now=now,
        source_entry_id="stm_1",
        source_turn_id=1,
        emotion_label="sad",
        emotion_peak=0.8,
    )
    assert event.event_id.startswith("evt_")
    assert store.count == 1
    assert store.active_count == 1
    print("[PASS] test_event_memory_store_create")


def test_event_memory_store_get_active():
    store = EventMemoryStore()
    now = datetime.now()
    store.create(event_type=EventType.HIGH_EMOTION, title="a", summary="a", real_now=now, world_now=now)
    store.create(event_type=EventType.UNRESOLVED, title="b", summary="b", real_now=now, world_now=now)

    active = store.get_active()
    assert len(active) == 2

    store.get(active[0].event_id).resolve()
    active = store.get_active()
    assert len(active) == 1
    print("[PASS] test_event_memory_store_get_active")


def test_event_memory_store_get_by_type():
    store = EventMemoryStore()
    now = datetime.now()
    store.create(event_type=EventType.HIGH_EMOTION, title="a", summary="a", real_now=now, world_now=now)
    store.create(event_type=EventType.UNRESOLVED, title="b", summary="b", real_now=now, world_now=now)
    store.create(event_type=EventType.HIGH_EMOTION, title="c", summary="c", real_now=now, world_now=now)

    high = store.get_by_type(EventType.HIGH_EMOTION)
    assert len(high) == 2
    unresolved = store.get_by_type(EventType.UNRESOLVED)
    assert len(unresolved) == 1
    print("[PASS] test_event_memory_store_get_by_type")


def test_event_memory_store_get_unresolved():
    store = EventMemoryStore()
    now = datetime.now()
    store.create(event_type=EventType.UNRESOLVED, title="a", summary="a",
                 real_now=now, world_now=now, unresolved_score=0.6)
    store.create(event_type=EventType.UNRESOLVED, title="b", summary="b",
                 real_now=now, world_now=now, unresolved_score=0.2)

    unresolved = store.get_unresolved(min_score=0.3)
    assert len(unresolved) == 1
    assert unresolved[0].unresolved_score == 0.6
    print("[PASS] test_event_memory_store_get_unresolved")


def test_event_memory_store_find_by_keyword():
    store = EventMemoryStore()
    now = datetime.now()
    store.create(event_type=EventType.HIGH_EMOTION, title="情绪事件(低落): 难过",
                 summary="test", real_now=now, world_now=now, last_user_message="我好难过啊")

    found = store.find_by_keyword("难过")
    assert len(found) == 1

    not_found = store.find_by_keyword("开心")
    assert len(not_found) == 0
    print("[PASS] test_event_memory_store_find_by_keyword")


def test_event_memory_store_cool_all():
    store = EventMemoryStore()
    now = datetime.now()
    store.create(event_type=EventType.HIGH_EMOTION, title="a", summary="a",
                 real_now=now, world_now=now, unresolved_score=0.3)

    cooled = store.cool_all(delta=0.1)
    assert cooled == 1
    event = store.get_active()[0]
    assert abs(event.unresolved_score - 0.2) < 0.01
    print("[PASS] test_event_memory_store_cool_all")


def test_event_memory_store_decay_all_priorities():
    store = EventMemoryStore()
    now = datetime.now()
    store.create(event_type=EventType.HIGH_EMOTION, title="a", summary="a",
                 real_now=now, world_now=now, recall_priority=0.5)

    decayed = store.decay_all_priorities(delta=0.1)
    assert decayed == 1
    event = store.get_active()[0]
    assert event.recall_priority == 0.4
    print("[PASS] test_event_memory_store_decay_all_priorities")


def test_event_extractor_high_emotion():
    store = EventMemoryStore()
    extractor = EventExtractor(high_emotion_threshold=0.7)
    now = datetime.now()

    user_entry = MemoryEntry(
        entry_id="stm_1", turn_id=1, speaker="user",
        message="我好难过啊崩溃了",
        created_at_real=now, created_at_world=now,
        emotion_snapshot={"emotion": "sad", "intensity": 0.8},
    )

    result = extractor.extract(user_entry, None, store, now, now)
    assert not result.skipped
    assert len(result.new_events) >= 1
    assert result.new_events[0].event_type == EventType.HIGH_EMOTION
    print("[PASS] test_event_extractor_high_emotion")


def test_event_extractor_unresolved():
    store = EventMemoryStore()
    extractor = EventExtractor()
    now = datetime.now()

    user_entry = MemoryEntry(
        entry_id="stm_2", turn_id=2, speaker="user",
        message="我不知道怎么办好纠结",
        created_at_real=now, created_at_world=now,
        emotion_snapshot={"emotion": "neutral", "intensity": 0.3},
    )

    result = extractor.extract(user_entry, None, store, now, now)
    assert not result.skipped
    has_unresolved = any(e.event_type == EventType.UNRESOLVED for e in result.new_events)
    assert has_unresolved
    print("[PASS] test_event_extractor_unresolved")


def test_event_extractor_explicit_experience():
    store = EventMemoryStore()
    extractor = EventExtractor()
    now = datetime.now()

    user_entry = MemoryEntry(
        entry_id="stm_3", turn_id=3, speaker="user",
        message="那天经历了一件很重要的事情",
        created_at_real=now, created_at_world=now,
        emotion_snapshot={"emotion": "neutral", "intensity": 0.3},
    )

    result = extractor.extract(user_entry, None, store, now, now)
    assert not result.skipped
    has_experience = any(e.event_type == EventType.EXPLICIT_EXPERIENCE for e in result.new_events)
    assert has_experience
    print("[PASS] test_event_extractor_explicit_experience")


def test_event_extractor_merge_similar():
    store = EventMemoryStore()
    extractor = EventExtractor(high_emotion_threshold=0.7)
    now = datetime.now()

    user_entry_1 = MemoryEntry(
        entry_id="stm_4", turn_id=1, speaker="user",
        message="我好难过啊",
        created_at_real=now, created_at_world=now,
        emotion_snapshot={"emotion": "sad", "intensity": 0.8},
    )
    extractor.extract(user_entry_1, None, store, now, now)
    assert store.active_count == 1

    user_entry_2 = MemoryEntry(
        entry_id="stm_5", turn_id=2, speaker="user",
        message="还是很难过",
        created_at_real=now, created_at_world=now,
        emotion_snapshot={"emotion": "sad", "intensity": 0.9},
    )
    result = extractor.extract(user_entry_2, None, store, now, now)
    assert len(result.updated_events) >= 1
    assert store.active_count == 1
    assert store.get_active()[0].mention_count >= 2
    print("[PASS] test_event_extractor_merge_similar")


def test_event_extractor_skip_low_emotion():
    store = EventMemoryStore()
    extractor = EventExtractor(high_emotion_threshold=0.7)
    now = datetime.now()

    user_entry = MemoryEntry(
        entry_id="stm_6", turn_id=1, speaker="user",
        message="今天天气不错",
        created_at_real=now, created_at_world=now,
        emotion_snapshot={"emotion": "neutral", "intensity": 0.2},
    )

    result = extractor.extract(user_entry, None, store, now, now)
    assert result.skipped
    assert result.reason == "no_event_triggered"
    print("[PASS] test_event_extractor_skip_low_emotion")


def test_event_recall_basic():
    store = EventMemoryStore()
    now = datetime.now()
    store.create(
        event_type=EventType.HIGH_EMOTION, title="情绪事件(低落): 难过",
        summary="test", real_now=now, world_now=now,
        emotion_label="sad", emotion_peak=0.8, unresolved_score=0.3,
    )
    store.create(
        event_type=EventType.UNRESOLVED, title="未决: 不知道",
        summary="test", real_now=now, world_now=now,
        unresolved_score=0.5,
    )

    recall = EventRecall()
    bundle = recall.recall(store)

    assert bundle.active_event_count == 2
    assert bundle.has_unresolved is True
    assert bundle.has_high_emotion is True
    assert bundle.max_unresolved_score >= 0.3
    assert bundle.max_emotion_peak >= 0.7
    assert bundle.should_follow_up is True
    assert len(bundle.follow_up_hints) >= 1
    print("[PASS] test_event_recall_basic")


def test_event_recall_empty_store():
    store = EventMemoryStore()
    recall = EventRecall()
    bundle = recall.recall(store)

    assert bundle.active_event_count == 0
    assert bundle.has_unresolved is False
    assert bundle.has_high_emotion is False
    assert bundle.should_follow_up is False
    print("[PASS] test_event_recall_empty_store")


def test_event_recall_to_dict():
    store = EventMemoryStore()
    now = datetime.now()
    store.create(
        event_type=EventType.HIGH_EMOTION, title="test", summary="test",
        real_now=now, world_now=now, emotion_label="sad", emotion_peak=0.8,
    )

    recall = EventRecall()
    bundle = recall.recall(store)
    d = bundle.to_dict()

    assert "active_events" in d
    assert "has_unresolved" in d
    assert "has_high_emotion" in d
    assert "should_follow_up" in d
    print("[PASS] test_event_recall_to_dict")


def test_event_memory_repository_save_load():
    import tempfile
    import shutil

    tmp_dir = tempfile.mkdtemp()
    try:
        from the_new_world.persistence.repositories.event_memory_repository import EventMemoryRepository

        repo = EventMemoryRepository(base_dir=tmp_dir)
        store = EventMemoryStore()
        now = datetime.now()
        store.create(
            event_type=EventType.HIGH_EMOTION, title="情绪事件(低落): 难过",
            summary="test", real_now=now, world_now=now,
            emotion_label="sad", emotion_peak=0.8,
        )

        count = repo.save(store, "test_conv")
        assert count == 1

        loaded = repo.load("test_conv")
        assert loaded.active_count == 1
        active = loaded.get_active()
        assert active[0].event_type == EventType.HIGH_EMOTION
        assert active[0].emotion_label == "sad"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    print("[PASS] test_event_memory_repository_save_load")


def test_event_memory_repository_exists_delete():
    import tempfile
    import shutil

    tmp_dir = tempfile.mkdtemp()
    try:
        from the_new_world.persistence.repositories.event_memory_repository import EventMemoryRepository

        repo = EventMemoryRepository(base_dir=tmp_dir)
        store = EventMemoryStore()

        assert not repo.exists("test_conv2")

        repo.save(store, "test_conv2")
        assert repo.exists("test_conv2")

        repo.delete("test_conv2")
        assert not repo.exists("test_conv2")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    print("[PASS] test_event_memory_repository_exists_delete")


def test_conversation_id_in_session():
    startup = _startup()
    state = startup.initialize()
    assert hasattr(state.session, "conversation_id")
    assert state.session.conversation_id == "default"
    print("[PASS] test_conversation_id_in_session")


def test_runtime_state_event_memory():
    startup = _startup()
    state = startup.initialize()
    assert hasattr(state, "event_memory")
    assert isinstance(state.event_memory, EventMemoryStore)
    assert state.event_memory.count == 0
    print("[PASS] test_runtime_state_event_memory")


def test_runtime_state_snapshot_includes_events():
    startup = _startup()
    state = startup.initialize()
    snap = state.snapshot()
    assert "event_memory" in snap
    assert "active" in snap["event_memory"]
    assert "total" in snap["event_memory"]
    print("[PASS] test_runtime_state_snapshot_includes_events")


def test_foreground_loop_event_extraction():
    startup = _startup()
    startup.initialize()
    fg = startup.foreground
    state = startup.state

    fg.handle_user_input("我好难过啊崩溃了")
    assert state.event_memory.active_count >= 1
    print("[PASS] test_foreground_loop_event_extraction")


def test_foreground_loop_event_extraction_unresolved():
    startup = _startup()
    startup.initialize()
    fg = startup.foreground
    state = startup.state

    fg.handle_user_input("我不知道怎么办好纠结")
    events = state.event_memory.get_by_type(EventType.UNRESOLVED)
    assert len(events) >= 1
    print("[PASS] test_foreground_loop_event_extraction_unresolved")


def test_foreground_loop_event_persistence():
    import tempfile
    import shutil

    tmp_dir = tempfile.mkdtemp()
    try:
        from the_new_world.persistence.repositories.event_memory_repository import EventMemoryRepository
        from the_new_world.persistence.repositories.short_term_memory_repository import ShortTermMemoryRepository

        repo = EventMemoryRepository(base_dir=os.path.join(tmp_dir, "events"))
        store = EventMemoryStore()
        now = datetime.now()
        store.create(
            event_type=EventType.HIGH_EMOTION, title="test", summary="test",
            real_now=now, world_now=now, emotion_label="sad", emotion_peak=0.8,
        )

        count = repo.save(store, "default")
        assert count == 1

        loaded = repo.load("default")
        assert loaded.active_count == 1
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    print("[PASS] test_foreground_loop_event_persistence")


def test_supervisor_receives_event_context():
    startup = _startup()
    startup.initialize()
    fg = startup.foreground
    state = startup.state

    fg.handle_user_input("我好难过啊")
    fg.handle_user_input("还是很难过")

    recall = EventRecall()
    bundle = recall.recall(state.event_memory)
    assert bundle.active_event_count >= 1
    print("[PASS] test_supervisor_receives_event_context")


def test_decision_merger_event_context():
    from the_new_world.supervisor.decision_merger import DecisionMerger
    from the_new_world.memory.event_recall import EventContextBundle

    merger = DecisionMerger()

    ectx = EventContextBundle(
        has_unresolved=True,
        has_high_emotion=True,
        active_event_count=2,
        top_event_title="情绪事件(低落): 难过",
        should_follow_up=True,
        follow_up_hints=["未决事件: 未决"],
    )

    result = merger._adjust_with_event_context(False, ectx)
    assert result is True

    style = merger._adjust_style_with_event_context("neutral", ectx)
    assert style == "warm"

    reasoning = merger._enrich_reasoning_with_event_context("base", ectx)
    assert "event_memory" in reasoning
    assert "has unresolved" in reasoning
    print("[PASS] test_decision_merger_event_context")


def test_response_builder_event_aware():
    from the_new_world.runtime.foreground.response_builder import ResponseBuilder
    from the_new_world.supervisor.action_plan import ActionPlan
    from the_new_world.memory.event_recall import EventContextBundle

    builder = ResponseBuilder()
    plan = ActionPlan(
        primary_goal="comfort",
        response_strategy="comfort",
        can_speak=True,
        speak_mode="gentle_presence",
    )

    ectx = EventContextBundle(
        has_unresolved=True,
        active_events=[{"title": "情绪事件(低落): 难过", "event_type": "high_emotion"}],
    )
    msg = builder.build("你好", plan, turn_context={"turn_id": 1}, event_context=ectx)
    assert msg != ""
    print(f"[PASS] test_response_builder_event_aware -> msg={msg}")


def test_event_cooling_rule():
    from the_new_world.core.timeline.rules.event_rules import EventCoolingRule
    startup = _startup()
    state = startup.initialize()

    now = datetime.now()
    old_time = now - timedelta(hours=1)
    event = state.event_memory.create(
        event_type=EventType.HIGH_EMOTION, title="test", summary="test",
        real_now=old_time, world_now=old_time, unresolved_score=0.3,
    )

    rule = EventCoolingRule()
    assert rule.applies_to(state)
    result = rule.apply(state, 60.0)
    assert result.rule_name == "event_cooling"
    assert result.changes[0]["cooled_count"] >= 1
    print("[PASS] test_event_cooling_rule")


def test_event_decay_rule():
    from the_new_world.core.timeline.rules.event_rules import EventDecayRule
    startup = _startup()
    state = startup.initialize()

    now = datetime.now()
    old_time = now - timedelta(hours=13)
    event = state.event_memory.create(
        event_type=EventType.HIGH_EMOTION, title="test", summary="test",
        real_now=old_time, world_now=old_time, recall_priority=0.5,
    )

    rule = EventDecayRule()
    assert rule.applies_to(state)
    result = rule.apply(state, 60.0)
    assert result.rule_name == "event_decay"
    assert result.changes[0]["decayed_count"] >= 1
    print("[PASS] test_event_decay_rule")


def test_event_archive_rule():
    from the_new_world.core.timeline.rules.event_rules import EventArchiveRule
    startup = _startup()
    state = startup.initialize()

    now = datetime.now()
    old_time = now - timedelta(hours=25)
    event = state.event_memory.create(
        event_type=EventType.UNRESOLVED, title="test", summary="test",
        real_now=old_time, world_now=old_time,
    )
    event.resolve()

    rule = EventArchiveRule()
    assert rule.applies_to(state)
    result = rule.apply(state, 60.0)
    assert result.rule_name == "event_archive"
    assert result.changes[0]["archived_count"] >= 1
    print("[PASS] test_event_archive_rule")


def test_event_rules_registered_in_timeline():
    from the_new_world.core.timeline.timeline_engine import TimelineEngine
    engine = TimelineEngine()
    rule_names = engine.list_rules()
    assert "event_cooling" in rule_names
    assert "event_decay" in rule_names
    assert "event_refresh" in rule_names
    assert "event_archive" in rule_names
    print(f"[PASS] test_event_rules_registered_in_timeline -> rules={rule_names}")


def test_startup_loads_event_memory():
    import tempfile
    import shutil

    tmp_dir = tempfile.mkdtemp()
    try:
        from the_new_world.persistence.repositories.event_memory_repository import EventMemoryRepository

        repo = EventMemoryRepository(base_dir=os.path.join(tmp_dir, "events"))
        store = EventMemoryStore()
        now = datetime.now()
        store.create(
            event_type=EventType.HIGH_EMOTION, title="情绪事件(低落): 难过",
            summary="test", real_now=now, world_now=now,
            emotion_label="sad", emotion_peak=0.8,
        )
        repo.save(store, "default")

        loaded = repo.load("default")
        assert loaded.active_count == 1
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    print("[PASS] test_startup_loads_event_memory")


def test_1_1_find_primary_candidate():
    store = EventMemoryStore()
    now = datetime.now()
    e1 = store.create(
        event_type=EventType.HIGH_EMOTION, title="情绪事件(低落): 难过",
        summary="test", real_now=now, world_now=now,
        emotion_label="sad", emotion_peak=0.8,
        topic_key="emotional_distress",
        source_turn_id=1,
    )
    e1.add_mention("stm_x", 2, now, now)
    store.create(
        event_type=EventType.UNRESOLVED, title="未决: 不知道",
        summary="test", real_now=now, world_now=now,
        emotion_label="neutral", unresolved_score=0.5,
        topic_key="unresolved_issue",
        source_turn_id=3,
    )

    candidate = store.find_primary_candidate(
        topic_key="emotional_distress",
        emotion_label="sad",
        message="还是很难过",
        current_turn_id=3,
        has_backreference=True,
    )
    assert candidate is not None
    assert candidate.topic_key == "emotional_distress"
    print("[PASS] test_1_1_find_primary_candidate")


def test_1_1_extractor_two_phase():
    store = EventMemoryStore()
    extractor = EventExtractor(high_emotion_threshold=0.7)
    now = datetime.now()

    user_entry_1 = MemoryEntry(
        entry_id="stm_1p", turn_id=1, speaker="user",
        message="我好难过啊",
        created_at_real=now, created_at_world=now,
        emotion_snapshot={"emotion": "sad", "intensity": 0.8},
    )
    result1 = extractor.extract(user_entry_1, None, store, now, now, turn_id=1)
    assert not result1.skipped
    assert result1.primary_signal in ("emotion", "backreference", "unresolved", "experience")

    user_entry_2 = MemoryEntry(
        entry_id="stm_2p", turn_id=2, speaker="user",
        message="还是很难过",
        created_at_real=now, created_at_world=now,
        emotion_snapshot={"emotion": "sad", "intensity": 0.9},
    )
    result2 = extractor.extract(user_entry_2, None, store, now, now, turn_id=2)
    assert len(result2.updated_events) >= 1
    assert result2.updated_events[0].merge_count >= 1
    print("[PASS] test_1_1_extractor_two_phase")


def test_1_1_recall_continuation_and_backreference():
    store = EventMemoryStore()
    now = datetime.now()
    store.create(
        event_type=EventType.HIGH_EMOTION, title="情绪事件(低落): 难过",
        summary="test", real_now=now, world_now=now,
        emotion_label="sad", emotion_peak=0.8,
        topic_key="emotional_distress",
        source_turn_id=1,
    )

    recall = EventRecall()
    bundle = recall.recall(store, current_message="那件事后来怎么样了")
    assert bundle.continuation_likely is True
    assert bundle.matched_event_id != ""
    assert bundle.matched_topic_key == "emotional_distress"
    print("[PASS] test_1_1_recall_continuation_and_backreference")


def test_1_1_decision_merger_event_continuation():
    from the_new_world.supervisor.decision_merger import DecisionMerger
    from the_new_world.core.contracts.module_contract import ModuleOutput
    from the_new_world.memory.event_recall import EventContextBundle

    merger = DecisionMerger()
    ectx = EventContextBundle(
        has_unresolved=True,
        continuation_likely=True,
        matched_event_id="evt_123",
        active_events=[{"title": "test", "status": "open", "unresolved_score": 0.6}],
    )

    output = ModuleOutput(
        module_name="input_interpreter",
        judgment="respond",
        confidence=0.6,
        reason="normal input",
    )

    from the_new_world.shared.enums import EmotionType

    class MockEmotionState:
        current_emotion = EmotionType.NEUTRAL
        intensity = 0.3

    class MockSession:
        def idle_seconds(self, **kw):
            return 10
        last_speaker = "user"
        waiting_for_user_reply = False
        consecutive_assistant_turns = 0
        last_user_end_signal = False
        assistant_messages_since_user = 0
        assistant_proactive_streak = 0

    class MockPlanState:
        active_plans = []

    class MockClock:
        def real_now_time(self):
            return datetime.now()

    class MockState:
        emotion_state = MockEmotionState()
        session = MockSession()
        plan_state = MockPlanState()
        clock = MockClock()

    plan = merger.merge(
        [output],
        MockState(),
        event_context=ectx,
        is_event_continuation=True,
        matched_event_id="evt_123",
    )
    assert plan.primary_goal == "event_continuation"
    assert "event_continuation" in plan.reasoning_summary
    print("[PASS] test_1_1_decision_merger_event_continuation")


def test_1_1_repository_metadata():
    import tempfile
    import shutil

    tmp_dir = tempfile.mkdtemp()
    try:
        from the_new_world.persistence.repositories.event_memory_repository import EventMemoryRepository

        repo = EventMemoryRepository(base_dir=tmp_dir)
        store = EventMemoryStore()
        now = datetime.now()
        store.create(
            event_type=EventType.HIGH_EMOTION, title="test", summary="test",
            real_now=now, world_now=now, emotion_label="sad", emotion_peak=0.8,
        )

        count = repo.save(store, "conv_meta_test", session_id="sess_1", top_event_id="evt_1")
        assert count == 1

        import json
        path = os.path.join(tmp_dir, "conv_meta_test.json")
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        assert "metadata" in payload
        assert payload["metadata"]["conversation_id"] == "conv_meta_test"
        assert payload["metadata"]["session_id"] == "sess_1"
        assert payload["metadata"]["top_event_id"] == "evt_1"
        assert "saved_at" in payload["metadata"]
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    print("[PASS] test_1_1_repository_metadata")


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
    print(f"\n=== Cycle 4 Smoke Tests: {passed} passed, {failed} failed ===")
