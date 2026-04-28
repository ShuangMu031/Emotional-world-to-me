from datetime import datetime, timedelta

from the_new_world.shared.enums import (
    LongTermMemoryCategory,
    LongTermMemoryStatus,
    DigestWindowType,
    EventType,
    EventStatus,
    EmotionType,
)
from the_new_world.memory.long_term_memory_entry import LongTermMemoryEntry
from the_new_world.memory.long_term_memory_store import LongTermMemoryStore
from the_new_world.memory.digest_bundle import DigestBundle
from the_new_world.memory.relationship_snapshot import RelationshipSnapshot
from the_new_world.memory.profile_snapshot import ProfileSnapshot
from the_new_world.memory.long_term_extractor import LongTermExtractor
from the_new_world.memory.digest_generator import DigestGenerator
from the_new_world.memory.relationship_tracker import RelationshipTracker
from the_new_world.memory.profile_builder import ProfileBuilder
from the_new_world.memory.profile_recall import ProfileRecall
from the_new_world.memory.digest_recall import DigestRecall
from the_new_world.memory.event_memory_store import EventMemoryStore
from the_new_world.memory.event_memory_entry import EventMemoryEntry
from the_new_world.core.state.profile_state import ProfileState
from the_new_world.core.state.runtime_state import RuntimeState, create_empty_runtime
from the_new_world.core.timeline.timeline_engine import TimelineEngine
from the_new_world.persistence.repositories.long_term_memory_repository import LongTermMemoryRepository
from the_new_world.persistence.repositories.digest_repository import DigestRepository
from the_new_world.persistence.repositories.profile_repository import ProfileRepository
from the_new_world.runtime.startup.startup_context_builder import StartupContextBuilder


def test_long_term_memory_entry():
    entry = LongTermMemoryEntry(
        memory_id="ltm_test1",
        category=LongTermMemoryCategory.PREFERENCE,
        key="pref:coffee",
        value="偏好表达: 喜欢喝咖啡",
        confidence=0.5,
        stability=0.5,
        importance=0.6,
    )
    assert entry.status == LongTermMemoryStatus.TENTATIVE
    assert entry.confirm_count == 0

    entry.confirm(real_now=datetime.now())
    assert entry.confirm_count == 1
    assert entry.confidence > 0.5

    for _ in range(3):
        entry.confirm(real_now=datetime.now())
    assert entry.status == LongTermMemoryStatus.ACTIVE
    assert entry.confirm_count == 4

    entry.contradict(real_now=datetime.now())
    assert entry.contradict_count == 1
    assert entry.confidence < 0.9

    d = entry.to_dict()
    assert d["memory_id"] == "ltm_test1"
    assert d["category"] == "preference"


def test_long_term_memory_store():
    store = LongTermMemoryStore()
    now = datetime.now()

    e1 = store.create(
        category=LongTermMemoryCategory.PREFERENCE,
        key="pref:coffee",
        value="喜欢咖啡",
        real_now=now,
        confidence=0.6,
    )
    assert store.count == 1
    assert store.active_count == 1

    e2 = store.create(
        category=LongTermMemoryCategory.STYLE,
        key="style:direct",
        value="风格倾向: 直接",
        real_now=now,
    )
    assert store.count == 2

    found = store.get_by_key("pref:coffee")
    assert found is not None
    assert found.memory_id == e1.memory_id

    prefs = store.get_by_category(LongTermMemoryCategory.PREFERENCE)
    assert len(prefs) == 1

    top = store.get_top_scored(2)
    assert len(top) == 2

    store.archive_low_confidence(min_confidence=0.01)


def test_digest_bundle():
    now = datetime.now()
    bundle = DigestBundle(
        digest_id="dig_test1",
        window_type=DigestWindowType.THREE_DAY,
        start_time=now - timedelta(days=3),
        end_time=now,
        main_topics=["工作", "学习"],
        summary_short="近期主要话题: 工作、学习",
        generated_at=now,
    )
    assert not bundle.is_expired(now)
    d = bundle.to_dict()
    assert d["window_type"] == "3d"


def test_relationship_snapshot():
    rs = RelationshipSnapshot()
    assert rs.familiarity == 0.3
    assert rs.relationship_stage == "stranger"

    rs.record_interaction(is_positive=True, real_now=datetime.now())
    assert rs.total_interactions == 1
    assert rs.positive_interactions == 1

    rs.familiarity = 0.5
    rs.total_interactions = 6
    rs._update_stage()
    assert rs.relationship_stage == "familiar"

    rs.update_from_digest({"relationship_trend": "warming", "interaction_density": 0.5})
    assert rs.warmth > 0.5


