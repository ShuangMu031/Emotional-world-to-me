from typing import Any, Dict, Optional

from the_new_world.supervisor.action_plan import ActionPlan


COMFORT_ONLY_TEMPLATES = [
    "我在这里。",
    "嗯，我在。",
    "你不用一个人扛。",
]

COMFORT_FIRST_TEMPLATES = [
    "我理解你的感受。如果想说，我随时听着。",
    "这种感觉很难受吧。我在，慢慢来。",
    "我听到了。你不用急着好起来。",
]

COMFORT_CONTINUE_TEMPLATES = [
    "我还在。你慢慢说。",
    "嗯，我还在听。",
    "不用急，我在这里。",
]

GENTLE_PRESENCE_TEMPLATES = [
    "嗯...",
    "我在。",
    "...",
]

WARM_RESPOND_TEMPLATES = [
    "让我想想...{topic}",
    "好问题。{topic}",
    "嗯，关于{topic}——",
]

WELCOME_BACK_TEMPLATES = [
    "好久不见！{topic}",
    "你回来了！{topic}",
    "嘿，{topic}",
]

NORMAL_TEMPLATES = [
    "收到。{topic}",
    "嗯，{topic}",
    "好的，{topic}",
]

INQUIRE_TEMPLATES = [
    "让我想想...关于「{topic}」",
    "好问题。「{topic}」——",
    "嗯，关于「{topic}」",
]

CONTINUE_THREAD_TEMPLATES = [
    "你刚刚说到{topic}，我还在想。",
    "关于{topic}——我还在。",
    "刚才{topic}，我还在想这件事。",
]

EMOTION_CONTINUE_TEMPLATES = [
    "我能感觉到，你现在还没完全缓下来。",
    "嗯，这种感觉不会马上过去。",
    "我还在，不用急着好起来。",
]

SELF_FOLLOWUP_TEMPLATES = [
    "我刚刚那句不是想催你，只是有点在意。",
    "隔了一会儿，我还是想接着刚才那句说一下。",
    "刚才说的那件事，我还在想。",
]

EVENT_FOLLOWUP_TEMPLATES = [
    "之前{event_title}，你现在还好吗？",
    "关于{event_title}——我还在想。",
    "上次{event_title}，后来怎么样了？",
]

EVENT_UNRESOLVED_TEMPLATES = [
    "之前你说的{event_title}，想得怎么样了？",
    "关于{event_title}，我还在想，你现在有头绪了吗？",
    "上次{event_title}的事，你不用急着决定。",
]

EVENT_EMOTION_RECALL_TEMPLATES = [
    "上次{event_title}的时候，你很难受。我在想你现在怎么样了。",
    "关于{event_title}——我还在，如果你还想说。",
    "之前{event_title}，我一直记着。",
]

WORLD_NIGHT_TEMPLATES = [
    "夜深了。{topic}",
    "这么晚了，{topic}",
    "安静的夜晚。{topic}",
]

WORLD_RAIN_TEMPLATES = [
    "外面在下雨。{topic}",
    "听着雨声，{topic}",
    "雨天总是让人慢下来。{topic}",
]

WORLD_NPC_NEARBY_TEMPLATES = [
    "{npc_name}好像在附近。{topic}",
    "{npc_name}也在呢。{topic}",
]

WORLD_AMBIENT_TEMPLATES = [
    "现在这里很{ambient}。{topic}",
    "周围感觉{ambient}。{topic}",
]


