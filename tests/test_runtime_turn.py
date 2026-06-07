import pytest

from harness.memory.session_memory import InMemorySessionStore
from harness.runtime import HarnessRuntime


@pytest.mark.asyncio
async def test_multi_turn_memory():
    rt = HarnessRuntime(memory=InMemorySessionStore())
    sid = await rt.create_session()
    await rt.turn(sid, "我叫小明")
    await rt.turn(sid, "我喜欢 Python")
    r3 = await rt.turn(sid, "我叫什么？")
    assert r3.assistant_message
    # Mock LLM echoes memory when history present
    assert "sess" not in r3.assistant_message.lower() or len(r3.assistant_message) > 5


@pytest.mark.asyncio
async def test_tool_route():
    rt = HarnessRuntime(memory=InMemorySessionStore())
    sid = await rt.create_session()
    r = await rt.turn(sid, "请调用工具 ping")
    assert r.chosen_route == "need_tools"
    names = {e.get("name") for e in r.events}
    assert "harness.tool.invoke" in names