def test_profile_snapshot():
    ps = ProfileSnapshot(profile_id="prof_test1")
    ps.update_communication_pref("style", "gentle")
    ps.update_emotion_baseline("happy", 0.6)
    ps.update_topic_distribution("work", 0.4)

    assert ps.preferred_style() == "gentle"
    assert ps.dominant_emotion() == "happy"
    assert ps.top_topics(1) == ["work"]


def test_long_term_extractor():
    store = LongTermMemoryStore()
    extractor = LongTermExtractor(store)
    event_store = EventMemoryStore()
    now = datetime.now()

    event_store.create(
        event_type=EventType.REPEATED_MENTION,
        title="咖啡偏好",
        summary="用户反复提到喜欢喝咖啡",
        real_now=now,
        world_now=now,
        last_user_message="我喜欢喝咖啡，每天都要来一杯",
        topic_key="coffee",
    )
    event = event_store.find_by_topic_key("coffee")
    if event:
        event.mention_count = 4

    new_entries = extractor.extract_from_events(event_store, real_now=now)
    assert len(new_entries) > 0
    assert store.active_count > 0


def test_digest_generator():
    event_store = EventMemoryStore()
    now = datetime.now()

    event_store.create(
        event_type=EventType.HIGH_EMOTION,
        title="工作压力",
        summary="用户对工作感到焦虑",
        real_now=now - timedelta(days=1),
        world_now=now - timedelta(days=1),
        emotion_label="anxious",
        emotion_peak=0.8,
        importance=0.7,
    )

    gen = DigestGenerator()
    bundle = gen.generate(
        event_store=event_store,
        window_type=DigestWindowType.THREE_DAY,
        real_now=now,
    )
    assert bundle.digest_id.startswith("dig_")
    assert bundle.summary_short != ""
    assert bundle.relationship_trend in ("warming", "cooling", "volatile", "stable")


def test_relationship_tracker():
    tracker = RelationshipTracker()
    tracker.update_from_interaction(
        user_message="你好",
        emotion_label="happy",
        intensity=0.5,
        real_now=datetime.now(),
    )
    assert tracker.snapshot.total_interactions == 1
    assert tracker.snapshot.familiarity > 0.3

    distance = tracker.assess_distance()
    assert distance in ("close", "moderate", "cautious")


def test_profile_builder():
    ltm_store = LongTermMemoryStore()
    now = datetime.now()
    ltm_store.create(
        category=LongTermMemoryCategory.STYLE,
        key="style:gentle",
        value="风格倾向: 温柔",
        real_now=now,
        confidence=0.8,
    )
    ltm_store.create(
        category=LongTermMemoryCategory.PREFERENCE,
        key="pref:coffee",
        value="喜欢咖啡",
        real_now=now,
        confidence=0.7,
    )

    builder = ProfileBuilder()
    snapshot = builder.build(ltm_store, real_now=now)
    assert snapshot.profile_id != ""
    assert snapshot.communication_preferences.get("style") == "温柔"
    assert snapshot.version == 2


def test_profile_recall():
    ltm_store = LongTermMemoryStore()
    now = datetime.now()
    ltm_store.create(
        category=LongTermMemoryCategory.PREFERENCE,
        key="pref:music",
        value="喜欢听音乐",
        real_now=now,
        confidence=0.8,
    )

    recall = ProfileRecall(ltm_store)
    prefs = recall.recall_preferences()
    assert len(prefs) >= 1

    context = recall.build_context_summary()
    assert "preference" in context


def test_digest_recall():
    gen = DigestGenerator()
    event_store = EventMemoryStore()
    now = datetime.now()

    event_store.create(
        event_type=EventType.HIGH_EMOTION,
        title="测试事件",
        summary="测试摘要",
        real_now=now - timedelta(hours=1),
        world_now=now - timedelta(hours=1),
    )

    gen.generate(event_store=event_store, window_type=DigestWindowType.THREE_DAY, real_now=now)

    recall = DigestRecall(gen.get_all())
    latest = recall.get_latest()
    assert latest is not None
    assert recall.recall_relationship_trend() in ("warming", "cooling", "volatile", "stable")


