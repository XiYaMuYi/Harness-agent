from harness.state.schema import HarnessState
from harness.workflow.nodes.common import bump_step

async def observe_emit_node(state: HarnessState) -> dict:
    emitter = state.get("_emitter")
    if emitter:
        emitter.emit(
            "harness.run.end",
            {
                "halt_reason": state.get("control", {}).get("halt_reason"),
                "route": state.get("plan", {}).get("chosen_route"),
                "steps": state.get("control", {}).get("step_count"),
            },
        )
        events = emitter.drain_buffer()
    else:
        events = []
    control = dict(state.get("control", {}))
    control["phase"] = "done"
    return {
        "obs": {
            **state.get("obs", {}),
            "events_buffer": events,
        },
        "control": control,
        **bump_step(state),
    }