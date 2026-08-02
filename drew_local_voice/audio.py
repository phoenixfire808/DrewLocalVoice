from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np


@dataclass(frozen=True)
class AudioSnapshot:
    samples: np.ndarray
    sample_rate: int
    duration_seconds: float


class AudioSource(Protocol):
    @property
    def sample_rate(self) -> int: ...

    @property
    def latest_rms(self) -> float: ...

    def start(self) -> None: ...

    def stop(self) -> None: ...

    def snapshot(self) -> np.ndarray: ...
