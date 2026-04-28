import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from the_new_world.runtime.bootstrap.startup import Startup


def main():
    print("=== The New World - Cycle 2 Enhanced Demo ===\n")

    startup = Startup()
    state = startup.initialize()
    fg = startup.foreground

    print(f"System initialized. Session: {state.session.session_id}")
    print(f"Modules: {startup.supervisor.router.list_modules()}")
    print()

    test_inputs = [
        ("今天天气不错", "随意输入 → normal 节奏"),
        ("我好难过啊，感觉什么都不顺", "情绪输入 → comfort 策略"),
        ("你在吗？我想问你一个问题", "提问输入 → inquire 策略"),
        ("还是很难受", "连续情绪 → 升级处理"),
        ("昨天我去了公园，看到了好多花", "事件叙事 → respond"),
        ("嗯", "短回复 → normal"),
    ]

    for msg, desc in test_inputs:
        print(f"[User] {msg}  ({desc})")
        result = fg.handle_user_input(msg)
        plan = result["action_plan"]
        print(f"[System] {result['message']}")
        print(f"  -> goal={plan['primary_goal']}, strategy={plan['response_strategy']}, priority={plan['emotion_priority']}")
        print(f"  -> speak_mode={plan['speak_mode']}, max_sentences={plan['max_sentences']}, pause={plan['should_pause']}")
        print(f"  -> comfort={plan['should_comfort']}, followup={plan['allow_followup']}, hook={plan['followup_hook']}")
        print(f"  -> emotion={state.emotion_state.current_emotion.value}/{state.emotion_state.intensity:.2f}")
        print()

    wb = startup.trace_store.get_latest_whitebox()
    if wb:
        print("=== Latest Whitebox Trace ===")
        wb_dict = wb.to_dict()
        for key, val in wb_dict.items():
            if key == "module_judgments":
                print(f"  {key}:")
                for m in val:
                    print(f"    - {m['layer']}: {m['content'].get('judgment', '?')} (conf={m['content'].get('confidence', '?')})")
            elif isinstance(val, dict) and "content" in val:
                print(f"  {key}: {val['content']}")
            else:
                print(f"  {key}: {val}")
        print(f"  duration_ms: {wb.duration_ms:.1f}")

    print("\n=== Demo Complete ===")


if __name__ == "__main__":
    main()
