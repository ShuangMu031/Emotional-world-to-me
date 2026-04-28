from typing import Any, Dict, List, Optional

from the_new_world.supervisor.action_plan import ActionPlan


GENTLE_CHECK_IN_TEMPLATES = [
    "我刚刚在想，你这边还需要什么。",
    "在。要不要我把你手上那个没做完的事拆一步？",
    "有一阵了。不用急着回，我就是看你在不在。",
    "你还在就行。那个问题不急着马上解决。",
]

WORLD_OBSERVATION_TEMPLATES = {
    "weather_change": [
        "外面{detail}。不是什么大事，就是提一嘴。",
        "天气变了——{detail}。",
    ],
    "time_change": [
        "{detail}了。你还在忙的话，注意一下时间。",
        "{detail}，你节奏自己拿。",
    ],
    "npc_activity_change": [
        "{npc_name}在{detail}，看起来还行。",
        "{npc_name}那边{detail}。",
    ],
    "place_ambient_change": [
        "这里{detail}。",
        "氛围{detail}，不太像刚才了。",
    ],
    "default": [
        "有个变化：{detail}。先让你知道一下。",
        "注意到的：{detail}。",
    ],
}

RECONNECT_TEMPLATES = [
    "回来了。我在。",
    "嗯，你回来了。刚才没跑远。",
    "回来了就好。有什么要接着说的吗？",
]

UNFINISHED_THREAD_TEMPLATES = [
    "之前说的「{topic}」——你现在有想法了吗？不用急。",
    "上次「{topic}」的事，我帮你记着。",
    "那个「{topic}」，你要是还需要我帮忙拆，说一声。",
]

SUPPORTIVE_PRESENCE_TEMPLATES = [
    "我在。你不用一个人扛。",
    "嗯，我在。你想说什么就说，不想说也行。",
    "这种感觉不会马上过去，但会过去的。我在。",
    "先不用急着处理，缓一下也可以。",
]

LIGHT_PLAN_REMINDER_TEMPLATES = [
    "之前说的「{topic}」——不用急，但别完全忘了。",
    "那个「{topic}」还在。你要不要找个时间收一下？",
    "想起一件事：「{topic}」。不是催你，就是让你知道我还记着。",
    "你那个「{topic}」，我这边还挂着。",
]


