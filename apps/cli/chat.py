from __future__ import annotations

import argparse
import asyncio
import sys

from harness.debug_state import format_session_memory, format_state_snapshot
from harness.runtime import HarnessRuntime


async def run_chat(session_id: str | None, verbose: bool) -> None:
    rt = HarnessRuntime(console_events=verbose)
    sid = session_id or await rt.create_session()
    print(f"Harness 多轮对话 (session={sid})")
    print(
        "命令: /quit | /trace 上轮事件 | /memory Session库 | /state 上轮终态 | "
        "/tool ping | /worker echo_worker 测试"
    )
    last_events: list = []
    last_state: dict | None = None
    while True:
        try:
            line = input("\n你> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见。")
            break
        if not line:
            continue
        if line in ("/quit", "/exit"):
            break
        if line == "/trace":
            for ev in last_events:
                print(f"  [{ev.get('name')}] node={ev.get('node')} {ev.get('payload')}")
            continue
        if line == "/memory":
            msgs = await rt.memory.get_messages(sid)
            print(format_session_memory(msgs))
            continue
        if line.startswith("/state"):
            if not last_state:
                print("(尚无上一轮 run，先发一条消息)")
                continue
            full = line.strip() == "/state full"
            print(format_state_snapshot(last_state, full=full))
            continue
        result = await rt.turn(sid, line)
        last_events = result.events
        last_state = result.state_snapshot
        route = result.chosen_route or "?"
        print(f"\n助手> {result.assistant_message}")
        print(
            f"  (route={route}, steps={result.step_count}, "
            f"trace={result.trace_id[:8]}…, halt={result.halt_reason})"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Harness interactive chat")
    parser.add_argument("--session", default=None, help="Existing session UUID")
    parser.add_argument("-v", "--verbose", action="store_true", help="Print harness events")
    args = parser.parse_args()
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(run_chat(args.session, args.verbose))


if __name__ == "__main__":
    main()