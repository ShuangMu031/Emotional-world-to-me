import sys
from typing import Any, Dict, List, Optional

from the_new_world.runtime.bootstrap.startup import Startup
from the_new_world.runtime.background.background_loop import BackgroundLoop
from the_new_world.runtime.foreground.foreground_loop import ForegroundLoop
from the_new_world.core.state.runtime_state import RuntimeState


class InteractiveCLI:
    def __init__(self) -> None:
        startup = Startup(load_memory=False)
        startup.initialize()
        self._state: RuntimeState = startup.state
        self._foreground: ForegroundLoop = startup.foreground
        self._background: Optional[BackgroundLoop] = startup.background
        self._orchestrator = startup.orchestrator
        self._trace_store = startup.trace_store
        self._debug: bool = False
        self._step_mode: bool = False
        self._step_pending_msg: str = ""
        self._step_cursor: int = 0
        self._running: bool = True

        self._step_labels: List[str] = [
            "[1] envelope created",
            "[2] context assembled",
            "[3] action plan produced",
            "[4] response built",
            "[5] writeback committed",
            "[6] trace closed",
        ]

    def run(self) -> None:
        print("=" * 60)
        print("  the_new_world  v0.4.0-cycle10-alpha")
        print("  沈鹿溪 · 交互式对话终端")
        print()
        print("  输入文本 → 对话")
        print("  命令以 / 开头，输入 /help 查看所有命令")
        print("=" * 60)
        print()

        self._print_prompt()

        while self._running:
            try:
                line = input().strip()
            except (EOFError, KeyboardInterrupt):
                print("\n鹿溪：下次见。")
                break

            if not line:
                self._print_prompt()
                continue

            if line.startswith("/"):
                self._handle_command(line)
            else:
                self._handle_chat(line)

    def _print_prompt(self) -> None:
        try:
            sys.stdout.write("你：")
            sys.stdout.flush()
        except Exception:
            pass

    def _handle_command(self, line: str) -> None:
        parts = line.split(maxsplit=1)
        cmd = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ""

        handlers = {
            "/help": self._cmd_help,
            "/exit": self._cmd_exit,
            "/tick": self._cmd_tick,
            "/trace": self._cmd_trace,
            "/state": self._cmd_state,
            "/memory": self._cmd_memory,
            "/pending": self._cmd_pending,
            "/debug": self._cmd_debug,
            "/step": self._cmd_step,
            "/next": self._cmd_next,
        }

        handler = handlers.get(cmd)
        if handler:
            handler(args)
        else:
            print(f"未知命令: {cmd}，输入 /help 查看可用命令")

        if self._running and not self._step_pending_msg:
            self._print_prompt()

    def _handle_chat(self, message: str) -> None:
        if self._step_mode:
            self._step_pending_msg = message
            self._step_cursor = 0
            self._step_next()
        else:
            result = self._foreground.handle_user_input(message)
            self._print_response(result)

    def _print_response(self, result: Dict[str, Any]) -> None:
        if result.get("should_emit"):
            print(f"鹿溪：{result['message']}")

        if self._debug:
            self._print_debug_info(result)

    def _print_debug_info(self, result: Dict[str, Any]) -> None:
        execution = result.get("execution_summary", {})
        print()
        print("  [debug]")
        if execution:
            ctx = execution.get("context_layers", {})
            dec = execution.get("decision", {})
            print(f"  context: recent={ctx.get('recent')}, event={ctx.get('event')}, world={ctx.get('world')}")
            print(f"  plan: primary_goal={dec.get('primary_goal')}, strategy={dec.get('strategy')}, can_speak={dec.get('can_speak')}")
            wb = execution.get("writeback", {})
            print(f"  writeback: user_memory={wb.get('user_memory_written')}, assistant_memory={wb.get('assistant_memory_written')}, events_extracted={wb.get('events_extracted')}")
        print(f"  trace: ORCHESTRATOR_USER_INPUT")
        action_plan = result.get("action_plan", {})
        steps = action_plan.get("planned_steps") if isinstance(action_plan, dict) else []
        if steps:
            print("  [steps]")
            for s in steps:
                print(f"  {s.get('action_type', '?')} → {s.get('status', '?')}")
        print()

    def _cmd_help(self, args: str) -> None:
        print()
        print("可用命令：")
        print("  /help          显示此帮助")
        print("  /exit          退出")
        print("  /tick          手动触发后台 tick")
        print("  /trace         查看最近 trace")
        print("  /state         查看 RuntimeState 摘要")
        print("  /memory        查看短期记忆摘要")
        print("  /pending       查看等待中的 followups / outbound candidates")
        print("  /debug on|off  开关白盒调试输出")
        print("  /step on|off   开关逐步执行模式")
        print("  /next          逐步模式下，执行下一步")
        print()

    def _cmd_exit(self, args: str) -> None:
        print("鹿溪：下次见。")
        self._running = False

    def _cmd_tick(self, args: str) -> None:
        if self._background is None:
            print("后台循环未启动")
            return
        results = self._background.tick_once()
        proactive_count = len(results)
        print(f"tick 完成。主动触发: {proactive_count}")

        for r in results:
            if r.should_emit and r.response_message:
                print(f"鹿溪（主动）：{r.response_message}")

    def _cmd_trace(self, args: str) -> None:
        traces = self._trace_store.get_recent(5)
        print()
        print("--- 最近 trace ---")
        if not traces:
            print("(无记录)")
        for t in reversed(traces):
            depth = getattr(t, 'depth', 0)
            depth_prefix = "  " * depth
            parent = getattr(t, 'parent_trace_id', None)
            print(f"{depth_prefix}[{t.event_type}] steps={len(t.steps)} result={t.result}")
            if parent:
                print(f"  parent={parent[:12]}...")
        print(f"trace_depth: {self._trace_store.trace_depth}")
        print()

    def _cmd_state(self, args: str) -> None:
        s = self._state
        print()
        print("--- RuntimeState 摘要 ---")
        print(f"session_id: {s.session.session_id}")
        print(f"turn_id: {s.clock.logical.turn_id}")
        print(f"last_speaker: {s.session.last_speaker}")
        print(f"consecutive_assistant_turns: {s.session.consecutive_assistant_turns}")
        print(f"assistant_proactive_streak: {s.session.assistant_proactive_streak}")
        print(f"recent_proactive_count: {s.session.recent_proactive_count}")
        print(f"last_user_end_signal: {s.session.last_user_end_signal}")
        print(f"emotion: {s.emotion_state.current_emotion.value} ({s.emotion_state.current_intensity:.2f})")
        print(f"relationship_stage: {s.relationship_tracker.snapshot.relationship_stage}")
        print(f"trust_level: {s.relationship_tracker.snapshot.trust_level:.2f}")
        print(f"active_ltm_count: {s.profile_state.active_ltm_count}")
        if s.session.last_assistant_message_at:
            idle = s.session.seconds_since_assistant_message()
            print(f"seconds_since_assistant: {idle:.0f}s")
        print()

    def _cmd_memory(self, args: str) -> None:
        print()
        print("--- 短期记忆摘要 ---")
        user_msgs = self._state.short_term_memory.get_latest_user(5)
        assistant_msgs = self._state.short_term_memory.get_latest_assistant(5)
        print(f"用户消息 ({len(user_msgs)}):")
        for m in user_msgs:
            print(f"  [{m.speaker}] {m.message[:80]}")
        print(f"助手消息 ({len(assistant_msgs)}):")
        for m in assistant_msgs:
            print(f"  [{m.speaker}] {m.message[:80]}")
        print()

    def _cmd_pending(self, args: str) -> None:
        print()
        print("--- Pending ---")
        followups = self._state.plan_state.pending_followups
        outbounds = self._state.plan_state.outbound_candidates
        print(f"pending_followups: {len(followups)}")
        for f in followups:
            if hasattr(f, 'hook_type'):
                print(f"  hook_type={f.hook_type} reason={getattr(f, 'reason', '?')[:60]}")
            else:
                print(f"  {f}")
        print(f"outbound_candidates: {len(outbounds)}")
        for c in outbounds:
            if hasattr(c, 'proactive_goal'):
                print(f"  type={getattr(c, 'source_type', '?')} goal={getattr(c, 'proactive_goal', '?')} reason={getattr(c, 'reason', '?')[:60]}")
            elif isinstance(c, dict):
                print(f"  type={c.get('type', '?')} goal={c.get('proactive_goal', '?')} reason={c.get('reason', '?')[:60]}")
            else:
                print(f"  {c}")
        print()

    def _cmd_debug(self, args: str) -> None:
        if args.lower() == "on":
            self._debug = True
            print("白盒调试输出：开启")
        elif args.lower() == "off":
            self._debug = False
            print("白盒调试输出：关闭")
        else:
            print("用法：/debug on|off")

    def _cmd_step(self, args: str) -> None:
        if args.lower() == "on":
            self._step_mode = True
            self._step_pending_msg = ""
            self._step_cursor = 0
            print("逐步模式：开启。每轮执行后需用 /next 继续。")
        elif args.lower() == "off":
            self._step_mode = False
            self._step_pending_msg = ""
            print("逐步模式：关闭。恢复常规对话。")
        else:
            print("用法：/step on|off")

    def _cmd_next(self, args: str) -> None:
        if not self._step_mode:
            print("逐步模式未开启。用 /step on 开启。")
            return
        if not self._step_pending_msg:
            print("没有待推进的步骤。请先输入一条消息。")
            return
        self._step_next()

    def _step_next(self) -> None:
        if not self._step_pending_msg:
            return

        total_steps = len(self._step_labels)

        if self._step_cursor < total_steps - 1:
            print(self._step_labels[self._step_cursor])
            self._step_cursor += 1
        elif self._step_cursor == total_steps - 1:
            print(self._step_labels[self._step_cursor])
            msg = self._step_pending_msg
            self._step_pending_msg = ""
            self._step_cursor = 0
            result = self._foreground.handle_user_input(msg)
            self._print_response(result)
        else:
            self._step_pending_msg = ""

        if self._running and not self._step_pending_msg:
            self._print_prompt()
