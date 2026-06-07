from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path


def load_events(path: str) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    events = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            events.append(json.loads(line))
    return events


def render_trace(events: list[dict], trace_id: str | None) -> str:
    if trace_id:
        events = [e for e in events if e.get("trace_id") == trace_id]
    if not events:
        return "(no events)"
    lines = []
    lines.append("=" * 60)
    lines.append(f"Trace: {events[0].get('trace_id', '?')[:36]}")
    lines.append("=" * 60)
    for e in events:
        name = e.get("name", "")
        node = e.get("node") or ""
        payload = e.get("payload") or {}
        indent = "  " if name.startswith("harness.node") else ""
        extra = ""
        if "route" in payload:
            extra = f" → route={payload['route']}"
        if "passed" in payload:
            extra = f" passed={payload['passed']}"
        if "tool_id" in payload:
            extra = f" tool={payload['tool_id']}"
        if "turn" in payload:
            extra = f" turn={payload['turn']}"
        lines.append(f"{indent}{name} [{node}]{extra}")
    lines.append("=" * 60)
    by_name = defaultdict(int)
    for e in events:
        by_name[e.get("name", "?")] += 1
    lines.append("Summary:")
    for k, v in sorted(by_name.items()):
        lines.append(f"  {k}: {v}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Visualize harness JSONL events")
    parser.add_argument(
        "--path",
        default="./logs/events.jsonl",
        help="events.jsonl path",
    )
    parser.add_argument("--trace", default=None, help="filter by trace_id")
    parser.add_argument("--last", type=int, default=1, help="show last N traces")
    args = parser.parse_args()
    events = load_events(args.path)
    if args.trace:
        print(render_trace(events, args.trace))
        return
    traces: list[str] = []
    seen = set()
    for e in reversed(events):
        tid = e.get("trace_id")
        if tid and tid not in seen:
            seen.add(tid)
            traces.append(tid)
        if len(traces) >= args.last:
            break
    for tid in reversed(traces):
        print(render_trace(events, tid))
        print()


if __name__ == "__main__":
    main()