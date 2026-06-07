"""Interactive CLI with run visualization."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from harness.runtime import HarnessRuntime


def _print_banner() -> None:
    print("=" * 60)
    print("  Harness-agent 主管运行时 (v1)")
    print("  命令: /quit 退出 | /trace 显示上轮 trace | /tool 调用 ping")
    print("=" * 60)


def _visualize_turn(result) -> None:
    print("\n" + "-" * 60)
    print(f"  trace_id: {result.trace_id[:8]}...")
    print(f"  route:    {result.route}")
    if result.halt_reason:
        print(f"  halt:     {result.halt_reason}")
    print(f"  steps:    {result.final_state.get('control', {}).get('step_count')}")
    print("-" * 60)
    print("【助手】")
    print(result.message)
    print("\n【运行事件】")
    for ev in result.events:
        t = ev.get("type", "?")
        p = ev.get("payload", {})
        extra = ""
        if "node" in p:
            extra = f" node={p['node']}"
        elif "tool_id" in p:
            extra = f" tool={p['tool_id']}"
        elif "turn" in p:
            extra = f" turn={p['turn']}"
        print(f"  · {t}{extra}")
    plan_steps = result.final_state.get("plan", {}).get("plan_steps", [])
    if plan_steps:
        print("\n【Plan】")
        for s in plan_steps:
            print(f"  - {s}")
    tools = result.final_state.get("act", {}).get("tool_calls", [])
    if tools:
        print("\n【Tool calls】")
        print(json.dumps(tools, ensure_ascii=False, indent=2))
    print("-" * 60 + "\n")


async def _chat_loop() -> None:
    rt = HarnessRuntime()
    session_id = await rt.create_session()
    print(f"session_id: {session_id}\n")
    last_result = None
    while True:
        try:
            user = input("你> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见。")
            break
        if not user:
            continue
        if user == "/quit":
            break
        if user == "/trace" and last_result:
            print(json.dumps(last_result.events, ensure_ascii=False, indent=2))
            continue
        last_result = await rt.turn(session_id, user)
        _visualize_turn(last_result)


def main() -> None:
    parser = argparse.ArgumentParser(description="Harness agent CLI")
    parser.add_argument("--once", type=str, help="Single message then exit")
    parser.add_argument("--session", type=str, default=None)
    args = parser.parse_args()

    if args.once:
        async def once():
            rt = HarnessRuntime()
            sid = args.session or await rt.create_session()
            r = await rt.turn(sid, args.once)
            _visualize_turn(r)
            return sid

        asyncio.run(once())
        return

    asyncio.run(_chat_loop())


if __name__ == "__main__":
    main()