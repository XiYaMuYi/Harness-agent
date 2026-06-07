from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

from harness.capabilities.schema import (
    CapabilitiesDocument,
    SkillCapabilitySpec,
    ToolCapabilitySpec,
)

_ENV_PATTERN = re.compile(r"\$\{([^}]+)\}")


def default_capabilities_path() -> Path:
    env = os.getenv("HARNESS_CAPABILITIES_PATH")
    if env:
        return Path(env)
    # repo root: harness/capabilities/loader.py -> parents[2] = project root
    root = Path(__file__).resolve().parents[2]
    return root / "config" / "capabilities.yaml"


def _resolve_value(value: Any) -> Any:
    if isinstance(value, str):
        def repl(m: re.Match[str]) -> str:
            key = m.group(1)
            return os.getenv(key, "")

        return _ENV_PATTERN.sub(repl, value)
    if isinstance(value, dict):
        return {k: _resolve_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve_value(v) for v in value]
    return value


def load_capabilities(path: Path | None = None) -> CapabilitiesDocument:
    p = path or default_capabilities_path()
    if not p.exists():
        return CapabilitiesDocument(version="0", tools=[], skills=[])

    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    tools: list[ToolCapabilitySpec] = []
    for item in raw.get("tools") or []:
        if not item.get("id"):
            continue
        tools.append(
            ToolCapabilitySpec(
                id=item["id"],
                module=item["module"],
                description=item.get("description", ""),
                enabled=bool(item.get("enabled", True)),
                requires_sandbox=bool(item.get("requires_sandbox", False)),
                plan_markers=list(item.get("plan_markers") or []),
                config=_resolve_value(item.get("config") or {}),
            )
        )

    skills: list[SkillCapabilitySpec] = []
    for item in raw.get("skills") or []:
        if not item.get("id"):
            continue
        skills.append(
            SkillCapabilitySpec(
                id=item["id"],
                module=item["module"],
                description=item.get("description", ""),
                enabled=bool(item.get("enabled", True)),
                plan_markers=list(item.get("plan_markers") or []),
                config=_resolve_value(item.get("config") or {}),
            )
        )

    return CapabilitiesDocument(
        version=str(raw.get("version", "1.0")),
        tools=tools,
        skills=skills,
    )