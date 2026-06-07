from __future__ import annotations

from harness.capabilities.loader import load_capabilities
from harness.capabilities.schema import CapabilitiesDocument
from harness.skills.registry import SkillRegistry
from harness.tools.registry import ToolRegistry


def build_tool_catalog_text(
    tools: ToolRegistry,
    doc: CapabilitiesDocument | None = None,
) -> str:
    doc = doc or load_capabilities()
    lines = ["## Registered tools (tool_id must match exactly)"]
    enabled = {t.id for t in doc.tools if t.enabled}
    for tid in tools.list_ids():
        if tid not in enabled and enabled:
            continue
        meta = tools.get_meta(tid) or {}
        desc = meta.get("description", "")
        lines.append(f"- **{tid}**: {desc}")
        if tid == "obsidian_search":
            lines.append('  args: {"query": "<search text>", "top_k": 5}')
        elif tid == "mysql_query":
            lines.append('  args: {"sql": "SELECT ..."} (read-only SELECT only)')
        elif tid == "ping":
            lines.append('  args: {"message": "..."}')
    return "\n".join(lines)


def build_skill_catalog_text(
    skills: SkillRegistry,
    doc: CapabilitiesDocument | None = None,
) -> str:
    doc = doc or load_capabilities()
    lines = ["## Registered skills / workers (worker_id must match)"]
    for s in doc.skills:
        if not s.enabled:
            continue
        if skills.get(s.id) is None:
            continue
        lines.append(f"- **{s.id}**: {s.description}")
    return "\n".join(lines)