from typing import Any

from the_new_world.core.timeline.rules.base_rule import BaseRule
from the_new_world.core.contracts.rule_contract import RuleOutput
from the_new_world.core.state.runtime_state import RuntimeState
from the_new_world.shared.enums import WorldEventStatus


WORLD_EVENT_COOL_DELTA = 0.08
WORLD_EVENT_EXPIRE_THRESHOLD = 0.1


class WorldEventCoolRule(BaseRule):
    def name(self) -> str:
        return "world_event_cool"

    def applies_to(self, state: Any) -> bool:
        return isinstance(state, RuntimeState) and state.world_event_store.active_count > 0

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        cooled_count = state.world_event_store.cool_all(delta=WORLD_EVENT_COOL_DELTA)

        expired_count = 0
        for event in state.world_event_store.all_events:
            if event.is_active() and event.importance < WORLD_EVENT_EXPIRE_THRESHOLD:
                event.expire()
                expired_count += 1

        return RuleOutput(
            rule_name=self.name(),
            target="world_event_store",
            changes=[{
                "field": "world_event.cool",
                "cooled_count": cooled_count,
                "expired_count": expired_count,
            }],
        )

    def priority(self) -> int:
        return 38

    def category(self) -> str:
        return "lifecycle"


class WorldEventArchiveRule(BaseRule):
    def name(self) -> str:
        return "world_event_archive"

    def applies_to(self, state: Any) -> bool:
        if not isinstance(state, RuntimeState):
            return False
        expired = [e for e in state.world_event_store.all_events if e.status == WorldEventStatus.EXPIRED]
        return len(expired) > 0

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        archived_count = 0
        for event in state.world_event_store.all_events:
            if event.status == WorldEventStatus.EXPIRED:
                event.archive()
                archived_count += 1

        return RuleOutput(
            rule_name=self.name(),
            target="world_event_store",
            changes=[{
                "field": "world_event.archive",
                "archived_count": archived_count,
            }],
        )

    def priority(self) -> int:
        return 36

    def category(self) -> str:
        return "lifecycle"
