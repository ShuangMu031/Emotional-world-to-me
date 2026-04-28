import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from the_new_world.core.state.runtime_state import RuntimeState, create_empty_runtime
from the_new_world.world.world_runtime_state import WorldRuntimeState
from the_new_world.world.place_state import PlaceState, DEFAULT_PLACES
from the_new_world.world.ambient_state import AmbientState
from the_new_world.world.npc_registry import NpcRegistry
from the_new_world.world.npc_runtime_state import NpcRuntimeState, DEFAULT_NPCS
from the_new_world.world.world_event_entry import WorldEventEntry
from the_new_world.world.world_event_store import WorldEventStore
from the_new_world.world.world_event_generator import WorldEventGenerator
from the_new_world.world.world_event_recall import WorldEventRecall
from the_new_world.world.world_snapshot_builder import WorldSnapshotBuilder
from the_new_world.world.world_event_bridge import WorldEventBridge
from the_new_world.shared.enums import (
    TimeOfDay, WorldEventType, WorldEventStatus, NpcActivity,
    EventType, EventStatus,
)
from the_new_world.memory.event_memory_store import EventMemoryStore
from the_new_world.supervisor.action_plan import ActionPlan
from the_new_world.supervisor.decision_merger import DecisionMerger
from the_new_world.core.contracts.module_contract import ModuleOutput
from the_new_world.runtime.foreground.response_builder import ResponseBuilder


def test_world_runtime_state():
    wrs = WorldRuntimeState()
    assert wrs.time_of_day == TimeOfDay.MORNING
    assert wrs.day_index == 1
    assert wrs.weather == "clear"
    wrs.advance_time(TimeOfDay.AFTERNOON)
    assert wrs.time_of_day == TimeOfDay.AFTERNOON
    print("[PASS] test_world_runtime_state")


def test_world_runtime_state_cycle():
    wrs = WorldRuntimeState()
    wrs.advance_time(TimeOfDay.AFTERNOON)
    wrs.advance_time(TimeOfDay.EVENING)
    wrs.advance_time(TimeOfDay.NIGHT)
    assert wrs.time_of_day == TimeOfDay.NIGHT
    wrs.advance_time(TimeOfDay.MORNING)
    assert wrs.day_index == 2
    print("[PASS] test_world_runtime_state_cycle")


def test_place_state_defaults():
    places = DEFAULT_PLACES
    assert len(places) > 0
    ids = [p.place_id for p in places]
    assert "home" in ids
    assert "cafe" in ids
    print("[PASS] test_place_state_defaults")


def test_place_state_custom():
    p = PlaceState(place_id="library", display_name="图书馆")
    assert p.place_id == "library"
    assert p.display_name == "图书馆"
    print("[PASS] test_place_state_custom")


def test_ambient_state():
    ambient = AmbientState()
    assert ambient.ambient_mood == "calm"
    ambient.update_mood("warm")
    assert ambient.ambient_mood == "warm"
    ambient.update_energy(0.7)
    assert ambient.energy_level == 0.7
    print("[PASS] test_ambient_state")


def test_npc_registry():
    reg = NpcRegistry()
    reg.initialize_defaults()
    assert reg.count == len(DEFAULT_NPCS)
    npc = reg.get("npc_ling")
    assert npc is not None
    assert npc.name == "小灵"
    print("[PASS] test_npc_registry")


def test_npc_activity_change():
    reg = NpcRegistry()
    reg.initialize_defaults()
    npc = reg.get("npc_ling")
    npc.set_activity(NpcActivity.WORKING, datetime.now())
    assert npc.current_activity == NpcActivity.WORKING
    npc.set_place("cafe", datetime.now())
    assert npc.current_place_id == "cafe"
    print("[PASS] test_npc_activity_change")


def test_npc_by_place():
    reg = NpcRegistry()
    reg.initialize_defaults()
    cafe_npcs = reg.get_by_place("cafe")
    assert len(cafe_npcs) >= 1
    print("[PASS] test_npc_by_place")


def test_world_event_store():
    store = WorldEventStore()
    entry = store.create(
        event_type=WorldEventType.TIME_CHANGE,
        title="夜幕降临",
        summary="天色渐暗，夜幕降临",
        world_now=datetime.now(),
        place_id="home",
        importance=0.6,
        user_relevance=0.7,
    )
    assert entry.world_event_id.startswith("wev_")
    assert entry.event_type == WorldEventType.TIME_CHANGE
    assert store.count == 1
    assert store.active_count == 1
    print("[PASS] test_world_event_store")


