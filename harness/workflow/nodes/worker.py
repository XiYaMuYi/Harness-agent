from harness.state.schema import HarnessState
from harness.workflow.nodes.common import bump_step

async def worker_dispatch_node(state: HarnessState) -> dict:
    skills = state["_skill_registry"]
    wid = state.get("plan", {}).get("worker_id")
    if not wid:
        from harness.workflow.nodes.respond import respond_node
        return await respond_node(state)
    fn = skills.get(wid)
    if fn is None:
        from harness.workflow.nodes.respond import respond_node
        return await respond_node(state)
    patch = await fn(state)
    merged = {**bump_step(state)}
    for k, v in patch.items():
        if k in merged and isinstance(merged[k], dict) and isinstance(v, dict):
            merged[k] = {**merged[k], **v}
        else:
            merged[k] = v
    return merged