def test_profile_state():
    ps = ProfileState()
    assert ps.dominant_emotion == "neutral"
    assert ps.preferred_style == "balanced"

    ltm_store = LongTermMemoryStore()
    now = datetime.now()
    ltm_store.create(
        category=LongTermMemoryCategory.PREFERENCE,
        key="pref:test",
        value="测试偏好",
        real_now=now,
    )
    ps.update_from_ltm_store(ltm_store)
    assert ps.active_ltm_count == 1


def test_runtime_state_has_long_term():
    state = create_empty_runtime()
    assert hasattr(state, "long_term_memory")
    assert hasattr(state, "digest_generator")
    assert hasattr(state, "relationship_tracker")
    assert hasattr(state, "profile_builder")
    assert hasattr(state, "profile_state")

    snap = state.snapshot()
    assert "long_term_memory" in snap
    assert "profile" in snap


def test_timeline_has_long_term_rules():
    engine = TimelineEngine()
    rules = engine.list_rules()
    assert "ltm_cooling" in rules
    assert "ltm_archive" in rules
    assert "ltm_refresh" in rules
    assert "digest_generation" in rules
    assert "digest_cleanup" in rules


def test_ltm_repository():
    repo = LongTermMemoryRepository(base_dir=".data/test_ltm")
    store = LongTermMemoryStore()
    now = datetime.now()
    store.create(
        category=LongTermMemoryCategory.PREFERENCE,
        key="pref:test_repo",
        value="测试持久化",
        real_now=now,
    )

    count = repo.save(store, profile_id="test_profile")
    assert count == 1

    loaded = repo.load(profile_id="test_profile")
    assert loaded.count == 1
    assert loaded.get_by_key("pref:test_repo") is not None

    repo.delete(profile_id="test_profile")
    assert not repo.exists(profile_id="test_profile")


def test_digest_repository():
    repo = DigestRepository(base_dir=".data/test_digest")
    gen = DigestGenerator()
    event_store = EventMemoryStore()
    now = datetime.now()

    bundle = gen.generate(
        event_store=event_store,
        window_type=DigestWindowType.THREE_DAY,
        real_now=now,
    )

    bundles = gen.get_all()
    count = repo.save(bundles, profile_id="test_digest")
    assert count >= 1

    loaded = repo.load(profile_id="test_digest")
    assert len(loaded) >= 1

    repo.delete(profile_id="test_digest")


def test_profile_repository():
    repo = ProfileRepository(base_dir=".data/test_profile_repo")
    snapshot = ProfileSnapshot(profile_id="prof_repo_test")
    snapshot.update_communication_pref("style", "direct")

    repo.save(snapshot, profile_id="test_prof")
    loaded = repo.load(profile_id="test_prof")
    assert loaded is not None
    assert loaded.profile_id == "prof_repo_test"

    repo.delete(profile_id="test_prof")


def test_startup_context_builder():
    state = create_empty_runtime()
    now = datetime.now()

    state.event_memory.create(
        event_type=EventType.HIGH_EMOTION,
        title="测试事件",
        summary="测试摘要",
        real_now=now,
        world_now=now,
    )

    state.long_term_memory.create(
        category=LongTermMemoryCategory.PREFERENCE,
        key="pref:test",
        value="测试偏好",
        real_now=now,
    )

    builder = StartupContextBuilder()
    context = builder.build(state)
    assert "digest_summary" in context
    assert "profile_hint" in context
    assert "ltm_context" in context
    assert "relationship" in context

    greeting = builder.build_greeting_context(state)
    assert "style" in greeting
    assert "tone" in greeting


def test_decision_merger_profile_aware():
    from the_new_world.supervisor.decision_merger import DecisionMerger
    from the_new_world.supervisor.action_plan import ActionPlan
    from the_new_world.core.contracts.module_contract import ModuleOutput

    state = create_empty_runtime()
    state.profile_state.preferred_style = "gentle_supportive"
    state.profile_state.relationship_stage = "stranger"
    state.profile_state.risk_flags = ["low_trust"]

    merger = DecisionMerger()
    outputs = [ModuleOutput(
        module_name="input_interpreter",
        judgment="respond",
        confidence=0.7,
        reason="test",
    )]

    plan = merger.merge(outputs, state)
    assert "profile_risk" in plan.reasoning_summary
