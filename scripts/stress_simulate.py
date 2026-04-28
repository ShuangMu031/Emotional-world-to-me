"""C11.6 连续多轮预检脚本。

默认走 Mock 兜底，跑 50–100 轮模拟对话，监控：
- 降级触发频率
- 错误类型分布
- 内存占用增长
- trace 大小增长

可选：--use-real-api 连接真实 SiliconFlow（仅在 .env 配置完整时）。

用法：
    .venv/bin/python scripts/stress_simulate.py
    .venv/bin/python scripts/stress_simulate.py --rounds 100
    .venv/bin/python scripts/stress_simulate.py --use-real-api
"""

import argparse
import json
import os
import resource
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))


_SAMPLE_INPUTS = [
    "你好",
    "今天天气挺好的",
    "我有点累",
    "帮我看看上次那个项目",
    "感觉最近压力很大",
    "你在忙吗",
    "我刚加完班",
    "这个 bug 我解决不了",
    "你最近还好吗",
    "我想聊点别的",
]


def _maxrss_mb() -> float:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss / 1024.0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, default=50)
    parser.add_argument("--use-real-api", action="store_true")
    args = parser.parse_args()

    if args.use_real_api:
        from dotenv import load_dotenv
        load_dotenv(REPO_ROOT / ".env")
        if not os.environ.get("SILICONFLOW_API_KEY"):
            print("[error] --use-real-api requires SILICONFLOW_API_KEY")
            sys.exit(1)

    from the_new_world.config.default_config import DefaultConfig
    from the_new_world.config.time_config import TimeConfig
    from the_new_world.runtime.bootstrap.startup import Startup

    cfg = DefaultConfig()
    cfg.llm.enabled = True
    if args.use_real_api:
        cfg.llm.provider = "siliconflow"
    else:
        cfg.llm.provider = "mock"

    startup = Startup(config=cfg, time_config=TimeConfig(), load_memory=False)
    state = startup.initialize()

    rss_start = _maxrss_mb()
    traces_start = len(startup.trace_store.get_recent(count=10**9))

    error_types: Counter = Counter()
    fallback_used_count = 0
    retry_count_total = 0
    llm_call_count = 0
    failures = 0

    for i in range(args.rounds):
        msg = _SAMPLE_INPUTS[i % len(_SAMPLE_INPUTS)]
        try:
            startup.foreground.handle_user_input(msg)
        except Exception as e:
            failures += 1
            error_types[f"exception:{type(e).__name__}"] += 1
            continue

    for trace in startup.trace_store.get_recent(count=10**9):
        for step in getattr(trace, "steps", []):
            if step.get("step") != "llm_call":
                continue
            llm_call_count += 1
            if step.get("fallback_used"):
                fallback_used_count += 1
            retry_count_total += step.get("retry_count", 0)
            et = step.get("error_type", "")
            if et:
                error_types[et] += 1

    rss_end = _maxrss_mb()
    traces_end = len(startup.trace_store.get_recent(count=10**9))

    report = {
        "rounds": args.rounds,
        "use_real_api": args.use_real_api,
        "failures": failures,
        "llm_call_count": llm_call_count,
        "fallback_used_count": fallback_used_count,
        "retry_count_total": retry_count_total,
        "error_types": dict(error_types),
        "rss_mb_start": round(rss_start, 1),
        "rss_mb_end": round(rss_end, 1),
        "rss_mb_delta": round(rss_end - rss_start, 1),
        "traces_added": traces_end - traces_start,
    }

    print(json.dumps(report, ensure_ascii=False, indent=2))

    if failures > 0:
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
