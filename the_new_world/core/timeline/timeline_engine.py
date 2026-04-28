from datetime import timedelta
from typing import Dict, List

from the_new_world.core.state.runtime_state import RuntimeState
from the_new_world.core.timeline.rules.base_rule import BaseRule
from the_new_world.core.contracts.rule_contract import RuleOutput
from the_new_world.core.timeline.rules.session_rules import SessionIdleRule
from the_new_world.core.timeline.rules.emotion_rules import EmotionDecayRule
from the_new_world.core.timeline.rules.memory_rules import ShortTermMemoryExpiryRule, FollowupEntryExtensionRule, ActiveThreadBoostRule
from the_new_world.core.timeline.rules.event_rules import EventCoolingRule, EventDecayRule, EventRefreshRule, EventArchiveRule
from the_new_world.core.timeline.rules.long_term_rules import LongTermCoolingRule, LongTermArchiveRule, LongTermRefreshRule
from the_new_world.core.timeline.rules.digest_rules import DigestGenerationRule, DigestCleanupRule
from the_new_world.core.timeline.rules.world_rules import WorldTickRule
from the_new_world.core.timeline.rules.plan_rules import PlanExpiryRule
from the_new_world.core.timeline.rules.world_time_rules import WorldTimeRule
from the_new_world.core.timeline.rules.place_rules import PlaceAmbientRule
from the_new_world.core.timeline.rules.npc_rules import NpcScheduleRule
from the_new_world.core.timeline.rules.world_event_rules import WorldEventCoolRule, WorldEventArchiveRule
from the_new_world.core.timeline.rules.world_event_generation_rule import WeatherTransitionRule, WorldEventGenerationRule


class TimelineEngine:
    def __init__(self, rules: List[BaseRule] = None):
        if rules is None:
            self._rules: List[BaseRule] = [
                SessionIdleRule(),
                EmotionDecayRule(),
                ShortTermMemoryExpiryRule(),
                FollowupEntryExtensionRule(),
                ActiveThreadBoostRule(),
                EventCoolingRule(),
                EventDecayRule(),
                EventRefreshRule(),
                EventArchiveRule(),
                LongTermCoolingRule(),
                LongTermArchiveRule(),
                LongTermRefreshRule(),
                DigestGenerationRule(),
                DigestCleanupRule(),
                WorldTickRule(),
                WorldTimeRule(),
                PlaceAmbientRule(),
                NpcScheduleRule(),
                WeatherTransitionRule(),
                WorldEventGenerationRule(),
                WorldEventCoolRule(),
                WorldEventArchiveRule(),
                PlanExpiryRule(),
            ]
        else:
            self._rules = rules
        self._rules.sort(key=lambda r: r.priority())

    def tick(self, state: RuntimeState, delta: timedelta) -> List[RuleOutput]:
        delta_seconds = delta.total_seconds()
        results: List[RuleOutput] = []

        for rule in self._rules:
            if rule.applies_to(state):
                output = rule.apply(state, delta_seconds)
                results.append(output)

        return results

    def add_rule(self, rule: BaseRule) -> None:
        self._rules.append(rule)
        self._rules.sort(key=lambda r: r.priority())

    def remove_rule(self, rule_name: str) -> None:
        self._rules = [r for r in self._rules if r.name() != rule_name]

    def list_rules(self) -> List[str]:
        return [r.name() for r in self._rules]

    def list_rules_by_category(self) -> Dict[str, List[str]]:
        result: Dict[str, List[str]] = {}
        for rule in self._rules:
            cat = rule.category()
            if cat not in result:
                result[cat] = []
            result[cat].append(rule.name())
        return result
