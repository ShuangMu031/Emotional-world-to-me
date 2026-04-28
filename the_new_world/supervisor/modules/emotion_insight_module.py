import json
from dataclasses import dataclass
from typing import Any, Optional

from the_new_world.core.contracts.module_contract import ModuleContract, ModuleInput, ModuleOutput
from the_new_world.llm.json_utils import parse_json_object_safely


@dataclass
class EmotionInsight:
    primary_emotion: str = "neutral"
    intensity: float = 0.0
    needs_support: bool = False
    risk_level: str = "low"
    short_reason: str = ""


class EmotionInsightModule(ModuleContract):
    def __init__(
        self,
        llm_provider=None,
        prompt_registry=None,
        llm_enabled: bool = False,
        llm_router=None,
    ) -> None:
        self._llm_provider = llm_provider
        self._prompt_registry = prompt_registry
        self._llm_enabled = llm_enabled
        self._llm_router = llm_router

    def name(self) -> str:
        return "emotion_insight_module"

    def can_handle(self, event_type: str) -> bool:
        return event_type in ("USER_INPUT", "BACKGROUND_TICK")

    def process(self, state: Any, module_input: ModuleInput) -> ModuleOutput:
        if self._llm_enabled and self._llm_provider and self._prompt_registry:
            return self._process_with_llm(state, module_input)

        return self._process_stub(state, module_input)

    def _process_with_llm(self, state: Any, module_input: ModuleInput) -> ModuleOutput:
        try:
            from the_new_world.llm.base import LLMMessage, LLMRequest

            template = self._prompt_registry.get("emotion_insight")
            request = LLMRequest(
                messages=[
                    LLMMessage(role="system", content=template.system),
                    LLMMessage(role="user", content=template.user.format(
                        user_text=module_input.user_message,
                    )),
                ],
                response_format="json",
                metadata=dict(template.metadata_dict()),
            )

            response = self._call_llm(request)

            if not response.success:
                return self._process_stub(
                    state, module_input,
                    fallback_reason="llm_failed",
                    llm_error=response.error,
                )

            parsed, json_parse_mode = parse_json_object_safely(response.content)
            if json_parse_mode == "failed":
                return self._process_stub(
                    state, module_input,
                    fallback_reason="json_parse_failed",
                    json_parse_mode="failed",
                )

            insight = self._validate_insight(parsed)

            return ModuleOutput(
                module_name=self.name(),
                input_summary=module_input.user_message[:80],
                judgment=insight.primary_emotion,
                confidence=insight.intensity,
                reason=insight.short_reason,
                suggested_actions=["comfort"] if insight.needs_support else [],
                avoid_actions=[],
                state_impacts={
                    "emotion": insight.primary_emotion,
                    "primary_emotion": insight.primary_emotion,
                    "intensity": insight.intensity,
                    "intensity_delta": insight.intensity * 0.2 if insight.needs_support else 0.0,
                    "needs_support": insight.needs_support,
                    "needs_comfort": insight.needs_support,
                    "risk_level": insight.risk_level,
                    "json_parse_mode": json_parse_mode,
                    "llm_success": True,
                },
            )

        except json.JSONDecodeError:
            return self._process_stub(state, module_input, fallback_reason="json_decode_error")
        except Exception as e:
            return self._process_stub(state, module_input, fallback_reason=f"exception:{type(e).__name__}")

    @staticmethod
    def _validate_insight(parsed: dict) -> "EmotionInsight":
        from the_new_world.llm.safe_parse import safe_bool, safe_enum, safe_float, safe_str

        _EMOTION_ENUM = (
            "neutral", "happy", "sad", "anxious", "angry",
            "tired", "confused", "lonely", "stressed", "unknown",
        )

        return EmotionInsight(
            primary_emotion=safe_enum(parsed.get("primary_emotion", "neutral"), _EMOTION_ENUM, default="unknown"),
            intensity=safe_float(parsed.get("intensity", 0.0), default=0.0, min_value=0.0, max_value=1.0),
            needs_support=safe_bool(parsed.get("needs_support", False)),
            risk_level=safe_enum(parsed.get("risk_level", "low"), ("low", "medium", "high"), default="low"),
            short_reason=safe_str(parsed.get("short_reason", ""), max_length=200),
        )

    def _process_stub(
        self,
        state: Any,
        module_input: ModuleInput,
        fallback_reason: str = "no_llm",
        llm_error: str = "",
        json_parse_mode: str = "",
    ) -> ModuleOutput:
        impacts: dict = {
            "fallback_reason": fallback_reason,
        }
        if llm_error:
            impacts["llm_error"] = llm_error
        if json_parse_mode:
            impacts["json_parse_mode"] = json_parse_mode
        return ModuleOutput(
            module_name=self.name(),
            input_summary=module_input.user_message[:80],
            judgment="emotional_unknown",
            confidence=0.3,
            reason="[stub] emotion insight not available",
            suggested_actions=[],
            avoid_actions=[],
            state_impacts=impacts,
        )

    def _call_llm(self, request):
        if self._llm_router is not None:
            from the_new_world.llm.task_type import LLMTaskType
            return self._llm_router.generate(LLMTaskType.EMOTION_INSIGHT, request)

        if self._llm_provider is not None:
            return self._llm_provider.generate(request)

        from the_new_world.llm.base import LLMResponse
        return LLMResponse(content="", success=False, error="no llm provider or router")