class ProactiveResponseBuilder:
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
    def build(
        self,
        plan: ActionPlan,
        event_context: Any = None,
        profile_context: Optional[Dict[str, Any]] = None,
        digest_context: Optional[Dict[str, Any]] = None,
        world_context: Optional[Dict[str, Any]] = None,
        relationship_stage: str = "stranger",
        turn_context: Optional[Dict[str, Any]] = None,
    ) -> str:
        if not plan.can_speak:
            return ""

        if self._llm_enabled and self._llm_provider and self._prompt_registry:
            return self._build_with_llm(
                plan=plan,
                event_context=event_context,
                profile_context=profile_context,
                digest_context=digest_context,
                world_context=world_context,
                relationship_stage=relationship_stage,
            )

        return self._build_with_template(plan, event_context, profile_context, digest_context, world_context, relationship_stage, turn_context)

    def _build_with_llm(
        self,
        plan: ActionPlan,
        event_context: Any = None,
        profile_context: Optional[Dict[str, Any]] = None,
        digest_context: Optional[Dict[str, Any]] = None,
        world_context: Optional[Dict[str, Any]] = None,
        relationship_stage: str = "stranger",
    ) -> str:
        try:
            from the_new_world.llm.base import LLMMessage, LLMRequest

            template = self._prompt_registry.get("proactive_response")
            system_text = template.system.format(
                persona_name="沈鹿溪",
                persona_alias="鹿溪",
            )

            recent_context_summary = plan.reasoning_summary[:200] if plan.reasoning_summary else ""

            event_summary = ""
            if event_context:
                active = getattr(event_context, "active_events", [])
                if active and isinstance(active, list) and len(active) > 0:
                    top = active[0] if isinstance(active[0], dict) else {}
                    event_summary = top.get("display_title", "") or top.get("title", "") or ""

            world_summary = ""
            if world_context and isinstance(world_context, dict):
                wc_time = world_context.get("time", {})
                if isinstance(wc_time, dict):
                    tod = wc_time.get("time_of_day", "")
                    weather = wc_time.get("weather", "")
                    parts = []
                    if tod:
                        parts.append(f"时段: {tod}")
                    if weather:
                        parts.append(f"天气: {weather}")
                    world_summary = "; ".join(parts)

            profile_summary = ""
            if profile_context and isinstance(profile_context, dict):
                name = profile_context.get("name", "")
                if name:
                    profile_summary = f"用户: {name}"

            digest_summary = ""
            if digest_context and isinstance(digest_context, dict):
                openers = digest_context.get("recommended_openers", [])
                if openers:
                    digest_summary = openers[0] if isinstance(openers, list) else ""

            request = LLMRequest(
                messages=[
                    LLMMessage(role="system", content=system_text),
                    LLMMessage(role="developer", content=template.developer),
                    LLMMessage(role="user", content=template.user.format(
                        action_goal=plan.primary_goal,
                        recent_context_summary=recent_context_summary,
                        relationship_stage=relationship_stage,
                        event_context_summary=event_summary,
                        world_context_summary=world_summary,
                        profile_context_summary=profile_summary,
                        digest_context_summary=digest_summary,
                    )),
                ],
                metadata={
                    "proactive_goal": plan.primary_goal,
                    **template.metadata_dict(),
                },
            )

            response = self._call_llm(request)

            if not response.success or not response.content.strip():
                return self._build_with_template(plan, event_context, profile_context, digest_context, world_context, relationship_stage, None)

            return response.content.strip()

        except Exception:
            return self._build_with_template(plan, event_context, profile_context, digest_context, world_context, relationship_stage, None)

    def _build_with_template(
        self,
        plan: ActionPlan,
        event_context: Any = None,
        profile_context: Optional[Dict[str, Any]] = None,
        digest_context: Optional[Dict[str, Any]] = None,
        world_context: Optional[Dict[str, Any]] = None,
        relationship_stage: str = "stranger",
        turn_context: Optional[Dict[str, Any]] = None,
    ) -> str:
        goal = plan.primary_goal

        builder_map = {
            "gentle_check_in": self._build_gentle_check_in,
            "world_observation": self._build_world_observation,
            "world_event_notify": self._build_world_observation,
            "reconnect": self._build_reconnect,
            "unfinished_thread_ping": self._build_unfinished_thread,
            "unresolved_check": self._build_unfinished_thread,
            "supportive_presence": self._build_supportive_presence,
            "light_plan_reminder": self._build_plan_reminder,
            "proactive_followup": self._build_followup,
            "relationship_maintain": self._build_gentle_check_in,
            "digest_opener": self._build_plan_reminder,
        }

        builder = builder_map.get(goal)
        if builder:
            return builder(
                plan=plan,
                event_context=event_context,
                profile_context=profile_context,
                digest_context=digest_context,
                world_context=world_context,
                relationship_stage=relationship_stage,
                turn_context=turn_context,
            )

        return self._build_generic(plan, turn_context)

    def _build_gentle_check_in(
        self,
        plan: ActionPlan,
        **kwargs: Any,
    ) -> str:
        turn_context = kwargs.get("turn_context")
        relationship_stage = kwargs.get("relationship_stage", "stranger")

        templates = GENTLE_CHECK_IN_TEMPLATES
        if relationship_stage in ("stranger", "acquaintance"):
            templates = [
                "在的。有需要就说。",
                "嗯，我在。",
            ]

        return self._pick(templates, turn_context)

    def _build_world_observation(
        self,
        plan: ActionPlan,
        **kwargs: Any,
    ) -> str:
        turn_context = kwargs.get("turn_context")
        world_context = kwargs.get("world_context") or {}

        detail = "有些变化"
        if world_context:
            wc_time = world_context.get("time", {})
            wc_ambient = world_context.get("ambient", {})
            wc_npcs = world_context.get("npcs", [])

            weather = wc_time.get("weather", "")
            if weather:
                detail = f"天气变成了{weather}"
            time_of_day = wc_time.get("time_of_day", "")
            if time_of_day:
                detail = f"现在是{time_of_day}"
            if wc_npcs:
                nearby = [n for n in wc_npcs if n.get("is_nearby")]
                if nearby:
                    return self._pick(
                        WORLD_OBSERVATION_TEMPLATES.get("npc_activity_change",
                                                         WORLD_OBSERVATION_TEMPLATES["default"]),
                        turn_context,
                    ).format(npc_name=nearby[0].get("name", "某人"), detail="附近")

        event_type = "default"
        if plan.reasoning_summary and "type=" in plan.reasoning_summary:
            for known_type in WORLD_OBSERVATION_TEMPLATES:
                if known_type in plan.reasoning_summary:
                    event_type = known_type
                    break

        templates = WORLD_OBSERVATION_TEMPLATES.get(event_type, WORLD_OBSERVATION_TEMPLATES["default"])
        return self._pick(templates, turn_context).format(detail=detail)

    def _build_reconnect(
        self,
        plan: ActionPlan,
        **kwargs: Any,
    ) -> str:
        turn_context = kwargs.get("turn_context")
        return self._pick(RECONNECT_TEMPLATES, turn_context)

    def _build_unfinished_thread(
        self,
        plan: ActionPlan,
        **kwargs: Any,
    ) -> str:
        turn_context = kwargs.get("turn_context")
        event_context = kwargs.get("event_context")

        topic = "那件事"
        if event_context:
            active_events = getattr(event_context, "active_events", [])
            if active_events:
                top = active_events[0] if isinstance(active_events, list) else active_events
                if isinstance(top, dict):
                    topic = top.get("display_title", "") or top.get("title", "")[:15] or topic

        return self._pick(UNFINISHED_THREAD_TEMPLATES, turn_context).format(topic=topic)

    def _build_supportive_presence(
        self,
        plan: ActionPlan,
        **kwargs: Any,
    ) -> str:
        turn_context = kwargs.get("turn_context")
        return self._pick(SUPPORTIVE_PRESENCE_TEMPLATES, turn_context)

    def _build_plan_reminder(
        self,
        plan: ActionPlan,
        **kwargs: Any,
    ) -> str:
        turn_context = kwargs.get("turn_context")
        digest_context = kwargs.get("digest_context")

        topic = "之前说的"
        if digest_context and digest_context.get("recommended_openers"):
            openers = digest_context["recommended_openers"]
            if openers:
                return openers[0]

        return self._pick(LIGHT_PLAN_REMINDER_TEMPLATES, turn_context).format(topic=topic)

    def _build_followup(
        self,
        plan: ActionPlan,
        **kwargs: Any,
    ) -> str:
        turn_context = kwargs.get("turn_context")
        event_context = kwargs.get("event_context")

        if plan.expression_style == "gentle":
            return self._pick(SUPPORTIVE_PRESENCE_TEMPLATES, turn_context)

        topic = "刚才说的"
        if event_context:
            active_events = getattr(event_context, "active_events", [])
            if active_events:
                top = active_events[0] if isinstance(active_events, list) else active_events
                if isinstance(top, dict):
                    topic = top.get("display_title", "") or top.get("title", "")[:15] or topic

        return self._pick(UNFINISHED_THREAD_TEMPLATES, turn_context).format(topic=topic)

    def _build_generic(
        self,
        plan: ActionPlan,
        turn_context: Optional[Dict[str, Any]] = None,
    ) -> str:
        if plan.expression_style == "gentle":
            return "我在。"
        return "..."

    def _pick(self, templates: List[str], context: Optional[Dict[str, Any]] = None) -> str:
        if templates is None:
            return ""
        if context and "turn_id" in context:
            idx = context["turn_id"] % len(templates)
        else:
            idx = 0
        return templates[idx]

    def _call_llm(self, request):
        if self._llm_router is not None:
            from the_new_world.llm.task_type import LLMTaskType
            return self._llm_router.generate(LLMTaskType.PROACTIVE_RESPONSE, request)

        if self._llm_provider is not None:
            return self._llm_provider.generate(request)

        from the_new_world.llm.base import LLMResponse
        return LLMResponse(content="", success=False, error="no llm provider or router")
