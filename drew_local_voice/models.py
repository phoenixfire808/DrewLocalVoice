from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

BUILT_IN_MODELS = (
    "tiny.en",
    "base.en",
    "small.en",
    "distil-large-v3.5",
)


def validate_model_identifier(value: str) -> str:
    identifier = str(value or "").strip()
    if not identifier:
        raise ValueError("Model ID or local model path cannot be empty")
    if len(identifier) > 500:
        raise ValueError("Model ID or local model path is too long")
    if any(ord(character) < 32 for character in identifier):
        raise ValueError("Model ID or local model path contains a control character")
    return identifier


def parse_model_identifiers(values: str | Iterable[str]) -> tuple[str, ...]:
    if isinstance(values, str):
        candidates = re.split(r"[,;\n]+", values)
    else:
        candidates = list(values)
    result: list[str] = []
    seen: set[str] = set()
    for candidate in candidates:
        text = str(candidate).strip()
        if not text:
            continue
        identifier = validate_model_identifier(text)
        identity = identifier.casefold()
        if identity not in seen:
            result.append(identifier)
            seen.add(identity)
    return tuple(result)


def configured_model_choices(
    additional_models: str | Iterable[str] = (),
) -> tuple[str, ...]:
    result = list(BUILT_IN_MODELS)
    seen = {item.casefold() for item in result}
    for identifier in parse_model_identifiers(additional_models):
        if identifier.casefold() not in seen:
            result.append(identifier)
            seen.add(identifier.casefold())
    return tuple(result)


def estimated_model_vram_mb(model_identifier: str) -> int:
    identifier = validate_model_identifier(model_identifier).casefold()
    name = Path(identifier).name
    if "large" in name or "distil" in name:
        return 4096
    if "medium" in name:
        return 3072
    if "small" in name:
        return 2560
    if "base" in name or "tiny" in name:
        return 2048
    return 4096