def test_world_event_entry_lifecycle():
    entry = WorldEventEntry(
        world_event_id="wev_test",
        event_type=WorldEventType.WEATHER_CHANGE,
        title="下雨了",
        summary="突然下起了雨",
        importance=0.7,
        user_relevance=0.8,
    )
    assert entry.is_active()
    entry.cool_down(0.3)
    assert abs(entry.importance - 0.4) < 0.01
    entry.cool_down(0.3)
    assert abs(entry.importance - 0.1) < 0.01
    assert entry.status == WorldEventStatus.COOLING
    entry.refresh(0.3)
    assert abs(entry.importance - 0.4) < 0.01
    entry.refresh(0.3)
    assert abs(entry.importance - 0.7) < 0.01
    assert entry.status == WorldEventStatus.ACTIVE
    entry.expire()
    assert not entry.is_active()
    print("[PASS] test_world_event_entry_lifecycle")


def test_world_event_recall():
    store = WorldEventStore()
    store.create(
        event_type=WorldEventType.TIME_CHANGE,
        title="黄昏",
        summary="日落时分",
        world_now=datetime.now(),
        place_id="home",
        importance=0.5,
        user_relevance=0.8,
    )
    store.create(
        event_type=WorldEventType.PLACE_AMBIENT_CHANGE,
        title="氛围变化",
        summary="咖啡馆变得安静",
        world_now=datetime.now(),
        place_id="cafe",
        importance=0.4,
        user_relevance=0.3,
    )
    recall = WorldEventRecall(store)
    recent = recall.recall_recent(2)
    assert len(recent) >= 1
    context = recall.recall_for_context("home", 3)
    assert len(context) >= 1
    summary = recall.build_context_summary("home", 3)
    assert "黄昏" in summary
    print("[PASS] test_world_event_recall")


def test_world_snapshot_builder():
    wrs = WorldRuntimeState()
    reg = NpcRegistry()
    reg.initialize_defaults()
    store = WorldEventStore()
    store.create(
        event_type=WorldEventType.TIME_CHANGE,
        title="夜幕降临",
        summary="天色渐暗",
        world_now=datetime.now(),
        importance=0.6,
        user_relevance=0.7,
    )
    recall = WorldEventRecall(store)
    builder = WorldSnapshotBuilder(
        world_runtime=wrs,
        npc_registry=reg,
        event_recall=recall,
    )
    snapshot = builder.build()
    assert "time" in snapshot
    assert "npcs" in snapshot
    assert snapshot["time"]["time_of_day"] == wrs.time_of_day.value
    print("[PASS] test_world_snapshot_builder")


def test_world_snapshot_with_place():
    wrs = WorldRuntimeState()
    reg = NpcRegistry()
    reg.initialize_defaults()
    places = {p.place_id: p for p in DEFAULT_PLACES}
    store = WorldEventStore()
    recall = WorldEventRecall(store)
    builder = WorldSnapshotBuilder(
        world_runtime=wrs,
        npc_registry=reg,
        event_recall=recall,
    )
    snapshot = builder.build(place_registry=places)
    assert "place" in snapshot
    assert snapshot["place"]["id"] == wrs.current_place_id
    print("[PASS] test_world_snapshot_with_place")


def test_world_event_bridge():
    world_store = WorldEventStore()
    event_store = EventMemoryStore()
    world_store.create(
        event_type=WorldEventType.USER_EVENT_ECHO,
        title="用户情感回响",
        summary="用户的情绪影响了周围环境",
        world_now=datetime.now(),
        importance=0.8,
        user_relevance=0.9,
    )
    world_store.create(
        event_type=WorldEventType.TIME_CHANGE,
        title="时间流逝",
        summary="普通的时间变化",
        world_now=datetime.now(),
        importance=0.3,
        user_relevance=0.2,
    )
    bridge = WorldEventBridge(world_store, event_store)
    count = bridge.bridge()
    assert count == 1
    assert event_store.count == 1
    bridged = event_store.get_active()[0]
    assert bridged.event_type == EventType.WORLD_EVENT
    assert "世界" in bridged.title
    print("[PASS] test_world_event_bridge")


