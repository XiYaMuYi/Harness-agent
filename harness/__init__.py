"""Harness agent runtime."""

__all__ = ["HarnessRuntime", "TurnResult"]


def __getattr__(name: str):
    if name in ("HarnessRuntime", "TurnResult"):
        from harness.runtime import HarnessRuntime, TurnResult

        return {"HarnessRuntime": HarnessRuntime, "TurnResult": TurnResult}[name]
    raise AttributeError(name)