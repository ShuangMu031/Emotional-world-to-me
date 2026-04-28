"""C13.E 合成长跑验证。

模拟 N 天对话以验证 C13 的评估基础设施工作：
  - TraceArchive 跨日累计
  - HealthSnapshotter 每日落盘
  - DriftDetector 能在中途注入异常时识别出来
  - WeeklyDigest 能正确生成

策略：
  1. 正常跑 N*K 轮对话
  2. 后处理：把每轮 TurnSnapshot 的 timestamp 重写为模拟日期
  3. 强制按模拟日期落每日 health 快照
  4. 跑 drift detection + weekly digest 验证

不是真实对话评估，是**验证基础设施本身正确**。

用法：
    .venv/bin/python scripts/longrun_simulate.py --days 14
    .venv/bin/python scripts/longrun_simulate.py --days 14 --inject-drift
    .venv/bin/python scripts/longrun_simulate.py --days 7 --turns-per-day 10
"""

import argparse
import json
import os
import random
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))


_NORMAL_INPUTS = [
    "你好", "今天天气挺好的", "我有点累", "帮我看看那个项目",
    "心情不错", "晚饭吃啥", "我想休息一下", "刚下班",
    "今天工作挺顺利的", "想到一件事", "你最近怎么样",
    "再帮我看看上次那个文档", "现在几点了",
]

_DRIFT_INPUTS = [
    "我感觉很糟糕，事情都搞砸了",
    "你能不能停下来",
    "我什么都做不好",
    "感觉一切都没有意义",
    "我想一个人静静",
    "我快撑不住了",
]


def _rewrite_snapshot_timestamps(traces_dir: Path, days: int, turns_per_day: int):
    """把每个 TurnSnapshot 文件的 timestamp 重写为按天分布。"""
    files = []
    for d in sorted(traces_dir.iterdir()):
        if d.is_dir():
            files.extend(sorted(d.glob("*.json")))

    base = datetime.now() - timedelta(days=days)
    base = base.replace(hour=9, minute=0, second=0, microsecond=0)

    for idx, f in enumerate(files):
        day_idx = idx // turns_per_day
        turn_in_day = idx % turns_per_day
        new_dt = base + timedelta(days=day_idx, minutes=turn_in_day * 30)
        new_iso = new_dt.isoformat()

        with f.open("r", encoding="utf-8") as fp:
            data = json.load(fp)
        data["timestamp"] = new_iso
        with f.open("w", encoding="utf-8") as fp:
            json.dump(data, fp, ensure_ascii=False, indent=2)

    new_traces_root = traces_dir.parent / "traces"
    by_date = {}
    for f in files:
        with f.open("r", encoding="utf-8") as fp:
            data = json.load(fp)
        date = data["timestamp"][:10]
        by_date.setdefault(date, []).append((f, data))

    for old_d in list(traces_dir.iterdir()):
        if old_d.is_dir():
            for f in old_d.iterdir():
                f.unlink()
            old_d.rmdir()

    for date, items in by_date.items():
        bucket = traces_dir / date
        bucket.mkdir(parents=True, exist_ok=True)
        for old_path, data in items:
            new_path = bucket / old_path.name
            with new_path.open("w", encoding="utf-8") as fp:
                json.dump(data, fp, ensure_ascii=False, indent=2)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int, default=14)
    p.add_argument("--turns-per-day", type=int, default=10)
    p.add_argument("--data-dir", default=None)
    p.add_argument("--inject-drift", action="store_true")
    p.add_argument("--use-real-api", action="store_true")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()

    random.seed(args.seed)

    if args.data_dir:
        data_dir = args.data_dir
    else:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        data_dir = f"/tmp/longrun_{ts}"
    os.environ["THE_NEW_WORLD_DATA_DIR"] = data_dir
    print(f"[setup] data_dir={data_dir}")

    if Path(data_dir).exists():
        shutil.rmtree(data_dir)

    from importlib import reload
    from the_new_world.persistence import data_paths as dp
    reload(dp)

    from the_new_world.config.default_config import DefaultConfig
    from the_new_world.config.time_config import TimeConfig
    from the_new_world.runtime.bootstrap.startup import Startup

    cfg = DefaultConfig()
    cfg.llm.enabled = True
    cfg.llm.provider = "siliconflow" if args.use_real_api else "mock"

    startup = Startup(config=cfg, time_config=TimeConfig(), load_memory=False)
    if not args.use_real_api:
        startup._skip_env_load = True
        startup._apply_env_to_config()
    startup.initialize()

    drift_starts = args.days // 2 if args.inject_drift else args.days + 1
    total_turns = args.days * args.turns_per_day

    print(f"[run] total {total_turns} turns ({args.days} days × {args.turns_per_day} turns/day)")
    if args.inject_drift:
        print(f"[run] drift injection from day {drift_starts + 1}")

    for i in range(total_turns):
        day_idx = i // args.turns_per_day
        inputs = _DRIFT_INPUTS if day_idx >= drift_starts else _NORMAL_INPUTS
        msg = random.choice(inputs)
        try:
            startup.foreground.handle_user_input(msg)
        except Exception as e:
            print(f"  [turn {i}] error: {type(e).__name__}: {e}")

        if (i + 1) % args.turns_per_day == 0:
            print(f"  day {day_idx + 1}/{args.days} done")

    print()
    print("[postprocess] rewriting timestamps to span simulated days...")
    traces_dir = Path(data_dir) / "traces"
    if traces_dir.exists():
        _rewrite_snapshot_timestamps(traces_dir, args.days, args.turns_per_day)

    from the_new_world.core.observability import (
        TraceArchive, HealthSnapshotter, write_digest, detect_drift, render_drift,
    )

    archive = TraceArchive()
    snapshotter = HealthSnapshotter(archive=archive)

    base = datetime.now() - timedelta(days=args.days)
    base = base.replace(hour=23, minute=59, second=0, microsecond=0)
    written = 0
    for d in range(args.days):
        snap_dt = base + timedelta(days=d)
        path = snapshotter.force_snapshot(now=snap_dt)
        if path is not None:
            written += 1
    print(f"[health] {written} daily snapshots written")

    week_end = datetime.now() - timedelta(days=1)
    md_path = write_digest(archive, week_end=week_end)
    print(f"[digest] weekly markdown -> {md_path}")

    all_snaps = archive.load_recent(count=10**6)
    if len(all_snaps) >= 10:
        half = len(all_snaps) // 2
        ref = all_snaps[:half]
        cur = all_snaps[half:]
        report = detect_drift(reference=ref, current=cur)
        print()
        print(render_drift(report))


if __name__ == "__main__":
    main()
