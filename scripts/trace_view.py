"""C12 命令行 trace 浏览器。

用法：
    .venv/bin/python scripts/trace_view.py                    # 列出最近 20 条
    .venv/bin/python scripts/trace_view.py --last 5           # 最近 5 条 brief
    .venv/bin/python scripts/trace_view.py --turn 142         # 特定 turn 的 detailed
    .venv/bin/python scripts/trace_view.py --turn 142 --explain   # 加上人话解释
    .venv/bin/python scripts/trace_view.py --turn 142 --llm-only  # 只看 LLM 调用
    .venv/bin/python scripts/trace_view.py --bad              # 列出坏样本
    .venv/bin/python scripts/trace_view.py --bad --tag fallback_used   # 某类坏样本

数据源：默认 .data/traces/ 与 .data/bad_cases/，可用 --root 改。
"""

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from the_new_world.core.observability import (
    BadCaseArchiver,
    TraceArchive,
    TurnFilter,
    apply_filter,
    compute_health,
    explain,
    render_brief,
    render_detailed,
    render_diff,
    render_health,
    render_llm_only,
)


def _print_one(snap, llm_only: bool, brief: bool, with_explain: bool):
    if brief:
        print(render_brief(snap))
        return
    if llm_only:
        print(render_llm_only(snap))
    else:
        print(render_detailed(snap))
    if with_explain:
        print()
        print("--- 决策解释（中文）---")
        print(explain(snap))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", default=None, help="trace 根目录（默认 .data/traces）")
    p.add_argument("--bad-root", default=None, help="坏样本根目录（默认 .data/bad_cases）")
    p.add_argument("--last", type=int, default=None, help="最近 N 条")
    p.add_argument("--turn", type=int, default=None, help="特定 turn_id")
    p.add_argument("--llm-only", action="store_true", help="只渲染 LLM 调用")
    p.add_argument("--explain", action="store_true", help="加上中文解释")
    p.add_argument("--bad", action="store_true", help="模式：列出坏样本")
    p.add_argument("--tag", default=None, help="筛某类坏样本 tag")
    p.add_argument("--metrics", action="store_true", help="模式：跨 turn 健康看板")
    p.add_argument("--diff", nargs=2, type=int, metavar=("A", "B"),
                   help="对比两个 turn_id（例: --diff 142 144）")
    p.add_argument("--since", default=None, help="过滤 since timestamp（ISO，如 2026-04-29T00:00）")
    p.add_argument("--until", default=None, help="过滤 until timestamp")
    p.add_argument("--source", default=None, help="过滤 envelope_source（user_input/proactive/...）")
    p.add_argument("--only-emit", action="store_true", help="只看实际发声的 turn")
    args = p.parse_args()

    archive = TraceArchive(root=args.root)

    if args.diff:
        a_id, b_id = args.diff
        snap_a = archive.load_by_turn_id(a_id)
        snap_b = archive.load_by_turn_id(b_id)
        if snap_a is None or snap_b is None:
            print(f"找不到 turn {a_id} 或 {b_id}")
            sys.exit(1)
        print(render_diff(snap_a, snap_b))
        return

    if args.metrics:
        snaps = archive.load_recent(count=10**6)
        f = TurnFilter(
            since_ts=args.since, until_ts=args.until,
            source=args.source,
            only_emit=True if args.only_emit else None,
            tag=args.tag,
        )
        snaps = apply_filter(snaps, f)
        m = compute_health(snaps)
        print(render_health(m))
        return

    if args.bad:
        archiver = BadCaseArchiver(root=args.bad_root)
        files = archiver.list_recent(count=20, tag=args.tag)
        if not files:
            tag_msg = f"（tag={args.tag}）" if args.tag else ""
            print(f"没有找到坏样本{tag_msg}。")
            return
        for f in files:
            snap = archive.load_by_path(f)
            print(render_brief(snap))
        return

    if args.turn is not None:
        snap = archive.load_by_turn_id(args.turn)
        if snap is None:
            print(f"找不到 turn={args.turn} 的 trace。")
            sys.exit(1)
        _print_one(snap, args.llm_only, brief=False, with_explain=args.explain)
        return

    n = args.last if args.last is not None else 20
    snaps = archive.load_recent(count=n if not (args.since or args.until or args.source) else 10**6)
    if (args.since or args.until or args.source or args.tag or args.only_emit):
        f = TurnFilter(
            since_ts=args.since, until_ts=args.until,
            source=args.source, tag=args.tag,
            only_emit=True if args.only_emit else None,
        )
        snaps = apply_filter(snaps, f)
        snaps = snaps[-n:]
    if not snaps:
        print("(没有 trace)")
        return
    if args.last is not None and args.last == 1:
        _print_one(snaps[-1], args.llm_only, brief=False, with_explain=args.explain)
        return
    for s in snaps:
        print(render_brief(s))


if __name__ == "__main__":
    main()
