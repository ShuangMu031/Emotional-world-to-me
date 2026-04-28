from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional

from the_new_world.core.state.base_state import BaseState


@dataclass
class NpcMood:
    npc_id: str
    mood: str = "neutral"
    intensity: float = 0.5


@dataclass
class NpcState(BaseState):
    active_npcs: List[str] = field(default_factory=list)
    npc_moods: Dict[str, NpcMood] = field(default_factory=dict)
    npc_relations_stub: Dict[str, float] = field(default_factory=dict)

    def activate_npc(self, npc_id: str) -> None:
        if npc_id not in self.active_npcs:
            self.active_npcs.append(npc_id)
        if npc_id not in self.npc_moods:
            self.npc_moods[npc_id] = NpcMood(npc_id=npc_id)
        self.touch()

    def set_mood(self, npc_id: str, mood: str, intensity: float) -> None:
        if npc_id in self.npc_moods:
            self.npc_moods[npc_id].mood = mood
            self.npc_moods[npc_id].intensity = intensity
        else:
            self.npc_moods[npc_id] = NpcMood(npc_id=npc_id, mood=mood, intensity=intensity)
        self.touch()

    def update_relation(self, npc_id: str, delta: float) -> None:
        current = self.npc_relations_stub.get(npc_id, 0.5)
        self.npc_relations_stub[npc_id] = max(0.0, min(1.0, current + delta))
        self.touch()
