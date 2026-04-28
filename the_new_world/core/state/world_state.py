from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, List, Optional

from the_new_world.core.state.base_state import BaseState


@dataclass
class WorldState(BaseState):
    current_scene: str = "default"
    world_flags: Dict[str, Any] = field(default_factory=dict)
    last_world_update_at: datetime = field(default_factory=datetime.now)

    def update_scene(self, scene: str, world_now: Optional[datetime] = None) -> None:
        self.current_scene = scene
        self.last_world_update_at = world_now or datetime.now()
        self.touch()

    def set_flag(self, key: str, value: Any) -> None:
        self.world_flags[key] = value
        self.touch()

    def mark_world_updated(self, world_now: Optional[datetime] = None) -> None:
        self.last_world_update_at = world_now or datetime.now()
        self.touch()
