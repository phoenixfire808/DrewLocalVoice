from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .insertion import InsertionTarget


@dataclass(frozen=True)
class CaretContext:
    supported: bool = False
    preceding_text: str = ""
    following_text: str = ""
    selected_text: str = ""
    source: str = "unavailable"

    @property
    def has_selection(self) -> bool:
        return bool(self.selected_text)


class ContextProvider(Protocol):
    def read(self, target: InsertionTarget, *, max_characters: int = 256) -> CaretContext: ...
