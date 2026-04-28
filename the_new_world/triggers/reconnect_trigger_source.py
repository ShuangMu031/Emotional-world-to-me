from typing import List

from the_new_world.core.state.runtime_state import RuntimeState
from the_new_world.shared.enums import SessionStatus
from the_new_world.triggers.trigger_candidate import (
    TriggerCandidate,
    TriggerSourceType,
    make_candidate_id,
)
from the_new_world.triggers.trigger_registry import TriggerSource


class ReconnectTriggerSource(TriggerSource):
    MIN_IDLE_SECONDS = 30.0

    def source_type(self) -> str:
        return "reconnect"

    def collect(self, state: RuntimeState) -> List[TriggerCandidate]:
        candidates: List[TriggerCandidate] = []

        if state.session.status != SessionStatus.IDLE:
            return candidates

        idle_seconds = state.session.idle_seconds(real_now=state.clock.real_now_time())
        if idle_seconds < self.MIN_IDLE_SECONDS:
            return candidates

        if state.session.last_user_end_signal:
            return candidates

        real_now = state.clock.real_now_time()
        world_now = state.clock.world_now_time()

        candidate = TriggerCandidate(
            candidate_id=make_candidate_id(),
            source_type=TriggerSourceType.RECONNECT,
            source_id=f"reconnect_{state.session.session_id}",
            reason=f"user idle for {idle_seconds:.0f}s",
            created_at_real=real_now,
            created_at_world=world_now,
            priority=0.5,
            user_relevance=0.8,
            confidence=0.6,
            payload={
                "idle_seconds": idle_seconds,
                "last_active_at": state.session.last_active_at.isoformat() if state.session.last_active_at else None,
            },
            tags=["reconnect"],
            proactive_goal="reconnect",
            suggested_style="warm",
        )
        candidates.append(candidate)

        return candidates
