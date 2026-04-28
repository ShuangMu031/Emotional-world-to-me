from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from the_new_world.core.observability.trace_store import TraceStore
from the_new_world.core.state.runtime_state import RuntimeState
from the_new_world.memory.short_term_recall import ShortTermRecall
from the_new_world.memory.event_recall import EventRecall
from the_new_world.runtime.orchestrator.runtime_envelope import RuntimeEnvelope, EnvelopeSourceType
from the_new_world.runtime.startup.startup_context_builder import StartupContextBuilder


@dataclass
class ContextBundle:
    recent_context: Optional[Any] = None
    event_context: Optional[Any] = None
    profile_context: Optional[Dict[str, Any]] = None
    digest_context: Optional[Dict[str, Any]] = None
    startup_context: Optional[Dict[str, Any]] = None
    world_context: Optional[Dict[str, Any]] = None
    session_context: Optional[Dict[str, Any]] = None
    plan_context: Optional[Dict[str, Any]] = None
    assembly_errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        if self.recent_context is not None:
            result["recent_context"] = (
                self.recent_context.to_dict()
                if hasattr(self.recent_context, "to_dict")
                else self.recent_context
            )
        if self.event_context is not None:
            result["event_context"] = (
                self.event_context.to_dict()
                if hasattr(self.event_context, "to_dict")
                else self.event_context
            )
        if self.profile_context is not None:
            result["profile_context"] = self.profile_context
        if self.digest_context is not None:
            result["digest_context"] = self.digest_context
        if self.startup_context is not None:
            result["startup_context"] = self.startup_context
        if self.world_context is not None:
            result["world_context"] = self.world_context
        if self.session_context is not None:
            result["session_context"] = self.session_context
        if self.plan_context is not None:
            result["plan_context"] = self.plan_context
        if self.assembly_errors:
            result["assembly_errors"] = self.assembly_errors
        return result


class ContextAssembler:
    def __init__(self, trace_store: Optional[TraceStore] = None) -> None:
        self._recall = ShortTermRecall()
        self._event_recall = EventRecall()
        self._startup_builder = StartupContextBuilder()
        self._trace_store = trace_store

    def build(self, state: RuntimeState, envelope: RuntimeEnvelope) -> ContextBundle:
        errors: List[str] = []

        recent_context = self._recall.recall(state.short_term_memory)

        event_context = None
        if envelope.text:
            event_context = self._event_recall.recall(
                state.event_memory, current_message=envelope.text
            )

        profile_context = None
        if hasattr(state, "profile_state") and state.profile_state:
            profile_context = state.profile_state.to_dict()

        digest_context = self._build_digest_context(state, errors)

        startup_context = None
        if (
            hasattr(state, "profile_state")
            and state.profile_state
            and state.profile_state.active_ltm_count > 0
        ):
            try:
                startup_context = self._startup_builder.build(state)
            except Exception as e:
                startup_context = None
                errors.append(f"startup_context: {e}")
                self._trace_error("startup_context_build_error", str(e))

        world_context = None
        if hasattr(state, "world_snapshot_builder") and state.world_snapshot_builder:
            try:
                world_context = state.world_snapshot_builder.build(
                    place_registry=getattr(state, "place_registry", None)
                )
            except Exception as e:
                world_context = None
                errors.append(f"world_context: {e}")
                self._trace_error("world_context_build_error", str(e))

        session_context = self._build_session_context(state)

        plan_context = self._build_plan_context(state)

        return ContextBundle(
            recent_context=recent_context,
            event_context=event_context,
            profile_context=profile_context,
            digest_context=digest_context,
            startup_context=startup_context,
            world_context=world_context,
            session_context=session_context,
            plan_context=plan_context,
            assembly_errors=errors,
        )

    def _build_digest_context(self, state: RuntimeState, errors: List[str]) -> Optional[Dict[str, Any]]:
        try:
            from the_new_world.memory.digest_recall import DigestRecall

            recall = DigestRecall(state.digest_generator.get_all())
            latest = recall.get_latest()
            if not latest:
                return None
            return {
                "summary_short": latest.summary_short,
                "recommended_style": latest.recommended_style,
                "recommended_openers": latest.recommended_openers,
                "relationship_trend": latest.relationship_trend,
                "main_topics": latest.main_topics,
            }
        except Exception as e:
            errors.append(f"digest_context: {e}")
            self._trace_error("digest_context_build_error", str(e))
            return None

    def _build_session_context(self, state: RuntimeState) -> Dict[str, Any]:
        return {
            "session_id": state.session.session_id,
            "conversation_id": state.session.conversation_id,
            "turn_id": state.clock.logical.turn_id,
            "idle_seconds": state.session.idle_seconds(real_now=state.clock.real_now_time()),
            "last_speaker": state.session.last_speaker,
            "waiting_for_user_reply": state.session.waiting_for_user_reply,
            "consecutive_assistant_turns": state.session.consecutive_assistant_turns,
            "assistant_messages_since_user": state.session.assistant_messages_since_user,
            "assistant_proactive_streak": state.session.assistant_proactive_streak,
            "last_user_end_signal": state.session.last_user_end_signal,
        }

    def _build_plan_context(self, state: RuntimeState) -> Dict[str, Any]:
        return {
            "active_plans": len(state.plan_state.active_plans),
            "pending_followups": len(state.plan_state.pending_followups),
            "outbound_candidates": len(state.plan_state.outbound_candidates),
        }

    def _trace_error(self, step: str, error: str) -> None:
        if self._trace_store is not None:
            self._trace_store.add_step({
                "step": step,
                "error": error,
            })
