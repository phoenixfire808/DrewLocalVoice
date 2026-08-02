from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class InsertionTarget:
    window_handle: int
    control_identity: str = ""
    executable: str = ""
    window_title: str = ""
    control_type: int | None = None
    editable: bool = False
    password: bool = False
    ime_active: bool = False


@dataclass(frozen=True)
class InsertionResult:
    requested_characters: int
    inserted_characters: int
    reason: str = "ok"

    @property
    def complete(self) -> bool:
        return self.requested_characters == self.inserted_characters


class TextInserter(Protocol):
    def inspect_target(self) -> InsertionTarget: ...

    def insert(self, text: str, target: InsertionTarget) -> InsertionResult: ...
