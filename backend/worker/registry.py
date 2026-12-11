from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session


Handler = Callable[[Session, dict], None]


@dataclass(frozen=True)
class Task:
    handler: Handler
    schedule: str | None


tasks: dict[str, Task] = {}


def task(kind: str, schedule: str | None = None):
    """Register a handler. Handlers leave commit and rollback to the worker."""
    def register(handler: Handler) -> Handler:
        if kind in tasks:
            raise ValueError(f"Background task already registered: {kind}")
        tasks[kind] = Task(handler, schedule)
        return handler

    return register
