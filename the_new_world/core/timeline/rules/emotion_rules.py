from typing import Any

from the_new_world.core.timeline.rules.base_rule import BaseRule
from the_new_world.core.contracts.rule_contract import RuleOutput
from the_new_world.core.state.runtime_state import RuntimeState


class EmotionDecayRule(BaseRule):
    def name(self) -> str:
        return "emotion_decay"

    def applies_to(self, state: Any) -> bool:
        return isinstance(state, RuntimeState)

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        old_intensity = state.emotion_state.intensity
        state.emotion_state.decay(delta_seconds)
        new_intensity = state.emotion_state.intensity

        return RuleOutput(
            rule_name=self.name(),
            target="emotion_state",
            changes=[{
                "field": "emotion_state.intensity",
                "before": round(old_intensity, 4),
                "after": round(new_intensity, 4),
            }],
        )

    def priority(self) -> int:
        return 20

    def category(self) -> str:
        return "lifecycle"
