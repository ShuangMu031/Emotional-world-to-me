from datetime import datetime, timedelta
from typing import List, Optional

from the_new_world.shared.enums import (
    TimeOfDay,
    WorldEventType,
)
from the_new_world.world.world_runtime_state import WorldRuntimeState
from the_new_world.world.world_event_entry import WorldEventEntry
from the_new_world.world.world_event_store import WorldEventStore
from the_new_world.world.npc_registry import NpcRegistry
from the_new_world.world.ambient_state import AmbientState


class WorldEventGenerator:
    def __init__(
        self,
        event_store: WorldEventStore,
        npc_registry: NpcRegistry,
    ):
        self._store = event_store
        self._npcs = npc_registry

    def check_time_change(
        self,
        old_time: TimeOfDay,
        new_time: TimeOfDay,
        world_now: Optional[datetime] = None,
    ) -> Optional[WorldEventEntry]:
        if old_time == new_time:
            return None
        time_labels = {
            TimeOfDay.MORNING: "清晨",
            TimeOfDay.AFTERNOON: "午后",
            TimeOfDay.EVENING: "傍晚",
            TimeOfDay.NIGHT: "深夜",
        }
        title = f"时间变化：{time_labels.get(old_time, '')} → {time_labels.get(new_time, '')}"
        summary = f"世界从{time_labels.get(old_time, '')}进入{time_labels.get(new_time, '')}。"
        if new_time == TimeOfDay.NIGHT:
            summary += "周围变得安静，灯光渐次亮起。"
        elif new_time == TimeOfDay.MORNING:
            summary += "新的一天开始了，光线渐渐明亮。"
        return self._store.create(
            event_type=WorldEventType.TIME_CHANGE,
            title=title,
            summary=summary,
            world_now=world_now,
            importance=0.6,
            user_relevance=0.4,
            emotional_tone="calm" if new_time in (TimeOfDay.MORNING, TimeOfDay.AFTERNOON) else "quiet",
        )

    def check_weather_change(
        self,
        old_weather: str,
        new_weather: str,
        world_now: Optional[datetime] = None,
    ) -> Optional[WorldEventEntry]:
        if old_weather == new_weather:
            return None
        weather_labels = {
            "clear": "晴朗",
            "cloudy": "多云",
            "rainy": "下雨",
            "stormy": "暴风雨",
            "snowy": "下雪",
            "foggy": "雾",
        }
        title = f"天气变化：{weather_labels.get(old_weather, old_weather)} → {weather_labels.get(new_weather, new_weather)}"
        summary = f"天气从{weather_labels.get(old_weather, old_weather)}转为{weather_labels.get(new_weather, new_weather)}。"
        if new_weather == "rainy":
            summary += "雨声渐渐响起，空气变得湿润。"
        elif new_weather == "clear":
            summary += "天空放晴，光线变得明亮。"
        return self._store.create(
            event_type=WorldEventType.WEATHER_CHANGE,
            title=title,
            summary=summary,
            world_now=world_now,
            importance=0.5,
            user_relevance=0.3,
            emotional_tone="melancholy" if new_weather == "rainy" else "bright",
        )

    def check_ambient_change(
        self,
        old_mood: str,
        new_mood: str,
        place_id: str,
        world_now: Optional[datetime] = None,
    ) -> Optional[WorldEventEntry]:
        if old_mood == new_mood:
            return None
        title = f"氛围变化：{old_mood} → {new_mood}"
        summary = f"当前地点的氛围从{old_mood}变为{new_mood}。"
        return self._store.create(
            event_type=WorldEventType.PLACE_AMBIENT_CHANGE,
            title=title,
            summary=summary,
            world_now=world_now,
            place_id=place_id,
            importance=0.3,
            user_relevance=0.2,
            emotional_tone=new_mood,
        )

    def check_npc_changes(
        self,
        npc_id: str,
        old_activity: str,
        new_activity: str,
        old_place: str,
        new_place: str,
        world_now: Optional[datetime] = None,
    ) -> Optional[WorldEventEntry]:
        if old_activity == new_activity and old_place == new_place:
            return None
        npc = self._npcs.get(npc_id)
        if not npc:
            return None
        parts = []
        if old_place != new_place:
            parts.append(f"{npc.name}从{old_place}去了{new_place}")
        if old_activity != new_activity:
            parts.append(f"开始{new_activity}")
        title = f"{npc.name}的活动变化"
        summary = "，".join(parts) + "。"
        return self._store.create(
            event_type=WorldEventType.NPC_ACTIVITY_CHANGE,
            title=title,
            summary=summary,
            world_now=world_now,
            place_id=new_place,
            involved_npc_ids=[npc_id],
            importance=0.4,
            user_relevance=0.3,
            emotional_tone=npc.current_mood,
        )

    def generate_user_echo(
        self,
        user_event_summary: str,
        related_npc_ids: Optional[List[str]] = None,
        world_now: Optional[datetime] = None,
    ) -> Optional[WorldEventEntry]:
        if not user_event_summary:
            return None
        title = "世界对用户事件的回响"
        summary = f"用户的行为在世界上产生了回响：{user_event_summary}"
        return self._store.create(
            event_type=WorldEventType.USER_EVENT_ECHO,
            title=title,
            summary=summary,
            world_now=world_now,
            involved_npc_ids=related_npc_ids or [],
            importance=0.7,
            user_relevance=0.8,
            emotional_tone="reflective",
        )
