from typing import Any, Dict, List, Optional

from the_new_world.memory.long_term_memory_entry import LongTermMemoryEntry
from the_new_world.memory.long_term_memory_store import LongTermMemoryStore
from the_new_world.memory.profile_snapshot import ProfileSnapshot
from the_new_world.shared.enums import LongTermMemoryCategory


class ProfileRecall:
    def __init__(self, ltm_store: LongTermMemoryStore, profile: Optional[ProfileSnapshot] = None):
        self._store = ltm_store
        self._profile = profile

    def recall_by_category(self, category: LongTermMemoryCategory, n: int = 5) -> List[LongTermMemoryEntry]:
        entries = self._store.get_by_category(category)
        entries.sort(key=lambda e: e.effective_score(), reverse=True)
        return entries[:n]

    def recall_preferences(self, n: int = 5) -> List[LongTermMemoryEntry]:
        return self.recall_by_category(LongTermMemoryCategory.PREFERENCE, n)

    def recall_style(self, n: int = 3) -> List[LongTermMemoryEntry]:
        return self.recall_by_category(LongTermMemoryCategory.STYLE, n)

    def recall_concerns(self, n: int = 5) -> List[LongTermMemoryEntry]:
        return self.recall_by_category(LongTermMemoryCategory.CONCERN, n)

    def recall_identity(self, n: int = 5) -> List[LongTermMemoryEntry]:
        return self.recall_by_category(LongTermMemoryCategory.IDENTITY_HINT, n)

    def recall_habits(self, n: int = 5) -> List[LongTermMemoryEntry]:
        return self.recall_by_category(LongTermMemoryCategory.HABIT, n)

    def recall_for_context(self, topic: str = "", n: int = 10) -> List[LongTermMemoryEntry]:
        results: List[LongTermMemoryEntry] = []
        if topic:
            keyword_matches = self._store.find_by_keyword(topic)
            results.extend(keyword_matches)
        high_conf = self._store.get_high_confidence(min_confidence=0.7)
        for e in high_conf:
            if e not in results:
                results.append(e)
        top = self._store.get_top_scored(n)
        for e in top:
            if e not in results:
                results.append(e)
        return results[:n]

    def build_context_summary(self, topic: str = "", n: int = 10) -> str:
        entries = self.recall_for_context(topic, n)
        if not entries:
            return ""
        parts = []
        for e in entries:
            parts.append(f"[{e.category.value}] {e.key}: {e.value} (置信度:{e.confidence:.1f})")
        return "\n".join(parts)

    def get_profile_hint(self) -> Dict[str, Any]:
        if not self._profile:
            return {}
        return {
            "style": self._profile.preferred_style(),
            "dominant_emotion": self._profile.dominant_emotion(),
            "top_topics": self._profile.top_topics(3),
            "risk_flags": self._profile.recent_risk_flags,
        }
