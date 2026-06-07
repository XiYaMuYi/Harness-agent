import pytest

from harness.memory.session_memory import InMemorySessionStore
from harness.runtime import HarnessRuntime


@pytest.mark.asyncio
async def test_dialogue_turn():
    rt = HarnessRuntime(memory=InMemorySessionStore())
    sid = await rt.create_session()
    r = await rt.turn(sid, "你好，我是测试用户")
    assert r.assistant_message
    assert r.chosen_route == "dialogue_only"
    assert any(e.get("name") == "harness.run.start" for e in r.events)


@pytest.mark.asyncio
async def test_multi_turn_memory():
    rt = HarnessRuntime(memory=InMemorySessionStore())
    sid = await rt.create_session()
    await rt.turn(sid, "我的名字是小明")
    r2 = await rt.turn(sid, "我叫什么？")
    msgs = await rt.memory.get_messages(sid)
    assert len(msgs) >= 2
    assert r2.assistant_message


@pytest.mark.asyncio
async def test_tool_route():
    rt = HarnessRuntime(memory=InMemorySessionStore())
    sid = await rt.create_session()
    r = await rt.turn(sid, "请调用工具 ping")
    assert r.chosen_route == "need_tools"
    names = {e.get("name") for e in r.events}
    assert "harness.tool.invoke" in names