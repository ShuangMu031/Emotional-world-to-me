from typing import Any

from the_new_world.core.timeline.rules.base_rule import BaseRule
from the_new_world.core.contracts.rule_contract import RuleOutput
from the_new_world.core.state.runtime_state import RuntimeState
from the_new_world.shared.enums import TimeOfDay


AMBIENT_TIME_MAP = {
    TimeOfDay.MORNING: {"mood": "fresh", "energy": 0.6, "social": 0.3, "pressure": 0.2},
    TimeOfDay.AFTERNOON: {"mood": "steady", "energy": 0.5, "social": 0.5, "pressure": 0.3},
    TimeOfDay.EVENING: {"mood": "warm", "energy": 0.4, "social": 0.4, "pressure": 0.2},
    TimeOfDay.NIGHT: {"mood": "quiet", "energy": 0.2, "social": 0.1, "pressure": 0.1},
}

WEATHER_AMBIENT_MAP = {
    "clear": {"mood_shift": 0.0, "energy_shift": 0.05, "comfort_shift": 0.0},
    "cloudy": {"mood_shift": -0.05, "energy_shift": -0.02, "comfort_shift": -0.05},
    "rainy": {"mood_shift": -0.1, "energy_shift": -0.05, "comfort_shift": -0.1},
    "stormy": {"mood_shift": -0.15, "energy_shift": -0.1, "comfort_shift": -0.2},
}


class PlaceAmbientRule(BaseRule):
    def name(self) -> str:
        return "place_ambient_update"

    def applies_to(self, state: Any) -> bool:
        return isinstance(state, RuntimeState)

    def apply(self, state: RuntimeState, delta_seconds: float) -> RuleOutput:
        world_now = state.clock.world_now_time()
        changes = []

        time_of_day = state.world_runtime.time_of_day
        ambient_config = AMBIENT_TIME_MAP.get(time_of_day, AMBIENT_TIME_MAP[TimeOfDay.AFTERNOON])

        old_mood = state.ambient_state.ambient_mood
        new_mood = ambient_config["mood"]

        weather = state.world_runtime.weather
        weather_shift = WEATHER_AMBIENT_MAP.get(weather, {})

        if weather == "rainy":
            new_mood = "melancholy"
        elif weather == "stormy":
            new_mood = "tense"

        if old_mood != new_mood:
            state.ambient_state.update_mood(new_mood, world_now=world_now)
            changes.append({
                "field": "ambient_state.mood",
                "before": old_mood,
                "after": new_mood,
            })

            if state.world_event_generator:
                event = state.world_event_generator.check_ambient_change(
                    old_mood, new_mood,
                    place_id=state.world_runtime.current_place_id,
                    world_now=world_now,
                )
                if event:
                    changes.append({
                        "field": "world_event.created",
                        "event_type": "ambient_change",
                        "event_id": event.world_event_id,
                    })

        state.ambient_state.update_energy(ambient_config["energy"] + weather_shift.get("energy_shift", 0.0))
        state.ambient_state.update_social_density(ambient_config["social"])

        current_place = state.place_registry.get(state.world_runtime.current_place_id)
        if current_place:
            npc_count = len(state.npc_registry.get_by_place(current_place.place_id))
            social = min(1.0, ambient_config["social"] + npc_count * 0.1)
            state.ambient_state.update_social_density(social)

            if weather_shift.get("comfort_shift", 0.0) != 0:
                current_place.update_comfort(current_place.comfort_level + weather_shift["comfort_shift"])

        return RuleOutput(
            rule_name=self.name(),
            target="ambient_state",
            changes=changes,
            applied=len(changes) > 0,
        )

    def priority(self) -> int:
        return 41

    def category(self) -> str:
        return "world"
