"""C11.5 真实 API 基线采集脚本。

从 baseline/scenarios.json 读取 16 条样本，逐条调用真实 SiliconFlow，
将响应连同评分结果写到 baseline/v0_responses.json。

使用：
    .venv/bin/python scripts/collect_baseline_v0.py

依赖：
    .env 中需配置 SILICONFLOW_API_KEY 与 SILICONFLOW_BASE_URL。

输出：
    baseline/v0_responses.json — 后续任何 prompt/模型变更需重跑此脚本对比。
"""

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from dotenv import load_dotenv

from the_new_world.llm.base import LLMMessage, LLMRequest
from the_new_world.llm.llm_config import LLMConfig, TierModelConfig
from the_new_world.llm.task_type import LLMTaskType
from the_new_world.llm.tiered_provider import TieredProvider
from the_new_world.prompts.default_registry import default_prompt_registry
from the_new_world.quality.scoring import score_response, aggregate_scores


def _build_request(scenario: dict, prompt_registry) -> tuple:
    task = scenario.get("expected_task", "response_generation")
    user_text = scenario.get("user_message", "")

    if task == "emotion_insight":
        template = prompt_registry.get("emotion_insight")
        return (
            LLMTaskType.EMOTION_INSIGHT,
            LLMRequest(
                messages=[
                    LLMMessage(role="system", content=template.system),
                    LLMMessage(role="user", content=template.user.format(user_text=user_text)),
                ],
                response_format="json",
                metadata=dict(template.metadata_dict()),
            ),
        )

    if task == "context_check":
        template = prompt_registry.get("context_check")
        return (
            LLMTaskType.CONTEXT_CHECK,
            LLMRequest(
                messages=[
                    LLMMessage(role="system", content=template.system),
                    LLMMessage(
                        role="user",
                        content=template.user.format(
                            user_text=user_text,
                            pending_plans=0,
                            pending_followups=0,
                            idle_seconds="0s",
                        ),
                    ),
                ],
                response_format="json",
                metadata=dict(template.metadata_dict()),
            ),
        )

    if task == "proactive_response":
        template = prompt_registry.get("proactive_response")
        goal = scenario.get("proactive_goal", "gentle_check_in")
        system_text = template.system.format(persona_name="沈鹿溪", persona_alias="鹿溪")
        return (
            LLMTaskType.PROACTIVE_RESPONSE,
            LLMRequest(
                messages=[
                    LLMMessage(role="system", content=system_text),
                    LLMMessage(role="developer", content=template.developer),
                    LLMMessage(
                        role="user",
                        content=template.user.format(
                            action_goal=goal,
                            recent_context_summary="",
                            relationship_stage="acquaintance",
                            event_context_summary="",
                            world_context_summary="",
                            profile_context_summary="",
                            digest_context_summary="",
                        ),
                    ),
                ],
                metadata={"proactive_goal": goal, **template.metadata_dict()},
            ),
        )

    template = prompt_registry.get("response_builder")
    system_text = template.system.format(
        persona_name="沈鹿溪",
        persona_alias="鹿溪",
        persona_shell="密室逃脱NPC / 兼职配音演员",
        voice_texture="清亮但略带沙哑",
    )
    return (
        LLMTaskType.RESPONSE_GENERATION,
        LLMRequest(
            messages=[
                LLMMessage(role="system", content=system_text),
                LLMMessage(role="developer", content=template.developer),
                LLMMessage(
                    role="user",
                    content=template.user.format(
                        user_text=user_text,
                        action_goal="respond",
                        speak_mode="normal",
                        should_comfort="False",
                        should_ask_question="False",
                        recent_context_summary="",
                        event_context_summary="",
                        world_context_summary="",
                        profile_context_summary="",
                        tool_results_summary="",
                    ),
                ),
            ],
            metadata={**template.metadata_dict()},
        ),
    )


def main():
    env_path = REPO_ROOT / ".env"
    if env_path.exists():
        load_dotenv(env_path)

    base_url = os.environ.get("SILICONFLOW_BASE_URL", "")
    api_key = os.environ.get("SILICONFLOW_API_KEY", "")

    if not base_url or not api_key:
        print("[error] SILICONFLOW_BASE_URL or SILICONFLOW_API_KEY missing in .env")
        sys.exit(1)

    cfg = LLMConfig(
        provider="siliconflow",
        base_url=base_url,
        api_key_env="SILICONFLOW_API_KEY",
        timeout_seconds=int(os.environ.get("SF_TIMEOUT_SECONDS", "30")),
        cheap=TierModelConfig(
            model=os.environ.get("SF_MODEL_CHEAP", "Qwen/Qwen2.5-7B-Instruct"),
            temperature=0.3,
            max_tokens=400,
        ),
        standard=TierModelConfig(
            model=os.environ.get("SF_MODEL_STANDARD", "Qwen/Qwen2.5-72B-Instruct"),
            temperature=0.4,
            max_tokens=800,
        ),
        top=TierModelConfig(
            model=os.environ.get("SF_MODEL_TOP", "deepseek-ai/DeepSeek-V4-Flash"),
            temperature=0.5,
            max_tokens=1200,
        ),
    )

    tiered = TieredProvider(cfg)
    prompt_registry = default_prompt_registry()

    with (REPO_ROOT / "baseline" / "scenarios.json").open("r", encoding="utf-8") as f:
        suite = json.load(f)

    scenarios = suite["scenarios"]
    global_red_lines = suite.get("global_red_lines", [])
    prompt_manifest = prompt_registry.manifest()

    records = []
    scores = []

    for sc in scenarios:
        task_type, request = _build_request(sc, prompt_registry)
        t0 = time.monotonic()
        response = tiered.generate_for_task(task_type, request)
        latency_ms = round((time.monotonic() - t0) * 1000.0, 2)

        score = score_response(sc, response.content if response.success else "", global_red_lines)
        scores.append(score)

        records.append({
            "scenario": sc,
            "task_type": task_type.value,
            "success": response.success,
            "model": response.model,
            "actual_tier": response.raw.get("actual_tier", "") if response.raw else "",
            "fallback_tier_used": response.raw.get("fallback_tier_used", False) if response.raw else False,
            "retry_count": response.raw.get("retry_count", 0) if response.raw else 0,
            "retry_reasons": response.raw.get("retry_reasons", []) if response.raw else [],
            "error": response.error,
            "content": response.content,
            "latency_ms": latency_ms,
            "score": score.to_dict(),
        })

        status = "OK" if score.passed else "FAIL"
        print(f"[{status}] {sc['id']:<24} task={task_type.value:<22} latency={latency_ms:>7}ms")

    aggregate = aggregate_scores(scores)
    out = {
        "version": "v0",
        "collected_at": datetime.utcnow().isoformat() + "Z",
        "config": {
            "base_url": base_url,
            "cheap_model": cfg.cheap.model,
            "standard_model": cfg.standard.model,
            "top_model": cfg.top.model,
        },
        "prompt_manifest": prompt_manifest,
        "aggregate": aggregate,
        "records": records,
    }

    out_path = REPO_ROOT / "baseline" / "v0_responses.json"
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print()
    print(f"[saved] {out_path}")
    print(f"[aggregate] {json.dumps(aggregate, ensure_ascii=False)}")
    sys.exit(0 if aggregate["pass_rate"] >= 0.8 else 2)


if __name__ == "__main__":
    main()
