from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolCapabilitySpec:
    id: str
    module: str
    description: str = ""
    enabled: bool = True
    requires_sandbox: bool = False
    plan_markers: list[str] = field(default_factory=list)
    config: dict[str, Any] = field(default_factory=dict)


@dataclass
class SkillCapabilitySpec:
    id: str
    module: str
    description: str = ""
    enabled: bool = True
    plan_markers: list[str] = field(default_factory=list)
    config: dict[str, Any] = field(default_factory=dict)


@dataclass
class CapabilitiesDocument:
    version: str
    tools: list[ToolCapabilitySpec]
    skills: list[SkillCapabilitySpec]