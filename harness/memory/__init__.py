from harness.memory.session_memory import InMemorySessionStore

__all__ = ["InMemorySessionStore", "SQLiteSessionStore"]


def __getattr__(name: str):
    if name == "SQLiteSessionStore":
        from harness.memory.session_sqlite import SQLiteSessionStore

        return SQLiteSessionStore
    raise AttributeError(name)