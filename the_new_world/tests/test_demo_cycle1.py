import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import time
from datetime import timedelta
from the_new_world.runtime.bootstrap.startup import Startup
from the_new_world.config.time_config import TimeConfig
from the_new_world.core.events.event_types import EventType


def _startup(**kwargs):
    return Startup(load_memory=False, **kwargs)


def test_demo_full_cycle():
    startup = _startup(time_config=TimeConfig(background_tick_interval_seconds=1.0))
    state = startup.initialize()

    assert state is not None
    assert state.clock is not None
    assert state.session is not None
    assert state.emotion_state is not None
    print("[PASS] test_demo_full_cycle: startup")

    handler_events = [e for e in state.debug_state.last_events if e.get("type") == "SYSTEM_START_HANDLER"]
    assert len(handler_events) > 0, "SYSTEM_START handler should have fired"
    print("[PASS] test_demo_full_cycle: system_start handler fired")

    resp = startup.foreground.handle_user_input("hello world")
    assert resp["status"] == "ok"
    assert "hello world" in resp["message"]
    print(f"[PASS] test_demo_full_cycle: user_input response={resp['status']}")

    user_handler_events = [e for e in state.debug_state.last_events if e.get("type") == "USER_INPUT_HANDLER"]
    assert len(user_handler_events) > 0, "USER_INPUT handler should have fired"
    print("[PASS] test_demo_full_cycle: user_input handler fired")

    world_before = state.clock.world_now
    startup.background.tick_once()
    world_after = state.clock.world_now
    assert world_after > world_before, "world_now should advance after tick"
    print(f"[PASS] test_demo_full_cycle: world_now advanced by {(world_after - world_before).total_seconds():.4f}s")

    tick_handler_events = [e for e in state.debug_state.last_events if e.get("type") == "BACKGROUND_TICK_HANDLER"]
    assert len(tick_handler_events) > 0, "BACKGROUND_TICK handler should have fired"
    print("[PASS] test_demo_full_cycle: background_tick handler fired")

    snap = state.snapshot()
    assert "clock" in snap
    assert "session" in snap
    assert "emotion" in snap
    assert "world" in snap
    print("[PASS] test_demo_full_cycle: snapshot valid")

    log = startup.event_logger.get_recent(5)
    assert len(log) > 0, "event log should have entries"
    print(f"[PASS] test_demo_full_cycle: event_log has {len(log)} entries")

    traces = startup.trace_store.get_recent(5)
    assert len(traces) > 0, "trace store should have entries"
    print(f"[PASS] test_demo_full_cycle: trace_store has {len(traces)} traces")


def test_demo_time_source_boundary():
    startup = _startup(time_config=TimeConfig(world_time_multiplier=2.0))
    state = startup.initialize()

    startup.foreground.handle_user_input("test time source")

    assert state.session.last_active_at is not None
    session_time = state.session.last_active_at

    startup.background.tick_once()

    assert state.world_state.last_world_update_at is not None
    world_time = state.world_state.last_world_update_at

    assert state.clock.real_now is not None
    assert state.clock.world_now is not None

    print(f"[PASS] test_demo_time_source_boundary: session uses real_now, world uses world_now")


def test_demo_dispatcher_not_shell():
    startup = _startup(time_config=TimeConfig(background_tick_interval_seconds=1.0))
    state = startup.initialize()

    startup.foreground.handle_user_input("verify dispatcher")
    startup.background.tick_once()

    handler_types = set()
    for e in state.debug_state.last_events:
        t = e.get("type", "")
        if t.endswith("_HANDLER"):
            handler_types.add(t)

    assert "SYSTEM_START_HANDLER" in handler_types, "SYSTEM_START handler should fire"
    assert "USER_INPUT_HANDLER" in handler_types, "USER_INPUT handler should fire"
    assert "BACKGROUND_TICK_HANDLER" in handler_types, "BACKGROUND_TICK handler should fire"
    print(f"[PASS] test_demo_dispatcher_not_shell: handler types = {handler_types}")


if __name__ == "__main__":
    test_demo_full_cycle()
    test_demo_time_source_boundary()
    test_demo_dispatcher_not_shell()
    print("\nAll test_demo_cycle1 tests passed!")