class ResponseBuilder:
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
        user_message: str,
        plan: ActionPlan,
        turn_context: Optional[Dict[str, Any]] = None,
        recent_context: Any = None,
        event_context: Any = None,
        profile_context: Optional[Dict[str, Any]] = None,
        digest_context: Optional[Dict[str, Any]] = None,
        world_context: Optional[Dict[str, Any]] = None,
        tool_results: Optional[list] = None,
    ) -> str:
        if not plan.can_speak:
            return ""

        if self._llm_enabled and self._llm_provider and self._prompt_registry:
            return self._build_with_llm(
                user_message=user_message,
                plan=plan,
                turn_context=turn_context,
                recent_context=recent_context,
                event_context=event_context,
                profile_context=profile_context,
                digest_context=digest_context,
                world_context=world_context,
                tool_results=tool_results,
            )

        return self._build_with_template(
            user_message=user_message,
            plan=plan,
            turn_context=turn_context,
            recent_context=recent_context,
            event_context=event_context,
            digest_context=digest_context,
            world_context=world_context,
            tool_results=tool_results,
        )

    def _build_with_llm(
        self,
        user_message: str,
        plan: ActionPlan,
        turn_context: Optional[Dict[str, Any]],
        recent_context: Any,
        event_context: Any,
        profile_context: Any,
        digest_context: Any,
        world_context: Any,
        tool_results: Optional[list] = None,
    ) -> str:
        try:
            from the_new_world.llm.base import LLMMessage, LLMRequest
            from the_new_world.prompts.prompt_context import PromptContext

            recent_summary = ""
            if recent_context and hasattr(recent_context, 'recent_user_messages'):
                recent_summary = " | ".join(
                    m.message[:60] for m in recent_context.recent_user_messages[-3:]
                )

            event_summary = self._summarize_event_context(event_context)
            world_summary = self._summarize_world_context(world_context)
            profile_summary = self._summarize_profile_context(profile_context)
            tool_results_summary = self._summarize_tool_results(tool_results)

            prompt_ctx = PromptContext(
                user_text=user_message,
                envelope_source="USER_INPUT",
                action_goal=plan.primary_goal,
                response_strategy=plan.response_strategy,
                recent_context_summary=recent_summary,
                runtime_flags={
                    "speak_mode": plan.speak_mode,
                    "should_comfort": plan.should_comfort,
                    "should_ask_question": plan.should_ask_question,
                },
            )

            template = self._prompt_registry.get("response_builder")
            system_text = template.system.format(
                persona_name=prompt_ctx.persona_name,
                persona_alias="鹿溪",
                persona_shell="密室逃脱NPC / 兼职配音演员",
                voice_texture="清亮但略带沙哑",
            )

            request = LLMRequest(
                messages=[
                    LLMMessage(role="system", content=system_text),
                    LLMMessage(role="developer", content=template.developer),
                    LLMMessage(role="user", content=template.user.format(
                        user_text=prompt_ctx.user_text,
                        action_goal=plan.primary_goal,
                        speak_mode=plan.speak_mode,
                        should_comfort=str(plan.should_comfort),
                        should_ask_question=str(plan.should_ask_question),
                        recent_context_summary=recent_summary,
                        event_context_summary=event_summary,
                        world_context_summary=world_summary,
                        profile_context_summary=profile_summary,
                        tool_results_summary=tool_results_summary,
                    )),
                ],
                metadata={
                    "action_goal": plan.primary_goal,
                    "speak_mode": plan.speak_mode,
                    **template.metadata_dict(),
                },
            )

            response = self._call_llm(request)

            if not response.success or not response.content.strip():
                return self._build_with_template(
                    user_message, plan, turn_context, recent_context,
                    event_context, digest_context, world_context, tool_results,
                )

            return response.content.strip()

        except Exception:
            return self._build_with_template(
                user_message, plan, turn_context, recent_context,
                event_context, digest_context, world_context, tool_results,
            )

    @staticmethod
    def _summarize_event_context(event_context: Any) -> str:
        if not event_context:
            return ""
        parts = []
        if hasattr(event_context, "active_event_count") and event_context.active_event_count > 0:
            parts.append(f"活跃事件: {event_context.active_event_count}")
        if hasattr(event_context, "has_unresolved") and event_context.has_unresolved:
            parts.append("有未解决事件")
        if hasattr(event_context, "top_event_title") and event_context.top_event_title:
            parts.append(f"最近事件: {event_context.top_event_title[:40]}")
        return "; ".join(parts)

    @staticmethod
    def _summarize_world_context(world_context: Any) -> str:
        if not world_context or not isinstance(world_context, dict):
            return ""
        parts = []
        wc_time = world_context.get("time", {})
        if isinstance(wc_time, dict):
            tod = wc_time.get("time_of_day", "")
            weather = wc_time.get("weather", "")
            if tod:
                parts.append(f"时段: {tod}")
            if weather:
                parts.append(f"天气: {weather}")
        wc_ambient = world_context.get("ambient", {})
        if isinstance(wc_ambient, dict):
            mood = wc_ambient.get("mood", "")
            if mood:
                parts.append(f"氛围: {mood}")
        wc_npcs = world_context.get("npcs", [])
        if wc_npcs and isinstance(wc_npcs, list):
            names = [n.get("name", "") for n in wc_npcs if isinstance(n, dict) and n.get("name")]
            if names:
                parts.append(f"附近NPC: {','.join(names[:3])}")
        return "; ".join(parts)

    @staticmethod
    def _summarize_profile_context(profile_context: Any) -> str:
        if not profile_context or not isinstance(profile_context, dict):
            return ""
        parts = []
        stage = profile_context.get("relationship_stage", "")
        if stage:
            parts.append(f"关系阶段: {stage}")
        style = profile_context.get("preferred_style", "")
        if style and style != "balanced":
            parts.append(f"偏好风格: {style}")
        dominant = profile_context.get("dominant_emotion", "")
        if dominant and dominant != "neutral":
            parts.append(f"主导情绪: {dominant}")
        return "; ".join(parts)

    @staticmethod
    def _summarize_tool_results(tool_results: Optional[list]) -> str:
        if not tool_results:
            return ""
        parts = []
        for tr in tool_results:
            if hasattr(tr, "to_dict"):
                d = tr.to_dict()
            elif isinstance(tr, dict):
                d = tr
            else:
                continue
            name = d.get("tool_name", "unknown")
            success = d.get("success", False)
            result = d.get("result")
            if success and result is not None:
                if isinstance(result, dict):
                    summary = "; ".join(f"{k}={v}" for k, v in list(result.items())[:5])
                    parts.append(f"[{name}] {summary}")
                else:
                    parts.append(f"[{name}] {str(result)[:100]}")
            elif not success:
                err = d.get("error", "unknown error")
                parts.append(f"[{name}] 失败: {err}")
        return "\n".join(parts)

    def _build_with_template(
        self,
        user_message: str,
        plan: ActionPlan,
        turn_context: Optional[Dict[str, Any]],
        recent_context: Any,
        event_context: Any,
        digest_context: Any,
        world_context: Any,
        tool_results: Optional[list] = None,
    ) -> str:
        topic = user_message[:20] if user_message else "..."

        if tool_results:
            tool_response = self._try_tool_aware(user_message, plan, tool_results, turn_context)
            if tool_response:
                return tool_response

        if event_context:
            event_response = self._try_event_aware(
                user_message, plan, topic, turn_context, event_context
            )
            if event_response:
                return event_response

        if recent_context:
            context_response = self._try_context_aware(
                user_message, plan, topic, turn_context, recent_context
            )
            if context_response:
                return context_response

        if plan.speak_mode == "comfort_only":
            return self._pick(COMFORT_ONLY_TEMPLATES, turn_context)

        if plan.speak_mode == "comfort_first":
            return self._pick(COMFORT_FIRST_TEMPLATES, turn_context)

        if plan.speak_mode == "gentle_presence":
            return self._pick(GENTLE_PRESENCE_TEMPLATES, turn_context)

        if plan.speak_mode == "warm_respond":
            return self._pick(WARM_RESPOND_TEMPLATES, turn_context).format(topic=topic)

        if plan.speak_mode == "warm_acknowledge":
            return f"我听到了。{topic}..."

        if plan.speak_mode == "welcome_back":
            return self._pick(WELCOME_BACK_TEMPLATES, turn_context).format(topic=topic)

        if plan.should_comfort:
            return self._pick(COMFORT_FIRST_TEMPLATES, turn_context)

        if plan.should_ask_question:
            return self._pick(INQUIRE_TEMPLATES, turn_context).format(topic=topic)

        if digest_context and digest_context.get("recommended_openers"):
            openers = digest_context["recommended_openers"]
            if openers and plan.speak_mode == "normal":
                return openers[0]

        if world_context:
            world_response = self._try_world_aware(
                user_message, plan, topic, turn_context, world_context
            )
            if world_response:
                return world_response

        return self._pick(NORMAL_TEMPLATES, turn_context).format(topic=topic)

    def _try_event_aware(
        self,
        user_message: str,
        plan: ActionPlan,
        topic: str,
        turn_context: Optional[Dict[str, Any]],
        ectx: Any,
    ) -> Optional[str]:
        has_unresolved = getattr(ectx, "has_unresolved", False)
        has_high_emotion = getattr(ectx, "has_high_emotion", False)
        should_follow_up = getattr(ectx, "should_follow_up", False)
        active_events = getattr(ectx, "active_events", [])

        if not active_events:
            return None

        top_event = active_events[0] if active_events else None
        event_title = ""
        if top_event:
            event_title = top_event.get("display_title", "") or top_event.get("title", "")[:15]

        if has_unresolved and plan.speak_mode in ("gentle_presence", "warm_respond", "warm_acknowledge"):
            return self._pick(EVENT_UNRESOLVED_TEMPLATES, turn_context).format(
                event_title=event_title or topic
            )

        if has_high_emotion and plan.speak_mode in ("comfort_only", "comfort_first", "gentle_presence"):
            return self._pick(EVENT_EMOTION_RECALL_TEMPLATES, turn_context).format(
                event_title=event_title or topic
            )

        continuation_likely = getattr(ectx, "continuation_likely", False)
        if continuation_likely and top_event:
            event_status = top_event.get("status", "")
            if event_status in ("open", "cooled"):
                if top_event.get("unresolved_score", 0) >= 0.4:
                    return self._pick(EVENT_UNRESOLVED_TEMPLATES, turn_context).format(
                        event_title=event_title or topic
                    )
                return self._pick(EVENT_FOLLOWUP_TEMPLATES, turn_context).format(
                    event_title=event_title or topic
                )
            if event_status == "resolved":
                return self._pick(EVENT_EMOTION_RECALL_TEMPLATES, turn_context).format(
                    event_title=event_title or topic
                )

        if should_follow_up and plan.speak_mode in ("gentle_presence", "warm_respond"):
            return self._pick(EVENT_FOLLOWUP_TEMPLATES, turn_context).format(
                event_title=event_title or topic
            )

        return None

    def _try_context_aware(
        self,
        user_message: str,
        plan: ActionPlan,
        topic: str,
        turn_context: Optional[Dict[str, Any]],
        ctx: Any,
    ) -> Optional[str]:
        if hasattr(ctx, "recent_comfort_count") and ctx.recent_comfort_count >= 2:
            if plan.should_comfort or plan.speak_mode in ("comfort_only", "comfort_first"):
                return self._pick(COMFORT_CONTINUE_TEMPLATES, turn_context)

        if hasattr(ctx, "last_assistant_speak_mode") and ctx.last_assistant_speak_mode:
            last_mode = ctx.last_assistant_speak_mode
            if last_mode in ("comfort_only", "comfort_first") and plan.speak_mode in ("comfort_only", "comfort_first"):
                return self._pick(EMOTION_CONTINUE_TEMPLATES, turn_context)

        if hasattr(ctx, "last_assistant_had_followup") and ctx.last_assistant_had_followup:
            if plan.speak_mode in ("gentle_presence", "warm_respond"):
                return self._pick(SELF_FOLLOWUP_TEMPLATES, turn_context)

        if hasattr(ctx, "recent_user_messages") and ctx.recent_user_messages:
            recent_msgs = ctx.recent_user_messages
            if len(recent_msgs) >= 2:
                prev_msg = recent_msgs[-2] if len(recent_msgs) >= 2 else ""
                if prev_msg and plan.speak_mode == "normal":
                    short_topic = prev_msg[:15]
                    return self._pick(CONTINUE_THREAD_TEMPLATES, turn_context).format(topic=short_topic)

        return None

    def _try_world_aware(
        self,
        user_message: str,
        plan: ActionPlan,
        topic: str,
        turn_context: Optional[Dict[str, Any]],
        wctx: Dict[str, Any],
    ) -> Optional[str]:
        wc_time = wctx.get("time", {})
        wc_ambient = wctx.get("ambient", {})
        wc_npcs = wctx.get("npcs", [])

        if wc_time.get("time_of_day") == "night" and plan.speak_mode in ("normal", "warm_respond", "gentle_presence"):
            return self._pick(WORLD_NIGHT_TEMPLATES, turn_context).format(topic=topic)

        wc_weather = wc_time.get("weather", "")
        if wc_weather in ("rainy", "stormy") and plan.speak_mode in ("normal", "warm_respond", "gentle_presence"):
            return self._pick(WORLD_RAIN_TEMPLATES, turn_context).format(topic=topic)

        if wc_npcs and plan.speak_mode in ("normal", "warm_respond"):
            nearby = [n for n in wc_npcs if n.get("is_nearby")]
            if nearby:
                npc_name = nearby[0].get("name", "某人")
                return self._pick(WORLD_NPC_NEARBY_TEMPLATES, turn_context).format(
                    npc_name=npc_name, topic=topic
                )

        wc_mood = wc_ambient.get("mood", "")
        if wc_mood and wc_mood not in ("neutral", "calm") and plan.speak_mode in ("normal", "warm_respond"):
            return self._pick(WORLD_AMBIENT_TEMPLATES, turn_context).format(
                ambient=wc_mood, topic=topic
            )

        return None

    def _try_tool_aware(
        self,
        user_message: str,
        plan: ActionPlan,
        tool_results: list,
        turn_context: Optional[Dict[str, Any]],
    ) -> Optional[str]:
        for tr in tool_results:
            d = tr.to_dict() if hasattr(tr, "to_dict") else tr
            if not isinstance(d, dict) or not d.get("success"):
                continue
            tool_name = d.get("tool_name", "")
            result = d.get("result")
            if tool_name == "time_tool" and isinstance(result, dict):
                world_time = result.get("world_time", "")
                real_time = result.get("real_time", "")
                if world_time:
                    return f"现在是{world_time}。"
                if real_time:
                    return f"现在的时间是{real_time}。"
            if tool_name == "memory_search_tool" and isinstance(result, dict):
                found = result.get("found", False)
                if found:
                    summary = result.get("summary", "")
                    if summary:
                        return f"我记得——{summary[:80]}"
                    return "嗯，我记得这件事。"
                return "我翻了翻记忆，没有找到相关的。"
            if tool_name == "world_state_tool" and isinstance(result, dict):
                location = result.get("location", "")
                weather = result.get("weather", "")
                npcs = result.get("nearby_npcs", [])
                parts = []
                if location:
                    parts.append(f"现在在{location}")
                if weather:
                    parts.append(f"天气{weather}")
                if npcs and isinstance(npcs, list):
                    names = [n if isinstance(n, str) else n.get("name", "") for n in npcs[:3]]
                    names = [n for n in names if n]
                    if names:
                        parts.append(f"附近有{', '.join(names)}")
                if parts:
                    return "。".join(parts) + "。"
        return None

    def _pick(self, templates: list, context: Optional[Dict[str, Any]] = None) -> str:
        if context and "turn_id" in context:
            idx = context["turn_id"] % len(templates)
        else:
            idx = 0
        return templates[idx]

    def _call_llm(self, request):
        if self._llm_router is not None:
            from the_new_world.llm.task_type import LLMTaskType
            return self._llm_router.generate(LLMTaskType.RESPONSE_GENERATION, request)

        if self._llm_provider is not None:
            return self._llm_provider.generate(request)

        from the_new_world.llm.base import LLMResponse
        return LLMResponse(content="", success=False, error="no llm provider or router")
