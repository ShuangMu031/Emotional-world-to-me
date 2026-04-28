from datetime import datetime
from typing import Optional

from the_new_world.runtime.orchestrator.runtime_envelope import (
    RuntimeEnvelope,
    EnvelopeSourceType,
)
from the_new_world.shared.ids import generate_id


def create_followup_envelope(
    hook_id: str,
    hook_type: str,
    reason: str,
    real_now: datetime,
    world_now: datetime,
    source_turn_id: int = 0,
) -> RuntimeEnvelope:
    return RuntimeEnvelope(
        envelope_id=f"env_{generate_id()[:12]}",
        source_type=EnvelopeSourceType.FOLLOWUP_CANDIDATE,
        source_id=hook_id,
        source_event_type="FOLLOWUP_CANDIDATE",
        created_at_real=real_now,
        created_at_world=world_now,
        text=reason[:200],
        priority=0.6,
        user_relevance=0.7,
        requires_response=True,
        related_followup_hook_id=hook_id,
        payload={
            "hook_type": hook_type,
            "source_turn_id": source_turn_id,
        },
        tags=["followup", hook_type],
    )


def create_world_event_envelope(
    world_event_id: str,
    title: str,
    event_type: str,
    real_now: datetime,
    world_now: datetime,
    place_id: str = "",
    npc_id: Optional[str] = None,
) -> RuntimeEnvelope:
    return RuntimeEnvelope(
        envelope_id=f"env_{generate_id()[:12]}",
        source_type=EnvelopeSourceType.WORLD_EVENT_CANDIDATE,
        source_id=world_event_id,
        source_event_type="WORLD_EVENT_CANDIDATE",
        created_at_real=real_now,
        created_at_world=world_now,
        text=title[:200],
        priority=0.5,
        user_relevance=0.6,
        requires_response=False,
        related_world_event_id=world_event_id,
        related_npc_id=npc_id,
        payload={
            "event_type": event_type,
            "place_id": place_id,
        },
        tags=["world_event", event_type],
    )
