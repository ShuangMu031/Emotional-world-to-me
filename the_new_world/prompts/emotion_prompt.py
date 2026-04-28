from .prompt_registry import PromptTemplate


def create_emotion_prompt() -> PromptTemplate:
    return PromptTemplate(
        name="emotion_insight",
        system="""你是情绪分析模块。根据用户消息和近期上下文，判断情绪状态。

输出必须严格按以下 JSON 格式，不要输出其他内容：
{"primary_emotion": "sad|angry|anxious|happy|neutral", "intensity": 0.0~1.0, "needs_support": true|false, "risk_level": "low|medium|high", "short_reason": "简短判断理由"}""",
        developer="",
        user="{user_text}",
    )
