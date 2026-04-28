from datetime import timedelta
from typing import Any

from the_new_world.core.timeline.rules.base_rule import BaseRule
from the_new_world.core.contracts.rule_contract import RuleOutput
from the_new_world.core.state.runtime_state import RuntimeState
from the_new_world.shared.enums import EventStatus


COOLING_THRESHOLD_SECONDS = 1800
DECAY_THRESHOLD_SECONDS = 43200
ARCHIVE_THRESHOLD_SECONDS = 86400


class EventCoolingRule(BaseRule):
    def name(self) -> str:
        return "event_cooling"

    def applies_to(self, state: Any) -> bool:
        return isinstance(state, RuntimeState) and state.event_memory.active_count > 0

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        world_now = state.clock.world_now_time()
        before_open = len(state.event_memory.get_by_status(EventStatus.OPEN))
        cooled_count = 0

        for event in state.event_memory.get_by_status(EventStatus.OPEN):
            if event.last_seen_world is None:
                continue
            elapsed = (world_now - event.last_seen_world).total_seconds()
            if elapsed >= COOLING_THRESHOLD_SECONDS:
                event.cool_down(delta=0.05)
                cooled_count += 1

        after_open = len(state.event_memory.get_by_status(EventStatus.OPEN))

        return RuleOutput(
            rule_name=self.name(),
            target="event_memory",
            changes=[{
                "field": "event_memory.open_count",
                "before": before_open,
                "after": after_open,
                "cooled_count": cooled_count,
            }],
        )

    def priority(self) -> int:
        return 28

    def category(self) -> str:
        return "lifecycle"


class EventDecayRule(BaseRule):
    def name(self) -> str:
        return "event_decay"

    def applies_to(self, state: Any) -> bool:
        return isinstance(state, RuntimeState) and state.event_memory.active_count > 0

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        world_now = state.clock.world_now_time()
        decayed_count = 0

        for event in state.event_memory.get_active():
            if event.last_seen_world is None:
                continue
            elapsed = (world_now - event.last_seen_world).total_seconds()
            if elapsed >= DECAY_THRESHOLD_SECONDS:
                event.decay_priority(delta=0.02)
                decayed_count += 1

        return RuleOutput(
            rule_name=self.name(),
            target="event_memory",
            changes=[{
                "field": "event_memory.priority_decay",
                "decayed_count": decayed_count,
            }],
        )

    def priority(self) -> int:
        return 27

    def category(self) -> str:
        return "lifecycle"


class EventRefreshRule(BaseRule):
    def name(self) -> str:
        return "event_refresh"

    def applies_to(self, state: Any) -> bool:
        if not isinstance(state, RuntimeState):
            return False
        from the_new_world.shared.enums import EmotionType, EventType
        negative = {EmotionType.SAD, EmotionType.ANGRY, EmotionType.ANXIOUS}
        if state.emotion_state.current_emotion not in negative:
            return False
        high_emotion_events = state.event_memory.get_by_type(EventType.HIGH_EMOTION)
        return len(high_emotion_events) > 0

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        from the_new_world.shared.enums import EventType

        high_emotion_events = state.event_memory.get_by_type(EventType.HIGH_EMOTION)
        refreshed = []
        for event in high_emotion_events:
            if event.emotion_label == state.emotion_state.current_emotion.value:
                event.boost_priority(0.1)
                refreshed.append(event.event_id)

        return RuleOutput(
            rule_name=self.name(),
            target="event_memory",
            changes=[{
                "field": "event_memory.refresh",
                "refreshed_count": len(refreshed),
                "refreshed_ids": refreshed,
            }],
        )

    def priority(self) -> int:
        return 26

    def category(self) -> str:
        return "interaction"


class EventArchiveRule(BaseRule):
    def name(self) -> str:
        return "event_archive"

    def applies_to(self, state: Any) -> bool:
        if not isinstance(state, RuntimeState):
            return False
        from the_new_world.shared.enums import EventStatus
        resolved = state.event_memory.get_by_status(EventStatus.RESOLVED)
        return len(resolved) > 0

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        world_now = state.clock.world_now_time()
        archived_count = 0

        for event in state.event_memory.get_by_status(EventStatus.RESOLVED):
            if event.last_seen_world is None:
                event.archive()
                archived_count += 1
                continue
            elapsed = (world_now - event.last_seen_world).total_seconds()
            if elapsed >= ARCHIVE_THRESHOLD_SECONDS:
                event.archive()
                archived_count += 1

        return RuleOutput(
            rule_name=self.name(),
            target="event_memory",
            changes=[{
                "field": "event_memory.archive",
                "archived_count": archived_count,
            }],
        )

    def priority(self) -> int:
        return 24

    def category(self) -> str:
        return "lifecycle"
