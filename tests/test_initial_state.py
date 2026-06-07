from harness.state.schema import initial_state
from harness.state.merge import merge_state


def test_initial_state_merge():
    s = initial_state("sess-1", "hello")
    assert s["schema_version"] == "1.0"
    assert s["meta"]["session_id"] == "sess-1"
    assert s["perception"]["last_user_message"] == "hello"
    partial = {"plan": {"chosen_route": "dialogue_only"}}
    merged = merge_state(s, partial)
    assert merged["plan"]["chosen_route"] == "dialogue_only"
    assert merged["meta"]["session_id"] == "sess-1"