def test_world_event_bridge_no_duplicate():
    world_store = WorldEventStore()
    event_store = EventMemoryStore()
    world_store.create(
        event_type=WorldEventType.USER_EVENT_ECHO,
        title="回响事件",
        summary="测试",
        world_now=datetime.now(),
        importance=0.8,
        user_relevance=0.9,
    )
    bridge = WorldEventBridge(world_store, event_store)
    c1 = bridge.bridge()
    c2 = bridge.bridge()
    assert c1 == 1
    assert c2 == 0
    assert event_store.count == 1
    print("[PASS] test_world_event_bridge_no_duplicate")


def test_world_event_bridge_sync():
    world_store = WorldEventStore()
    event_store = EventMemoryStore()
    world_store.create(
        event_type=WorldEventType.USER_EVENT_ECHO,
        title="回响",
        summary="测试",
        world_now=datetime.now(),
        importance=0.8,
        user_relevance=0.9,
    )
    bridge = WorldEventBridge(world_store, event_store)
    bridge.bridge()
    assert bridge.bridged_count == 1
    world_store._events.clear()
    bridge.sync_bridged()
    assert bridge.bridged_count == 0
    print("[PASS] test_world_event_bridge_sync")


def test_decision_merger_with_world_context():
    merger = DecisionMerger()
    state = create_empty_runtime()
    outputs = [ModuleOutput(
        module_name="input_interpreter",
        input_summary="你好",
        judgment="casual_statement",
        confidence=0.6,
        reason="test",
        suggested_actions=[],
        avoid_actions=[],
        state_impacts={},
    )]
    plan = merger.merge(
        outputs, state,
        world_context={
            "time": {"time_of_day": "night", "weather": "rainy"},
            "ambient": {"mood": "melancholy"},
            "npcs": [{"name": "小灵", "is_nearby": True}],
            "recent_events": "夜幕降临",
        },
    )
    assert plan is not None
    assert "world" in plan.reasoning_summary or "night" in plan.reasoning_summary
    print("[PASS] test_decision_merger_with_world_context")


def test_response_builder_world_night():
    builder = ResponseBuilder()
    plan = ActionPlan(
        primary_goal="respond",
        response_strategy="respond",
        can_speak=True,
        speak_mode="normal",
    )
    msg = builder.build(
        "你好",
        plan,
        turn_context={"turn_id": 1},
        world_context={
            "time": {"time_of_day": "night", "weather": "clear"},
            "ambient": {"mood": "neutral"},
            "npcs": [],
        },
    )
    assert "晚" in msg or "夜" in msg
    print("[PASS] test_response_builder_world_night")


def test_response_builder_world_rain():
    builder = ResponseBuilder()
    plan = ActionPlan(
        primary_goal="respond",
        response_strategy="respond",
        can_speak=True,
        speak_mode="normal",
    )
    msg = builder.build(
        "今天怎么样",
        plan,
        turn_context={"turn_id": 2},
        world_context={
            "time": {"time_of_day": "afternoon", "weather": "rainy"},
            "ambient": {"mood": "neutral"},
            "npcs": [],
        },
    )
    assert "雨" in msg
    print("[PASS] test_response_builder_world_rain")


def test_response_builder_world_npc():
    builder = ResponseBuilder()
    plan = ActionPlan(
        primary_goal="respond",
        response_strategy="respond",
        can_speak=True,
        speak_mode="normal",
    )
    msg = builder.build(
        "你好",
        plan,
        turn_context={"turn_id": 3},
        world_context={
            "time": {"time_of_day": "morning", "weather": "clear"},
            "ambient": {"mood": "neutral"},
            "npcs": [{"name": "小灵", "is_nearby": True}],
        },
    )
    assert "小灵" in msg
    print("[PASS] test_response_builder_world_npc")


def test_response_builder_world_ambient():
    builder = ResponseBuilder()
    plan = ActionPlan(
        primary_goal="respond",
        response_strategy="respond",
        can_speak=True,
        speak_mode="normal",
    )
    msg = builder.build(
        "嗯",
        plan,
        turn_context={"turn_id": 4},
        world_context={
            "time": {"time_of_day": "afternoon", "weather": "clear"},
            "ambient": {"mood": "tense"},
            "npcs": [],
        },
    )
    assert "tense" in msg
    print("[PASS] test_response_builder_world_ambient")


