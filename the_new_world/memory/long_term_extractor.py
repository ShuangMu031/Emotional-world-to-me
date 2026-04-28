from datetime import datetime
from typing import Any, Dict, List, Optional, Set

from the_new_world.memory.event_memory_entry import EventMemoryEntry
from the_new_world.memory.event_memory_store import EventMemoryStore
from the_new_world.memory.long_term_memory_entry import LongTermMemoryEntry
from the_new_world.memory.long_term_memory_store import LongTermMemoryStore
from the_new_world.shared.enums import (
    EventStatus,
    EventType,
    LongTermMemoryCategory,
    LongTermMemoryStatus,
)


PREFERENCE_KEYWORDS = {
    "喜欢", "偏好", "最爱", "讨厌", "不喜欢", "最爱", "习惯",
    "prefer", "like", "hate", "love", "always", "never",
}
STYLE_KEYWORDS = {
    "简洁", "详细", "正式", "随意", "幽默", "严肃", "温柔", "直接",
    "formal", "casual", "humor", "serious", "gentle", "direct",
}
CONCERN_KEYWORDS = {
    "担心", "焦虑", "害怕", "忧虑", "在意", "关注",
    "worry", "anxious", "fear", "concern", "care",
}
IDENTITY_KEYWORDS = {
    "我是", "我叫", "我的名字", "我是做", "我的职业", "我学的是",
    "I am", "my name", "I work", "I study",
}
HABIT_KEYWORDS = {
    "每天", "经常", "总是", "通常", "一般",
    "every day", "always", "usually", "often", "normally",
}


class LongTermExtractor:
    def __init__(self, store: LongTermMemoryStore):
        self._store = store

    def extract_from_events(
        self,
        event_store: EventMemoryStore,
        real_now: Optional[datetime] = None,
    ) -> List[LongTermMemoryEntry]:
        now = real_now or datetime.now()
        new_entries: List[LongTermMemoryEntry] = []

        for event in event_store.get_active():
            candidates = self._extract_from_single_event(event, now)
            for candidate in candidates:
                existing = self._store.get_by_key(candidate["key"])
                if existing:
                    if existing.category == candidate["category"]:
                        existing.confirm(now)
                        if event.event_id not in existing.source_event_ids:
                            existing.source_event_ids.append(event.event_id)
                    else:
                        entry = self._store.create(
                            category=candidate["category"],
                            key=candidate["key"],
                            value=candidate["value"],
                            real_now=now,
                            summary=candidate.get("summary", ""),
                            confidence=candidate.get("confidence", 0.5),
                            importance=event.importance,
                            source_event_ids=[event.event_id],
                            tags=candidate.get("tags", []),
                        )
                        new_entries.append(entry)
                else:
                    entry = self._store.create(
                        category=candidate["category"],
                        key=candidate["key"],
                        value=candidate["value"],
                        real_now=now,
                        summary=candidate.get("summary", ""),
                        confidence=candidate.get("confidence", 0.5),
                        importance=event.importance,
                        source_event_ids=[event.event_id],
                        tags=candidate.get("tags", []),
                    )
                    new_entries.append(entry)

        return new_entries

    def _extract_from_single_event(
        self, event: EventMemoryEntry, now: datetime
    ) -> List[Dict[str, Any]]:
        candidates: List[Dict[str, Any]] = []
        text = f"{event.last_user_message} {event.summary}"

        if event.mention_count >= 3:
            candidates.append({
                "category": LongTermMemoryCategory.HABIT,
                "key": f"habit:{event.topic_key or event.title[:20]}",
                "value": f"用户反复提及: {event.summary[:60]}",
                "summary": f"反复提及({event.mention_count}次)",
                "confidence": min(0.9, 0.4 + event.mention_count * 0.1),
                "tags": ["repeated", event.topic_key] if event.topic_key else ["repeated"],
            })

        if event.is_user_core_event:
            candidates.append({
                "category": LongTermMemoryCategory.IDENTITY_HINT,
                "key": f"identity:{event.topic_key or event.title[:20]}",
                "value": event.summary[:80],
                "summary": f"核心身份线索: {event.summary[:40]}",
                "confidence": 0.7,
                "tags": ["core_identity", event.event_type.value],
            })

        preference = self._detect_preference(text)
        if preference:
            candidates.append({
                "category": LongTermMemoryCategory.PREFERENCE,
                "key": f"pref:{preference['key']}",
                "value": preference["value"],
                "summary": preference["value"][:40],
                "confidence": 0.6,
                "tags": ["preference", event.emotion_label],
            })

        style = self._detect_style(text)
        if style:
            candidates.append({
                "category": LongTermMemoryCategory.STYLE,
                "key": f"style:{style['key']}",
                "value": style["value"],
                "summary": style["value"][:40],
                "confidence": 0.5,
                "tags": ["style"],
            })

        concern = self._detect_concern(text)
        if concern:
            candidates.append({
                "category": LongTermMemoryCategory.CONCERN,
                "key": f"concern:{concern['key']}",
                "value": concern["value"],
                "summary": concern["value"][:40],
                "confidence": 0.6,
                "tags": ["concern", event.emotion_label],
            })

        identity = self._detect_identity(text)
        if identity:
            candidates.append({
                "category": LongTermMemoryCategory.IDENTITY_HINT,
                "key": f"identity:{identity['key']}",
                "value": identity["value"],
                "summary": identity["value"][:40],
                "confidence": 0.7,
                "tags": ["identity"],
            })

        return candidates

    def _detect_preference(self, text: str) -> Optional[Dict[str, str]]:
        for kw in PREFERENCE_KEYWORDS:
            if kw in text:
                idx = text.index(kw)
                snippet = text[max(0, idx - 5):idx + 20].strip()
                return {
                    "key": snippet[:15],
                    "value": f"偏好表达: {snippet}",
                }
        return None

    def _detect_style(self, text: str) -> Optional[Dict[str, str]]:
        for kw in STYLE_KEYWORDS:
            if kw in text:
                return {
                    "key": kw,
                    "value": f"风格倾向: {kw}",
                }
        return None

    def _detect_concern(self, text: str) -> Optional[Dict[str, str]]:
        for kw in CONCERN_KEYWORDS:
            if kw in text:
                idx = text.index(kw)
                snippet = text[max(0, idx - 5):idx + 20].strip()
                return {
                    "key": snippet[:15],
                    "value": f"关注点: {snippet}",
                }
        return None

    def _detect_identity(self, text: str) -> Optional[Dict[str, str]]:
        for kw in IDENTITY_KEYWORDS:
            if kw in text:
                idx = text.index(kw)
                snippet = text[max(0, idx):idx + 30].strip()
                return {
                    "key": snippet[:15],
                    "value": f"身份线索: {snippet}",
                }
        return None
