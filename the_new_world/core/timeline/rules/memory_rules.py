from typing import Any

from the_new_world.core.timeline.rules.base_rule import BaseRule
from the_new_world.core.contracts.rule_contract import RuleOutput
from the_new_world.core.state.runtime_state import RuntimeState


class ShortTermMemoryExpiryRule(BaseRule):
    def name(self) -> str:
        return "short_term_memory_expiry"

    def applies_to(self, state: Any) -> bool:
        return isinstance(state, RuntimeState) and state.short_term_memory.active_count > 0

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        world_now = state.clock.world_now_time()
        before_count = state.short_term_memory.active_count
        expired = state.short_term_memory.expire_entries(world_now)
        after_count = state.short_term_memory.active_count

        return RuleOutput(
            rule_name=self.name(),
            target="short_term_memory",
            changes=[{
                "field": "short_term_memory.active_count",
                "before": before_count,
                "after": after_count,
                "expired_count": len(expired),
            }],
        )

    def priority(self) -> int:
        return 30

    def category(self) -> str:
        return "lifecycle"


class FollowupEntryExtensionRule(BaseRule):
    def name(self) -> str:
        return "followup_entry_extension"

    def applies_to(self, state: Any) -> bool:
        if not isinstance(state, RuntimeState):
            return False
        entries_with_followup = state.short_term_memory.get_entries_with_followup()
        return len(entries_with_followup) > 0

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        from datetime import timedelta

        world_now = state.clock.world_now_time()
        extended = []
        entries = state.short_term_memory.get_entries_with_followup()

        for entry in entries:
            if entry.is_active and entry.expires_at_world and entry.expires_at_world < world_now + timedelta(minutes=5):
                entry.expires_at_world = entry.expires_at_world + timedelta(minutes=10)
                entry.boost_importance(0.2)
                extended.append(entry.entry_id)

        return RuleOutput(
            rule_name=self.name(),
            target="short_term_memory",
            changes=[{
                "field": "followup_entries_extended",
                "count": len(extended),
                "entry_ids": extended,
            }],
        )

    def priority(self) -> int:
        return 25

    def category(self) -> str:
        return "interaction"


class ActiveThreadBoostRule(BaseRule):
    def name(self) -> str:
        return "active_thread_boost"

    def applies_to(self, state: Any) -> bool:
        if not isinstance(state, RuntimeState):
            return False
        return state.short_term_memory.active_count > 0

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        recent = state.short_term_memory.get_recent(n=4)
        boosted = []
        current_emotion = state.emotion_state.current_emotion.value

        for entry in recent:
            if not entry.is_active:
                continue
            if entry.emotion_snapshot and entry.emotion_snapshot.get("emotion") == current_emotion:
                entry.boost_importance(0.1)
                boosted.append(entry.entry_id)
            if "has_followup" in entry.tags:
                entry.boost_importance(0.05)
                if entry.entry_id not in boosted:
                    boosted.append(entry.entry_id)

        return RuleOutput(
            rule_name=self.name(),
            target="short_term_memory",
            changes=[{
                "field": "active_thread_boost",
                "count": len(boosted),
                "entry_ids": boosted,
            }],
        )

    def priority(self) -> int:
        return 20

    def category(self) -> str:
        return "interaction"
