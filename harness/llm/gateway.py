from __future__ import annotations

from typing import Protocol


class LLMGateway(Protocol):
    async def complete(self, system: str, user: str) -> str: ...


class MockLLMGateway:
    """Deterministic replies for local dev without API keys."""

    async def complete(self, system: str, user: str) -> str:
        if "工具" in user or "tool" in user.lower():
            return "（模拟）已根据工具结果整理回复。"
        if "会话记忆" in system or "历史" in system:
            # Echo awareness of context snippet
            if "用户:" in system:
                return f"我记得我们之前的对话。针对你刚才说的「{user[:80]}」，我的看法是：继续聊即可。"
        return f"收到：{user[:200]}。这是 Harness 主管 Agent 的回复（Mock LLM）。"


class OpenAICompatibleGateway:
    """OpenAI Chat Completions API — works with OpenAI, DashScope coding endpoint, etc."""

    def __init__(
        self,
        model: str = "gpt-4o-mini",
        *,
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> None:
        self.model = model
        self.api_key = api_key
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")

    def _chat_url(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return f"{self.base_url}/chat/completions"

    async def complete(self, system: str, user: str) -> str:
        import os

        import httpx

        key = self.api_key or os.getenv("HARNESS_LLM_API_KEY") or os.getenv("OPENAI_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
        if not key:
            raise RuntimeError(
                "LLM API key not set. Set HARNESS_LLM_API_KEY or OPENAI_API_KEY in .env (never commit keys)."
            )
        async with httpx.AsyncClient(timeout=120.0) as client:
            r = await client.post(
                self._chat_url(),
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                },
            )
            r.raise_for_status()
            data = r.json()
            return data["choices"][0]["message"]["content"]


# Backward alias
OpenAILLMGateway = OpenAICompatibleGateway


def build_llm(
    provider: str,
    model: str,
    *,
    base_url: str | None = None,
    api_key: str | None = None,
) -> LLMGateway:
    p = (provider or "mock").lower()
    if p in ("openai", "dashscope", "openai_compatible"):
        return OpenAICompatibleGateway(
            model=model or "qwen3.6-plus",
            api_key=api_key,
            base_url=base_url,
        )
    return MockLLMGateway()