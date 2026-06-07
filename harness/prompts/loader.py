from __future__ import annotations

import os
from typing import Any

from harness.prompts.defaults import (
    PROMPT_AFTER_TOOLS,
    PROMPT_DIALOGUE,
    PROMPT_ORCHESTRATOR_RULES,
    PROMPT_REGISTRY,
    SUPERVISOR_ORCHESTRATOR_RULES,
)


def prompt_source() -> str:
    return os.getenv("HARNESS_PROMPT_SOURCE", "local").lower()


def use_langsmith_prompts() -> bool:
    if prompt_source() not in ("langsmith", "hub"):
        return False
    return bool(
        os.getenv("LANGSMITH_API_KEY")
        or os.getenv("LANGCHAIN_API_KEY")
    )


def _hub_name(logical_name: str) -> str:
    owner = os.getenv("HARNESS_PROMPT_OWNER", "").strip()
    if owner:
        return f"{owner}/{logical_name}"
    return logical_name


def _format_local(logical_name: str, variables: dict[str, Any]) -> str:
    template = PROMPT_REGISTRY.get(logical_name)
    if not template:
        raise KeyError(f"Unknown prompt: {logical_name}")
    vars_with_rules = {
        "orchestrator_rules": SUPERVISOR_ORCHESTRATOR_RULES,
        **variables,
    }
    return template.format(**vars_with_rules)


def _pull_and_format(logical_name: str, variables: dict[str, Any]) -> str:
    from langsmith import Client

    client = Client()
    hub_id = _hub_name(logical_name)
    pulled = client.pull_prompt(hub_id, include_model=False)

    # ChatPromptTemplate
    if hasattr(pulled, "format_messages"):
        msgs = pulled.format_messages(**variables)
        parts = []
        for m in msgs:
            role = getattr(m, "type", None) or getattr(m, "role", "system")
            content = getattr(m, "content", str(m))
            parts.append(f"[{role}]\n{content}")
        return "\n\n".join(parts)

    # PromptTemplate / string template
    if hasattr(pulled, "format"):
        vars_with_rules = {
            "orchestrator_rules": _load_rules_from_hub_or_local(client),
            **variables,
        }
        return pulled.format(**vars_with_rules)

    if isinstance(pulled, str):
        return pulled.format(**variables)

    raise TypeError(f"Unsupported pulled prompt type: {type(pulled)}")


def _load_rules_from_hub_or_local(client: Any) -> str:
    if not use_langsmith_prompts():
        return SUPERVISOR_ORCHESTRATOR_RULES
    try:
        pulled = client.pull_prompt(_hub_name(PROMPT_ORCHESTRATOR_RULES), include_model=False)
        if hasattr(pulled, "format"):
            return pulled.format()
        if isinstance(pulled, str):
            return pulled
    except Exception:
        pass
    return SUPERVISOR_ORCHESTRATOR_RULES


def render_prompt(logical_name: str, **variables: Any) -> str:
    """
    Render supervisor prompt. Set HARNESS_PROMPT_SOURCE=langsmith to pull from LangSmith Prompt Hub
    (editable in LangSmith Playground after push via python -m harness.prompts.push_to_hub).
    """
    variables.setdefault("history", "(无历史)")
    variables.setdefault("user_message", "")
    variables.setdefault("tool_result", "")

    if use_langsmith_prompts():
        try:
            return _pull_and_format(logical_name, variables)
        except Exception:
            pass
    return _format_local(logical_name, variables)


def render_dialogue_prompt(*, history: str, user_message: str) -> str:
    return render_prompt(
        PROMPT_DIALOGUE,
        history=history or "(无历史)",
        user_message=user_message,
    )


def render_after_tools_prompt(
    *, history: str, user_message: str, tool_result: str
) -> str:
    return render_prompt(
        PROMPT_AFTER_TOOLS,
        history=history or "(无历史)",
        user_message=user_message,
        tool_result=tool_result or "(无工具输出)",
    )