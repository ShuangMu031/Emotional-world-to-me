from datetime import timedelta
from typing import Any

from the_new_world.core.timeline.rules.base_rule import BaseRule
from the_new_world.core.contracts.rule_contract import RuleOutput
from the_new_world.core.state.runtime_state import RuntimeState
from the_new_world.shared.enums import LongTermMemoryStatus


LTM_COOLING_THRESHOLD_SECONDS = 86400 * 7
LTM_ARCHIVE_THRESHOLD_SECONDS = 86400 * 30
LTM_LOW_CONFIDENCE_THRESHOLD = 0.2


class LongTermCoolingRule(BaseRule):
    def name(self) -> str:
        return "ltm_cooling"

    def applies_to(self, state: Any) -> bool:
        return isinstance(state, RuntimeState) and state.long_term_memory.active_count > 0

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        real_now = state.clock.real_now_time() if hasattr(state.clock, 'real_now_time') else None
        from datetime import datetime
        now = real_now or datetime.now()
        cooled_count = 0

        for entry in state.long_term_memory.get_active():
            if entry.decay_policy == "never":
                continue
            if entry.last_seen_real is None:
                continue
            elapsed = (now - entry.last_seen_real).total_seconds()
            if elapsed >= LTM_COOLING_THRESHOLD_SECONDS:
                entry.cool_down(delta=0.05)
                cooled_count += 1

        return RuleOutput(
            rule_name=self.name(),
            target="long_term_memory",
            changes=[{
                "field": "long_term_memory.cooling",
                "cooled_count": cooled_count,
            }],
        )

    def priority(self) -> int:
        return 22

    def category(self) -> str:
        return "lifecycle"


class LongTermArchiveRule(BaseRule):
    def name(self) -> str:
        return "ltm_archive"

    def applies_to(self, state: Any) -> bool:
        return isinstance(state, RuntimeState) and state.long_term_memory.active_count > 0

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        archived_count = state.long_term_memory.archive_low_confidence(
            min_confidence=LTM_LOW_CONFIDENCE_THRESHOLD
        )

        return RuleOutput(
            rule_name=self.name(),
            target="long_term_memory",
            changes=[{
                "field": "long_term_memory.archive",
                "archived_count": archived_count,
            }],
        )

    def priority(self) -> int:
        return 20

    def category(self) -> str:
        return "lifecycle"


class LongTermRefreshRule(BaseRule):
    def name(self) -> str:
        return "ltm_refresh"

    def applies_to(self, state: Any) -> bool:
        return isinstance(state, RuntimeState) and state.long_term_memory.active_count > 0

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        from the_new_world.shared.enums import LongTermMemoryStatus
        cooled = state.long_term_memory.get_by_status(LongTermMemoryStatus.COOLED)
        refreshed_count = 0

        for entry in cooled:
            if entry.confirm_count >= 2:
                entry.refresh(delta=0.15)
                refreshed_count += 1

        return RuleOutput(
            rule_name=self.name(),
            target="long_term_memory",
            changes=[{
                "field": "long_term_memory.refresh",
                "refreshed_count": refreshed_count,
            }],
        )

    def priority(self) -> int:
        return 21

    def category(self) -> str:
        return "interaction"
