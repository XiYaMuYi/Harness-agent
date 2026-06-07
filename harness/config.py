from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class HarnessConfig:
    llm_provider: str = "mock"
    llm_model: str = "mock-gpt"
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    db_path: str = "./data/harness.db"
    events_path: str = "./logs/events.jsonl"
    max_steps: int = 32
    max_react_turns: int = 8
    max_retries: int = 2
    capabilities_path: str | None = None

    @classmethod
    def from_env(cls) -> HarnessConfig:
        try:
            from dotenv import load_dotenv

            load_dotenv()
        except ImportError:
            pass
        return cls(
            llm_provider=os.getenv("HARNESS_LLM_PROVIDER", "mock"),
            llm_model=os.getenv("HARNESS_LLM_MODEL", "mock-gpt"),
            llm_base_url=os.getenv("HARNESS_LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL"),
            llm_api_key=os.getenv("HARNESS_LLM_API_KEY") or os.getenv("OPENAI_API_KEY") or os.getenv("DASHSCOPE_API_KEY"),
            db_path=os.getenv("HARNESS_DB_PATH", "./data/harness.db"),
            events_path=os.getenv("HARNESS_EVENTS_PATH", "./logs/events.jsonl"),
            max_steps=int(os.getenv("HARNESS_MAX_STEPS", "32")),
            max_react_turns=int(os.getenv("HARNESS_MAX_REACT_TURNS", "8")),
            max_retries=int(os.getenv("HARNESS_MAX_RETRIES", "2")),
            capabilities_path=os.getenv("HARNESS_CAPABILITIES_PATH"),
        )