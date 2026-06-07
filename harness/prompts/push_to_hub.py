"""
Push default Harness supervisor prompts to LangSmith Prompt Hub.

Usage:
  set LANGSMITH_API_KEY=lsv2_...
  set HARNESS_PROMPT_OWNER=your-langsmith-username   # optional; else bare name
  python -m harness.prompts.push_to_hub

Then in LangSmith: Prompts → open each prompt → edit in Playground → Save new commit.
Runtime: HARNESS_PROMPT_SOURCE=langsmith
"""
from __future__ import annotations

import os
import sys

from harness.prompts.defaults import (
    PROMPT_AFTER_TOOLS,
    PROMPT_DIALOGUE,
    PROMPT_ORCHESTRATOR_RULES,
    PROMPT_REGISTRY,
    SUPERVISOR_ORCHESTRATOR_RULES,
)


def _hub_id(logical: str) -> str:
    owner = os.getenv("HARNESS_PROMPT_OWNER", "").strip()
    return f"{owner}/{logical}" if owner else logical


def main() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    key = os.getenv("LANGSMITH_API_KEY") or os.getenv("LANGCHAIN_API_KEY")
    if not key:
        print(
            "未检测到 LANGSMITH_API_KEY。\n"
            "在项目根 .env 里配置后，再执行本命令（仅改 .env 不会自动出现在 Prompts 看板）。",
            file=sys.stderr,
        )
        sys.exit(1)

    try:
        from langchain_core.prompts import PromptTemplate
    except ImportError:
        print("pip install langchain-core", file=sys.stderr)
        sys.exit(1)

    from langsmith import Client

    try:
        from langsmith.utils import LangSmithConflictError
    except ImportError:
        LangSmithConflictError = type("LangSmithConflictError", (Exception,), {})  # type: ignore

    client = Client()

    def push_one(hub_name: str, tpl: PromptTemplate) -> None:
        try:
            client.push_prompt(hub_name, object=tpl)
            print(f"pushed {hub_name}")
        except LangSmithConflictError:
            print(f"unchanged (Hub 已与本地一致，无需新 commit): {hub_name}")
        except Exception as e:
            if "409" in str(e) and "Nothing to commit" in str(e):
                print(f"unchanged (Hub 已与本地一致): {hub_name}")
                return
            raise

    rules_tpl = PromptTemplate.from_template(SUPERVISOR_ORCHESTRATOR_RULES)
    push_one(_hub_id(PROMPT_ORCHESTRATOR_RULES), rules_tpl)

    for logical, body in PROMPT_REGISTRY.items():
        if logical == PROMPT_ORCHESTRATOR_RULES:
            continue
        tpl = PromptTemplate.from_template(body)
        push_one(_hub_id(logical), tpl)

    print("\nDone. Set in .env:")
    print("  HARNESS_PROMPT_SOURCE=langsmith")
    print("  HARNESS_PROMPT_OWNER=<same as above if used>")
    print("Edit prompts: LangSmith → Prompts → Playground → commit.")


if __name__ == "__main__":
    main()