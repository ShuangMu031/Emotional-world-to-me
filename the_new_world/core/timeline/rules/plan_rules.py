from typing import Any

from the_new_world.core.timeline.rules.base_rule import BaseRule
from the_new_world.core.contracts.rule_contract import RuleOutput
from the_new_world.core.state.runtime_state import RuntimeState


class PlanExpiryRule(BaseRule):
    def name(self) -> str:
        return "plan_expiry_check"

    def applies_to(self, state: Any) -> bool:
        return isinstance(state, RuntimeState) and len(state.plan_state.active_plans) > 0

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        before_count = len(state.plan_state.active_plans)
        expired = state.plan_state.check_expired_plans(world_now=state.clock.world_now_time())
        after_count = len(state.plan_state.active_plans)

        return RuleOutput(
            rule_name=self.name(),
            target="plan_state",
            changes=[{
                "field": "plan_state.active_count",
                "before": before_count,
                "after": after_count,
                "expired_count": len(expired),
            }],
        )

    def priority(self) -> int:
        return 50

    def category(self) -> str:
        return "lifecycle"
