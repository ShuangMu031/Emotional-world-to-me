from typing import Any

from the_new_world.core.timeline.rules.base_rule import BaseRule
from the_new_world.core.contracts.rule_contract import RuleOutput
from the_new_world.core.state.runtime_state import RuntimeState
from the_new_world.shared.enums import SessionStatus


class SessionIdleRule(BaseRule):
    def name(self) -> str:
        return "session_idle_update"

    def applies_to(self, state: Any) -> bool:
        return isinstance(state, RuntimeState)

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        changes = []
        idle_seconds = state.session.idle_seconds(real_now=state.clock.real_now_time())
        idle_threshold = state._time_config.session_idle_threshold_seconds

        if state.session.is_user_present and idle_seconds > idle_threshold:
            state.session.mark_idle()
            changes.append({
                "field": "session.status",
                "before": SessionStatus.ACTIVE.value,
                "after": SessionStatus.IDLE.value,
            })
            changes.append({
                "field": "session.is_user_present",
                "before": True,
                "after": False,
            })

        changes.append({
            "field": "session.idle_seconds",
            "before": max(0, idle_seconds - delta_seconds),
            "after": idle_seconds,
        })

        return RuleOutput(
            rule_name=self.name(),
            target="session",
            changes=changes,
        )

    def priority(self) -> int:
        return 10

    def category(self) -> str:
        return "lifecycle"