def test_create_empty_runtime_cycle6():
    state = create_empty_runtime()
    assert state.world_runtime is not None
    assert state.place_registry is not None
    assert len(state.place_registry) > 0
    assert state.npc_registry is not None
    assert state.npc_registry.count > 0
    assert state.world_event_store is not None
    assert state.world_event_generator is not None
    assert state.world_event_recall is not None
    assert state.world_snapshot_builder is not None
    assert state.world_event_bridge is not None
    print("[PASS] test_create_empty_runtime_cycle6")


def test_runtime_snapshot_includes_world():
    state = create_empty_runtime()
    snap = state.snapshot()
    assert "world" in snap
    assert "world_runtime" in snap["world"]
    assert "world_events" in snap["world"]
    assert "npcs" in snap["world"]
    print("[PASS] test_runtime_snapshot_includes_world")


def test_world_event_generator():
    store = WorldEventStore()
    reg = NpcRegistry()
    reg.initialize_defaults()
    gen = WorldEventGenerator(event_store=store, npc_registry=reg)
    result = gen.check_time_change(TimeOfDay.MORNING, TimeOfDay.EVENING, datetime.now())
    assert result is not None or store.count == 0
    print("[PASS] test_world_event_generator")


def test_persistence_world_state():
    from the_new_world.persistence.repositories.world_state_repository import WorldStateRepository
    repo = WorldStateRepository()
    wrs = WorldRuntimeState()
    ambient = AmbientState()
    cid = "test_cycle6_persist"
    repo.save(wrs, ambient, cid)
    assert repo.exists(cid)
    data = repo.load(cid)
    assert data is not None
    repo.delete(cid)
    assert not repo.exists(cid)
    print("[PASS] test_persistence_world_state")


def test_persistence_npc():
    from the_new_world.persistence.repositories.npc_repository import NpcRepository
    repo = NpcRepository()
    reg = NpcRegistry()
    reg.initialize_defaults()
    cid = "test_cycle6_npc"
    repo.save(reg.get_all(), cid)
    assert repo.exists(cid)
    npcs = repo.load(cid)
    assert len(npcs) > 0
    repo.delete(cid)
    print("[PASS] test_persistence_npc")


def test_persistence_world_event():
    from the_new_world.persistence.repositories.world_event_repository import WorldEventRepository
    repo = WorldEventRepository()
    store = WorldEventStore()
    store.create(
        event_type=WorldEventType.TIME_CHANGE,
        title="测试事件",
        summary="持久化测试",
        world_now=datetime.now(),
        importance=0.5,
    )
    cid = "test_cycle6_wev"
    repo.save(store, cid)
    assert repo.exists(cid)
    loaded = repo.load(cid)
    assert loaded.count >= 1
    repo.delete(cid)
    print("[PASS] test_persistence_world_event")


def test_timeline_world_rules():
    from the_new_world.core.timeline.timeline_engine import TimelineEngine
    state = create_empty_runtime()
    engine = TimelineEngine()
    delta = timedelta(minutes=60)
    results = engine.tick(state, delta)
    assert isinstance(results, list)
    print("[PASS] test_timeline_world_rules")


if __name__ == "__main__":
    test_world_runtime_state()
    test_world_runtime_state_cycle()
    test_place_state_defaults()
    test_place_state_custom()
    test_ambient_state()
    test_npc_registry()
    test_npc_activity_change()
    test_npc_by_place()
    test_world_event_store()
    test_world_event_entry_lifecycle()
    test_world_event_recall()
    test_world_snapshot_builder()
    test_world_snapshot_with_place()
    test_world_event_bridge()
    test_world_event_bridge_no_duplicate()
    test_world_event_bridge_sync()
    test_decision_merger_with_world_context()
    test_response_builder_world_night()
    test_response_builder_world_rain()
    test_response_builder_world_npc()
    test_response_builder_world_ambient()
    test_create_empty_runtime_cycle6()
    test_runtime_snapshot_includes_world()
    test_world_event_generator()
    test_persistence_world_state()
    test_persistence_npc()
    test_persistence_world_event()
    test_timeline_world_rules()
    print("\n=== Cycle 6 All Tests Passed ===")
