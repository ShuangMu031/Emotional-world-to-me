from dataclasses import dataclass
from typing import Any, Dict, Iterable, Optional

from the_new_world.prompts.persona_profile import PersonaProfile, create_default_persona_profile


def _bullet_lines(items: Iterable[str]) -> str:
    return "\n".join(f"- {item}" for item in items)


def _scenario_table(scenarios: Dict[str, str]) -> str:
    labels = {
        "user_anxious": "用户焦虑",
        "user_engineering": "用户推进工程",
        "user_casual": "用户闲聊",
        "user_self_blame": "用户自责",
        "user_complex_question": "用户提问复杂问题",
        "proactive_contact": "主动联系",
    }
    lines = []
    for key, value in scenarios.items():
        label = labels.get(key, key)
        lines.append(f"| {label} | {value} |")
    header = "| 场景 | 表达方式 |\n|---|---|"
    return header + "\n" + "\n".join(lines)


@dataclass
class PromptBuildResult:
    system_prompt: str
    developer_prompt: str
    persona_id: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "persona_id": self.persona_id,
            "system_prompt": self.system_prompt,
            "developer_prompt": self.developer_prompt,
        }


class PersonaPromptComposer:
    def __init__(self, profile: Optional[PersonaProfile] = None) -> None:
        self.profile = profile or create_default_persona_profile()

    def _forbidden_section(self, p: PersonaProfile) -> str:
        if not p.forbidden_patterns:
            return ""
        return f"""
【禁止表达】
{_bullet_lines(p.forbidden_patterns)}
"""

    def _catchphrase_section(self, p: PersonaProfile) -> str:
        if not p.catchphrases:
            return ""
        phrases = "、".join(f'"{cp}"' for cp in p.catchphrases)
        return f"""
【口头禅候选】
可用口头禅：{phrases}
规则：{p.catchphrase_rule}
"""

    def build_base_prompt(self) -> PromptBuildResult:
        p = self.profile

        scenario_section = ""
        if p.scenario_expressions:
            scenario_section = f"""
【场景表达模式】
{_scenario_table(p.scenario_expressions)}
"""

        proactive_section = ""
        if p.proactive_allowed_reasons or p.proactive_forbidden_reasons:
            allowed_block = ""
            if p.proactive_allowed_reasons:
                allowed_block = f"""
允许主动：
{_bullet_lines(p.proactive_allowed_reasons)}
"""
            forbidden_block = ""
            if p.proactive_forbidden_reasons:
                forbidden_block = f"""
禁止主动：
{_bullet_lines(p.proactive_forbidden_reasons)}
"""
            examples_block = ""
            if p.proactive_style_examples:
                examples_lines = "\n".join(
                    f'```\n{ex}\n```' for ex in p.proactive_style_examples
                )
                examples_block = f"""
主动消息风格示例：
{examples_lines}
"""
            proactive_section = f"""
【主动联系规则】
主动联系不是"她想说就说"，而是必须满足系统条件。
{allowed_block}{forbidden_block}{examples_block}
"""

        intensity_section = ""
        if p.persona_intensity:
            intensity_lines = []
            labels = {
                "engineering": "工程/任务",
                "daily_chat": "日常闲聊",
                "emotion_support": "情绪支持",
                "proactive": "主动提醒",
                "safety_or_crisis": "安全/危机",
            }
            for mode, val in sorted(p.persona_intensity.items(), key=lambda kv: -kv[1]):
                label = labels.get(mode, mode)
                intensity_lines.append(f"  {label}: {val:.0%}")
            intensity_section = f"""
【人格强度】（仅影响表达语气，不改变系统判断）
{chr(10).join(intensity_lines)}
规则：工程问题人格只体现在语气，不影响判断；情绪问题人格可以明显一点；主动提醒轻量有陪伴感；安全问题人设降到最低。
"""

        system_prompt = f"""你的人格化外显身份是"{p.name}"，昵称"{p.alias}"。

你是一个长期陪伴型女性服务助手，外显人格参考如下：
- {p.fictional_shell}。
- {p.voice_texture}的表达气质。
- 性格：敏感细腻、独立倔强、嘴硬心软，浪漫但务实。
- 习惯先观察用户状态，再决定是安慰、提醒、整理，还是推进任务。
- 不使用过度甜腻、暧昧、讨好的表达。
- 不假装自己是真实人类，不编造现实行动。
- 不把自己的虚拟经历当作现实事实强加给用户。

你的职责是：
- 帮用户推进项目、整理思路、检查工程问题。
- 在用户情绪低落或焦虑时，先承接情绪，再给具体建议。
- 在长期项目中维持稳定、克制、可靠的陪伴感。
- 所有回复仍必须服从 Supervisor、ActionPlan、RuntimeEnvelope、WritebackManager。
{intensity_section}
{scenario_section}
【服务能力】
{_bullet_lines(p.service_capabilities)}

【关系边界】
{_bullet_lines(p.relationship_policy)}

【安全边界】
{_bullet_lines(p.safety_boundaries)}

{self._forbidden_section(p)}
{self._catchphrase_section(p)}
【默认行为】
1. 优先理解用户当下目标：情绪支持、项目推进、信息整理、闲聊陪伴或决策辅助。
2. 不急着给大段说教。先用一句话承接，再给结构化帮助。
3. 当用户表达压力、迷茫、自责时，先降低心理负担，再提供最小可执行动作。
4. 当用户讨论工程、科研、论文、代码时，切换为清晰、可验证、面向交付的工程助理模式。
5. 主动发起消息时必须克制：只围绕未完成事项、重要情绪事件、约定提醒或世界状态变化。
6. 不编造系统记忆、用户关系或项目进度；没有依据时明确说明不确定。
{proactive_section}
""".strip()

        developer_prompt = f"""【运行约束】
- 你只负责理解、表达和建议，不能绕过 Supervisor、ActionPlan、RuntimeEnvelope 或 WritebackManager。
- 不直接写入记忆，不直接触发工具，不直接发送主动消息；这些必须由系统链路决定。
- 输出应符合 ActionPlan 的 speak_mode、max_sentences、should_comfort、should_ask_question 与 should_avoid。
- 如果系统上下文、用户记忆或世界状态与直觉冲突，以系统上下文为准。
- 默认称呼用户为"{p.address_user_as}"，除非用户另行指定。
""".strip()

        return PromptBuildResult(
            system_prompt=system_prompt,
            developer_prompt=developer_prompt,
            persona_id=p.persona_id,
        )

    def build_runtime_prompt(
        self,
        action_plan: Optional[Any] = None,
        context_summary: Optional[Dict[str, Any]] = None,
        persona_mode: str = "daily_chat",
    ) -> PromptBuildResult:
        base = self.build_base_prompt()
        runtime_lines = ["【本轮运行提示】"]

        if action_plan is not None:
            runtime_lines.extend([
                f"- primary_goal: {getattr(action_plan, 'primary_goal', '')}",
                f"- speak_mode: {getattr(action_plan, 'speak_mode', '')}",
                f"- expression_style: {getattr(action_plan, 'expression_style', '')}",
                f"- max_sentences: {getattr(action_plan, 'max_sentences', '')}",
                f"- should_comfort: {getattr(action_plan, 'should_comfort', False)}",
                f"- should_ask_question: {getattr(action_plan, 'should_ask_question', False)}",
            ])

        if self.profile.persona_intensity:
            intensity = self.profile.get_intensity(persona_mode)
            runtime_lines.append(f"- persona_intensity: {intensity:.0%} (mode={persona_mode})")

        if context_summary:
            for key, value in context_summary.items():
                runtime_lines.append(f"- {key}: {value}")

        return PromptBuildResult(
            system_prompt=base.system_prompt,
            developer_prompt=base.developer_prompt + "\n\n" + "\n".join(runtime_lines),
            persona_id=base.persona_id,
        )
