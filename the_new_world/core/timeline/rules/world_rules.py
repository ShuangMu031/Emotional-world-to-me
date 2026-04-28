from typing import Any

from the_new_world.core.timeline.rules.base_rule import BaseRule
from the_new_world.core.contracts.rule_contract import RuleOutput
from the_new_world.core.state.runtime_state import RuntimeState


class WorldTickRule(BaseRule):
    def name(self) -> str:
        return "world_tick"

    def applies_to(self, state: Any) -> bool:
        return isinstance(state, RuntimeState)

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        old_time = state.world_state.last_world_update_at.isoformat()
        state.world_state.mark_world_updated(world_now=state.clock.world_now_time())
        new_time = state.world_state.last_world_update_at.isoformat()

        return RuleOutput(
            rule_name=self.name(),
            target="world_state",
            changes=[{
                "field": "world_state.last_world_update_at",
                "before": old_time,
                "after": new_time,
            }],
        )

    def priority(self) -> int:
        return 40

    def category(self) -> str:
        return "world"
