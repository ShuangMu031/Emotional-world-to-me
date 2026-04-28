import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from datetime import timedelta
from the_new_world.core.clock.world_clock import WorldClock, TIME_SOURCE_RULE
from the_new_world.config.time_config import TimeConfig


def test_clock_init():
    clock = WorldClock()
    assert clock.real_now is not None
    assert clock.world_now is not None
    assert clock.startup_at is not None
    assert clock.logical.turn_id == 0
    assert clock.logical.tick_id == 0
    print("[PASS] test_clock_init")


def test_clock_advance():
    clock = WorldClock(_time_config=TimeConfig(world_time_multiplier=1.0))
    before = clock.world_now
    clock.advance(timedelta(seconds=10))
    after = clock.world_now
    assert after > before, f"world_now should advance: before={before}, after={after}"
    delta = (after - before).total_seconds()
    assert 9.9 < delta < 10.1, f"delta should be ~10s, got {delta}"
    print(f"[PASS] test_clock_advance: delta={delta:.2f}s")


def test_clock_advance_with_multiplier():
    clock = WorldClock(_time_config=TimeConfig(world_time_multiplier=2.0))
    before = clock.world_now
    clock.advance(timedelta(seconds=10))
    after = clock.world_now
    delta = (after - before).total_seconds()
    assert 19.9 < delta < 20.1, f"delta should be ~20s with 2x multiplier, got {delta}"
    print(f"[PASS] test_clock_advance_with_multiplier: delta={delta:.2f}s")


def test_clock_mark_user_event():
    clock = WorldClock()
    assert clock.last_user_event_at is None
    clock.mark_user_event()
    assert clock.last_user_event_at is not None
    assert clock.logical.turn_id == 1
    print("[PASS] test_clock_mark_user_event")


def test_clock_mark_background_tick():
    clock = WorldClock()
    assert clock.last_background_tick_at is None
    clock.mark_background_tick()
    assert clock.last_background_tick_at is not None
    assert clock.logical.tick_id == 1
    print("[PASS] test_clock_mark_background_tick")


def test_clock_delta_since_last_tick():
    import time
    clock = WorldClock()
    clock.mark_background_tick()
    time.sleep(0.05)
    delta = clock.delta_since_last_tick()
    assert delta.total_seconds() >= 0.04, f"delta should be >= 0.04s, got {delta.total_seconds()}"
    print(f"[PASS] test_clock_delta_since_last_tick: delta={delta.total_seconds():.4f}s")


def test_clock_idle_since_user():
    import time
    clock = WorldClock()
    clock.mark_user_event()
    time.sleep(0.05)
    idle = clock.idle_since_user()
    assert idle.total_seconds() >= 0.04, f"idle should be >= 0.04s, got {idle.total_seconds()}"
    print(f"[PASS] test_clock_idle_since_user: idle={idle.total_seconds():.4f}s")


def test_clock_snapshot():
    clock = WorldClock()
    snap = clock.snapshot()
    assert "real_now" in snap
    assert "world_now" in snap
    assert "turn_id" in snap
    assert "tick_id" in snap
    assert "startup_at" in snap
    print("[PASS] test_clock_snapshot")


def test_clock_now_returns_world_now():
    clock = WorldClock()
    assert clock.now() == clock.world_now
    print("[PASS] test_clock_now_returns_world_now")


def test_time_source_rule_exists():
    assert "world_now" in TIME_SOURCE_RULE
    assert "real_now" in TIME_SOURCE_RULE
    print("[PASS] test_time_source_rule_exists")


if __name__ == "__main__":
    test_clock_init()
    test_clock_advance()
    test_clock_advance_with_multiplier()
    test_clock_mark_user_event()
    test_clock_mark_background_tick()
    test_clock_delta_since_last_tick()
    test_clock_idle_since_user()
    test_clock_snapshot()
    test_clock_now_returns_world_now()
    test_time_source_rule_exists()
    print("\nAll test_clock tests passed!")
