from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Optional, Sequence, TextIO


DOCTOR_SCHEMA_VERSION = 1
DEFAULT_IDLE_UNLOAD_MINUTES = 10.0


@dataclass(frozen=True)
class CheckResult:
    name: str
    ok: bool
    detail: str
    critical: bool = True

    def line(self) -> str:
        mark = "OK" if self.ok else "FAIL"
        return f"[{mark}] {self.name}: {self.detail}"

    def to_dict(self) -> dict[str, Any]:
        structured_detail = "ok" if self.ok else ("failed" if self.critical else "warning")
        return {
            "name": self.name,
            "ok": bool(self.ok),
            "critical": bool(self.critical),
            "detail": structured_detail,
        }


@dataclass
class DoctorReport:
    checks: list[CheckResult] = field(default_factory=list)

    def add(self, check: CheckResult) -> None:
        self.checks.append(check)

    @property
    def ok(self) -> bool:
        return all(not c.critical or c.ok for c in self.checks)

    def exit_code(self) -> int:
        return 0 if self.ok else 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": DOCTOR_SCHEMA_VERSION,
            "status": "pass" if self.ok else "fail",
            "exit_code": self.exit_code(),
            "checks": [check.to_dict() for check in self.checks],
        }

    def format_json(self) -> str:
        return json.dumps(
            self.to_dict(),
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
            sort_keys=True,
        )

    def format_text(self) -> str:
        lines = [c.line() for c in self.checks]
        lines.append("")
        lines.append("RESULT: PASS" if self.ok else "RESULT: FAIL")
        return "\n".join(lines)


_SAFE_EVENT_NAMES = {
    "engine_ready",
    "pipeline_stage",
    "pipeline_completed",
    "pipeline_succeeded",
    "pipeline_failed",
    "pipeline_error",
    "pipeline_cancelled",
    "pipeline_canceled",
    "pipeline_blocked",
}
_SAFE_EVENT_STATUSES = {
    "ready",
    "complete",
    "completed",
    "success",
    "succeeded",
    "failed",
    "failure",
    "error",
    "cancelled",
    "canceled",
    "blocked",
}
_SAFE_FAILURE_CATEGORIES = {
    "none",
    "unknown",
    "audio_capture",
    "engine",
    "transcription",
    "insertion",
    "device",
    "hotkey",
    "overlay",
    "target",
    "timeout",
    "config",
    "gpu",
    "microphone",
    "process",
    "runtime",
    "blocked",
    "cancelled",
}
_SAFE_ERROR_CLASSES = {
    "unknown",
    "portaudioerror",
    "deviceerror",
    "runtimeerror",
    "timeouterror",
    "valueerror",
    "oserror",
    "cudaerror",
    "ctranslate2error",
    "transcriptionerror",
    "insertionerror",
    "hotkeyerror",
    "overlayerror",
    "targeterror",
    "configerror",
}
_SAFE_BOOL_EVENT_FIELDS = (
    "success",
    "listener_active",
    "listener_ok",
    "hotkey_listener_active",
    "overlay_visible",
)
_SAFE_NUMERIC_EVENT_FIELDS = (
    "pid",
    "device_index",
    "channels",
    "sample_rate",
    "free_vram_mb",
    "target_hwnd",
    "duration_ms",
    "latency_ms",
)
_SAFE_RECT_FIELDS = (
    "x",
    "y",
    "left",
    "top",
    "right",
    "bottom",
    "width",
    "height",
)
_SAFE_CONTROL_RECT_NAMES = {
    "action_wheel",
    "cancel",
    "cancel_button",
    "overlay",
    "preview",
    "recording_bubble",
    "recording_indicator",
    "stop",
    "stop_button",
    "transformation_card",
}
_MAX_METADATA_TEXT = 256


def _normalized_identifier(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        return ""
    return re.sub(r"[^a-z0-9]+", "_", value.strip().casefold()).strip("_")[:64]


def _allowlisted_identifier(value: Any, allowed: set[str]) -> Optional[str]:
    normalized = _normalized_identifier(value)
    return normalized if normalized in allowed else None


def _allowlisted_token(value: Any, allowed: set[str]) -> Optional[str]:
    if not isinstance(value, str):
        return None
    normalized = value.strip().casefold()
    return normalized if normalized in allowed else None


def _safe_error_class(value: Any) -> Optional[str]:
    return _allowlisted_token(value, _SAFE_ERROR_CLASSES)


def _json_number(value: Any) -> Optional[int | float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _sanitize_rect(value: Any) -> dict[str, int | float]:
    if not isinstance(value, dict):
        return {}
    sanitized: dict[str, int | float] = {}
    for key in _SAFE_RECT_FIELDS:
        number = _json_number(value.get(key))
        if number is not None:
            sanitized[key] = number
    return sanitized


def sanitize_runtime_event(event: Any) -> dict[str, Any]:
    """Return deterministic, JSON-safe health metadata from one runtime event."""
    if not isinstance(event, dict):
        return {}

    sanitized: dict[str, Any] = {}
    for key in ("event", "event_name", "type"):
        identifier = _allowlisted_token(event.get(key), _SAFE_EVENT_NAMES)
        if identifier is not None:
            sanitized[key] = identifier

    timestamp_values: list[float] = []
    timestamp_invalid = False
    for key in ("timestamp", "ts"):
        if key not in event:
            continue
        value = event[key]
        converted = _timestamp_seconds(value)
        if converted is None:
            timestamp_invalid = True
            continue
        timestamp_values.append(converted)
        if isinstance(value, str):
            sanitized[key] = value.strip()[:_MAX_METADATA_TEXT]
        else:
            sanitized[key] = value
    aliases_conflict = len(timestamp_values) > 1 and not math.isclose(
        timestamp_values[0],
        timestamp_values[1],
        rel_tol=0.0,
        abs_tol=1e-6,
    )
    if aliases_conflict or (timestamp_invalid and timestamp_values) or event.get("_timestamp_invalid") is True:
        sanitized["_timestamp_invalid"] = True

    status = _allowlisted_token(event.get("status"), _SAFE_EVENT_STATUSES)
    if status is not None:
        sanitized["status"] = status
    failure_category = _allowlisted_identifier(
        event.get("failure_category"), _SAFE_FAILURE_CATEGORIES
    )
    if failure_category is not None:
        sanitized["failure_category"] = failure_category
    error_class = _safe_error_class(event.get("error_class"))
    if error_class is not None:
        sanitized["error_class"] = error_class
    for key in _SAFE_BOOL_EVENT_FIELDS:
        value = event.get(key)
        if isinstance(value, bool):
            sanitized[key] = value
    for key in _SAFE_NUMERIC_EVENT_FIELDS:
        number = _json_number(event.get(key))
        if number is not None:
            sanitized[key] = number

    overlay_rect = _sanitize_rect(event.get("overlay_rect"))
    if overlay_rect:
        sanitized["overlay_rect"] = overlay_rect

    controls = event.get("control_rects")
    if isinstance(controls, dict):
        sanitized_controls: dict[str, dict[str, int | float]] = {}
        for raw_name in sorted(controls, key=lambda item: str(item)):
            if not isinstance(raw_name, str) or raw_name not in _SAFE_CONTROL_RECT_NAMES:
                continue
            rect = _sanitize_rect(controls[raw_name])
            if rect:
                sanitized_controls[raw_name[:_MAX_METADATA_TEXT]] = rect
        if sanitized_controls:
            sanitized["control_rects"] = sanitized_controls

    return sanitized


_SUCCESS_PIPELINE_STATES = {
    "complete",
    "completed",
    "success",
    "succeeded",
}
_FAILURE_PIPELINE_STATES = {
    "failed",
    "failure",
    "error",
    "cancelled",
    "canceled",
    "blocked",
}
_TERMINAL_PIPELINE_STATES = _SUCCESS_PIPELINE_STATES | _FAILURE_PIPELINE_STATES
_TERMINAL_PIPELINE_EVENTS = _SAFE_EVENT_NAMES - {"engine_ready", "pipeline_stage"}


def _event_name(event: dict[str, Any]) -> str:
    for key in ("event", "event_name", "type"):
        value = event.get(key)
        if isinstance(value, str) and value in _SAFE_EVENT_NAMES:
            return value
    return ""


def _timestamp_seconds(value: Any) -> Optional[float]:
    number = _json_number(value)
    if number is not None:
        try:
            converted = float(number)
        except (ValueError, OverflowError, OSError):
            return None
        return converted if 0.0 <= converted <= 253402300799.0 else None
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        converted = parsed.timestamp()
    except (ValueError, OverflowError, OSError):
        return None
    return converted if 0.0 <= converted <= 253402300799.0 else None


def _event_timestamp(event: dict[str, Any]) -> tuple[Any, Optional[float]]:
    if event.get("_timestamp_invalid") is True:
        return None, None
    for key in ("timestamp", "ts"):
        if key in event:
            raw = event[key]
            return raw, _timestamp_seconds(raw)
    return None, None


def _is_terminal_pipeline_event(event_name: str, status: Any) -> bool:
    normalized_status = _allowlisted_token(status, _TERMINAL_PIPELINE_STATES)
    if event_name == "pipeline_stage":
        return normalized_status is not None
    return event_name in _TERMINAL_PIPELINE_EVENTS


def _pipeline_status_from_name(event_name: str) -> str:
    return {
        "pipeline_completed": "completed",
        "pipeline_succeeded": "succeeded",
        "pipeline_failed": "failed",
        "pipeline_error": "error",
        "pipeline_cancelled": "cancelled",
        "pipeline_canceled": "canceled",
        "pipeline_blocked": "blocked",
    }.get(event_name, "unknown")


def _pipeline_outcome(event: dict[str, Any], timestamp: Any) -> dict[str, Any]:
    name = _event_name(event)
    status = _allowlisted_token(event.get("status"), _SAFE_EVENT_STATUSES)
    normalized_status = status or _pipeline_status_from_name(name)
    explicit_success = event.get("success")
    name_status = _pipeline_status_from_name(name)

    if (
        explicit_success is False
        or normalized_status in _FAILURE_PIPELINE_STATES
        or name_status in _FAILURE_PIPELINE_STATES
    ):
        success = False
    elif explicit_success is True:
        success = True
    else:
        success = normalized_status in _SUCCESS_PIPELINE_STATES

    failure_state = (
        name_status
        if name_status in _FAILURE_PIPELINE_STATES
        else normalized_status
    )
    if success:
        fallback_category = "none"
    elif failure_state == "blocked":
        fallback_category = "blocked"
    elif failure_state in {"cancelled", "canceled"}:
        fallback_category = "cancelled"
    else:
        fallback_category = "unknown"

    failure_category = event.get("failure_category")
    if failure_category not in _SAFE_FAILURE_CATEGORIES:
        failure_category = fallback_category
    error_class = event.get("error_class")
    if not isinstance(error_class, str):
        error_class = "none" if success else "unknown"

    return {
        "event": name,
        "timestamp": timestamp,
        "success": success,
        "status": normalized_status,
        "failure_category": failure_category,
        "error_class": error_class,
    }


def reduce_runtime_events(
    events: Iterable[Any],
    *,
    now: Any,
    freshness_seconds: float,
) -> tuple[CheckResult, Optional[dict[str, Any]]]:
    """Reduce runtime events to privacy-safe engine and pipeline health metadata."""
    now_seconds = _timestamp_seconds(now)
    if now_seconds is None:
        raise ValueError("now must be a numeric epoch or ISO-8601 timestamp")
    threshold = max(0.0, float(freshness_seconds))

    latest_engine: Optional[tuple[float, Any]] = None
    engine_timestamp_invalid = False
    latest_pipeline: Optional[tuple[float, dict[str, Any], Any]] = None

    for raw_event in events:
        event = sanitize_runtime_event(raw_event)
        if not event:
            continue
        name = _event_name(event)
        raw_timestamp, timestamp_seconds = _event_timestamp(event)
        if name == "engine_ready":
            if timestamp_seconds is None:
                engine_timestamp_invalid = True
            elif latest_engine is None or timestamp_seconds > latest_engine[0]:
                latest_engine = (timestamp_seconds, raw_timestamp)
        if _is_terminal_pipeline_event(name, event.get("status")):
            if timestamp_seconds is not None and (
                latest_pipeline is None or timestamp_seconds > latest_pipeline[0]
            ):
                latest_pipeline = (timestamp_seconds, event, raw_timestamp)

    if engine_timestamp_invalid:
        engine_check = CheckResult(
            "runtime.engine_ready",
            False,
            "malformed timestamp on engine_ready event",
            critical=True,
        )
    elif latest_engine is None:
        engine_check = CheckResult(
            "runtime.engine_ready", False, "missing engine_ready event", critical=True
        )
    else:
        age = now_seconds - latest_engine[0]
        if age < 0:
            engine_check = CheckResult(
                "runtime.engine_ready",
                False,
                f"future timestamp skew_seconds={-age:.3f}",
                critical=True,
            )
        else:
            fresh = age <= threshold
            engine_check = CheckResult(
                "runtime.engine_ready",
                fresh,
                (
                    f"fresh age_seconds={age:.3f} threshold_seconds={threshold:.3f}"
                    if fresh
                    else f"stale age_seconds={age:.3f} threshold_seconds={threshold:.3f}"
                ),
                critical=True,
            )

    outcome = None
    if latest_pipeline is not None:
        _, event, raw_timestamp = latest_pipeline
        outcome = _pipeline_outcome(event, raw_timestamp)
    return engine_check, outcome


def normalize_idle_unload_minutes(value: Any, default: float = DEFAULT_IDLE_UNLOAD_MINUTES) -> float:
    """Clamp idle unload minutes; 0 disables idle unload."""
    try:
        minutes = float(value)
    except (TypeError, ValueError):
        return float(default)
    if minutes < 0:
        return 0.0
    if minutes > 24 * 60:
        return float(24 * 60)
    return minutes


def idle_unload_due(
    *,
    last_activity_monotonic: float,
    now_monotonic: float,
    idle_unload_minutes: float,
    model_loaded: bool,
    recording: bool = False,
    busy: bool = False,
) -> bool:
    """Pure timer: True when weights should be unloaded for Hermes coexistence."""
    minutes = normalize_idle_unload_minutes(idle_unload_minutes)
    if minutes <= 0 or not model_loaded or recording or busy:
        return False
    elapsed = float(now_monotonic) - float(last_activity_monotonic)
    return elapsed >= minutes * 60.0


def resolve_config_path(env: Optional[dict[str, str]] = None) -> Path:
    environ = env if env is not None else os.environ
    base = Path(environ.get("LOCALAPPDATA") or Path.home()) / "DrewLocalVoice"
    return base / "config.json"


def resolve_runtime_events_path(env: Optional[dict[str, str]] = None) -> Path:
    return resolve_config_path(env).with_name("runtime-events.jsonl")


def huggingface_model_cache_candidates(model_name: str) -> tuple[Path, ...]:
    """Likely local cache locations for a Faster-Whisper / HF model id."""
    name = str(model_name or "").strip()
    if not name:
        return ()
    path = Path(name)
    if path.exists():
        return (path.resolve(),)

    home = Path.home()
    hf_home = Path(os.environ.get("HF_HOME") or (home / ".cache" / "huggingface"))
    hub = hf_home / "hub"
    # faster-whisper uses Systran/faster-whisper-* style repos for built-ins
    slug = name.replace("/", "--")
    candidates = [
        hub / f"models--Systran--faster-whisper-{name}",
        hub / f"models--{slug}",
        Path(os.environ.get("LOCALAPPDATA", "")) / "DrewLocalVoice" / "models" / name,
    ]
    return tuple(p for p in candidates if str(p).strip("."))


def model_appears_loadable(model_name: str, *, path_exists: Callable[[Path], bool] | None = None) -> tuple[bool, str]:
    """Non-destructive: check local path or HF cache presence (does not load weights)."""
    exists = path_exists or (lambda p: p.exists())
    name = str(model_name or "").strip()
    if not name:
        return False, "model name is empty"
    direct = Path(name)
    if exists(direct):
        return True, f"local path exists: {direct}"
    hits = [p for p in huggingface_model_cache_candidates(name) if exists(p)]
    if hits:
        return True, f"cache present: {hits[0]}"
    return (
        False,
        f"no local path or HF cache found for {name!r} (first load may download if allowed)",
    )


def parse_hotkey_label(label: str) -> tuple[bool, str]:
    text = str(label or "").strip()
    if not text:
        return False, "hotkey is empty"
    if text == "Ctrl + Alt + Space":
        return True, "Ctrl+Alt+Space maps to MOD_CONTROL|MOD_ALT + VK_SPACE"
    import re

    if re.fullmatch(r"F(?:[8-9]|1[0-2])", text):
        return True, f"{text} is a supported function-key hotkey"
    return False, f"unsupported hotkey label: {text}"


def tail_text_file(path: Path, *, max_lines: int = 20, max_bytes: int = 32_768) -> str:
    if not path.is_file():
        return ""
    try:
        data = path.read_bytes()
    except OSError as exc:
        return f"(could not read {path}: {exc})"
    if len(data) > max_bytes:
        data = data[-max_bytes:]
    text = data.decode("utf-8", errors="replace")
    lines = text.splitlines()
    return "\n".join(lines[-max_lines:])


@dataclass(frozen=True)
class DoctorGPUDevice:
    index: int
    name: str
    free_vram_mb: int


def enumerate_input_devices(
    *,
    sounddevice_module: Any = None,
    query_devices: Optional[Callable[[], Sequence[Any]]] = None,
    query_hostapis: Optional[Callable[[], Sequence[Any]]] = None,
) -> list[dict[str, Any]]:
    """Normalize read-only sounddevice inventory without opening a stream."""
    try:
        module = sounddevice_module
        if query_devices is None:
            if module is None:
                import sounddevice as module  # local import; enumeration only
            query_devices = getattr(module, "query_devices")
        if query_hostapis is None and module is not None:
            query_hostapis = getattr(module, "query_hostapis", None)
        raw_devices = list(query_devices())
        host_apis = list(query_hostapis()) if query_hostapis is not None else []
    except Exception:
        return []
    normalized: list[dict[str, Any]] = []
    for index, raw in enumerate(raw_devices):
        try:
            channels = int(raw.get("max_input_channels", 0))
        except (AttributeError, TypeError, ValueError, OverflowError):
            continue
        if channels < 1:
            continue
        try:
            name = str(raw.get("name") or "Input device")[:_MAX_METADATA_TEXT]
            host_index = int(raw.get("hostapi", -1))
            host = host_apis[host_index] if 0 <= host_index < len(host_apis) else {}
            api = str(host.get("name") or "unknown")[:_MAX_METADATA_TEXT]
            sample_rate = float(raw.get("default_samplerate", 0.0))
        except (AttributeError, TypeError, ValueError, OverflowError, IndexError):
            continue
        if not math.isfinite(sample_rate) or sample_rate < 0:
            sample_rate = 0.0
        normalized.append(
            {
                "index": index,
                "name": name,
                "host_api": api,
                "api": api,
                "max_input_channels": channels,
                "channels": channels,
                "default_sample_rate": sample_rate,
                "sample_rate": sample_rate,
                "rate": int(sample_rate),
                "label": f"[{index}] {name} — {api}",
            }
        )
    return normalized


def choose_default_input_device(
    devices: Sequence[dict[str, Any]],
    explicit_default: Any = None,
) -> Optional[int]:
    """Choose a usable input deterministically, preferring a valid explicit index."""
    usable: list[dict[str, Any]] = []
    for device in devices:
        try:
            index = int(device.get("index"))
            channels = int(
                device.get("channels", device.get("max_input_channels", 1))
            )
        except (AttributeError, TypeError, ValueError, OverflowError):
            continue
        if channels > 0:
            usable.append({**device, "index": index})
    if not usable:
        return None
    candidate = explicit_default
    if isinstance(candidate, (tuple, list)):
        candidate = candidate[0] if candidate else None
    if isinstance(candidate, int) and not isinstance(candidate, bool):
        match = next((item for item in usable if item["index"] == candidate), None)
        if match is not None:
            return int(match["index"])
    preferred = next(
        (
            item
            for item in usable
            if "wasapi" in str(item.get("api") or item.get("host_api") or "").casefold()
        ),
        None,
    )
    return int((preferred or usable[0])["index"])


def parse_gpu_inventory(output: Any) -> tuple[DoctorGPUDevice, ...]:
    if not isinstance(output, str) or not output.strip():
        return ()
    devices: list[DoctorGPUDevice] = []
    for raw_line in output.splitlines():
        if not raw_line.strip():
            continue
        parts = [part.strip() for part in raw_line.split(",")]
        if len(parts) != 3 or not parts[1]:
            return ()
        try:
            index = int(parts[0])
            free_vram_mb = int(parts[2])
        except (TypeError, ValueError, OverflowError):
            return ()
        if index < 0 or free_vram_mb < 0:
            return ()
        devices.append(
            DoctorGPUDevice(index, parts[1][:_MAX_METADATA_TEXT], free_vram_mb)
        )
    return tuple(devices)


def probe_gpu_inventory(
    *,
    runner: Callable[..., Any] = subprocess.run,
) -> tuple[DoctorGPUDevice, ...]:
    command = [
        "nvidia-smi",
        "--query-gpu=index,name,memory.free",
        "--format=csv,noheader,nounits",
    ]
    try:
        result = runner(
            command,
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if int(getattr(result, "returncode", 1)) != 0:
            return ()
        return parse_gpu_inventory(getattr(result, "stdout", ""))
    except Exception:
        return ()


def read_runtime_events(
    path: Path,
    *,
    max_lines: int = 200,
    max_line_bytes: int = 8_192,
) -> list[dict[str, Any]]:
    """Read a bounded JSONL tail and return only sanitized event dictionaries."""
    line_limit = min(max(int(max_lines), 1), 1_000)
    byte_limit = min(max(int(max_line_bytes), 128), 65_536)
    read_limit = line_limit * (byte_limit + 1)
    try:
        with Path(path).open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            offset = max(0, size - read_limit)
            if offset:
                handle.seek(offset - 1)
                boundary_and_data = handle.read(read_limit + 1)
                preceding = boundary_and_data[:1]
                data = boundary_and_data[1:]
            else:
                handle.seek(0)
                preceding = b"\n"
                data = handle.read(read_limit)
    except OSError:
        return []
    if offset and preceding != b"\n":
        newline = data.find(b"\n")
        data = data[newline + 1 :] if newline >= 0 else b""
    parsed: list[dict[str, Any]] = []
    nonblank = [line for line in data.splitlines() if line.strip()][-line_limit:]
    for line in nonblank:
        if len(line) > byte_limit:
            continue
        try:
            value = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, ValueError, TypeError, RecursionError):
            continue
        if not isinstance(value, dict):
            continue
        sanitized = sanitize_runtime_event(value)
        if sanitized:
            parsed.append(sanitized)
    return parsed


def collect_mic_checks(
    devices: Sequence[dict[str, Any]],
    *,
    default_index: Optional[int],
    configured_index: Optional[int],
    configured_name: str = "",
) -> list[CheckResult]:
    checks: list[CheckResult] = []
    if not devices:
        checks.append(
            CheckResult("microphone", False, "no input devices found", critical=True)
        )
        return checks
    listing = "; ".join(
        f"[{d.get('index')}] {d.get('name')} ({d.get('api', '?')})" for d in devices[:12]
    )
    if len(devices) > 12:
        listing += f"; … +{len(devices) - 12} more"
    checks.append(
        CheckResult(
            "microphone.devices",
            True,
            f"{len(devices)} input device(s): {listing}",
            critical=False,
        )
    )
    checks.append(
        CheckResult(
            "microphone.default",
            default_index is not None,
            (
                f"index {default_index}"
                if default_index is not None
                else "no default input"
            ),
            critical=True,
        )
    )
    if configured_index is not None:
        match = next((d for d in devices if int(d.get("index", -1)) == int(configured_index)), None)
        ok = match is not None
        detail = (
            f"configured index {configured_index}"
            + (f" name={match.get('name')!r}" if match else " (missing)")
        )
        if configured_name:
            detail += f" saved_name={configured_name!r}"
        checks.append(CheckResult("microphone.configured", ok, detail, critical=True))
    return checks


def collect_compute_checks(
    *,
    cuda_devices: Sequence[Any] = (),
    torch_cuda: Optional[bool] = None,
) -> list[CheckResult]:
    checks: list[CheckResult] = []
    if cuda_devices:
        names = []
        for d in cuda_devices:
            idx = getattr(d, "index", None)
            name = getattr(d, "name", str(d))
            free = getattr(d, "free_vram_mb", None)
            names.append(f"cuda:{idx} {name}" + (f" free={free}MiB" if free is not None else ""))
        checks.append(
            CheckResult(
                "compute.cuda",
                True,
                "; ".join(names),
                critical=False,
            )
        )
    else:
        checks.append(
            CheckResult(
                "compute.cuda",
                True,
                "no NVIDIA GPU via nvidia-smi (CPU path available)",
                critical=False,
            )
        )
    if torch_cuda is not None:
        checks.append(
            CheckResult(
                "compute.torch_cuda",
                True,
                "available" if torch_cuda else "not available",
                critical=False,
            )
        )
    checks.append(CheckResult("compute.cpu", True, "CPU available", critical=False))
    return checks


def build_doctor_report(
    *,
    config_path: Path,
    config_data: Optional[dict[str, Any]],
    devices: Sequence[dict[str, Any]],
    default_device_index: Optional[int],
    model_name: str,
    hotkey: str,
    cuda_devices: Sequence[Any] = (),
    runtime_events_path: Optional[Path] = None,
    runtime_now: Any = None,
    faster_whisper_importable: bool = True,
    selftest: bool = False,
) -> DoctorReport:
    report = DoctorReport()
    report.add(
        CheckResult(
            "config.path",
            True,
            str(config_path),
            critical=False,
        )
    )
    if config_data is None and not config_path.is_file():
        report.add(
            CheckResult(
                "config.file",
                True,
                "missing (defaults will be used on first run)",
                critical=False,
            )
        )
    elif config_data is None:
        report.add(
            CheckResult("config.file", False, f"unreadable or invalid JSON: {config_path}")
        )
    else:
        report.add(
            CheckResult(
                "config.file",
                True,
                f"loaded ({len(config_data)} keys)",
                critical=False,
            )
        )

    configured_index = None
    configured_name = ""
    if isinstance(config_data, dict):
        raw_idx = config_data.get("device_index")
        if raw_idx is not None:
            try:
                configured_index = int(raw_idx)
            except (TypeError, ValueError):
                configured_index = None
        configured_name = str(config_data.get("device_name") or "")
        if not model_name:
            model_name = str(config_data.get("model_name") or "tiny.en")
        if not hotkey:
            hotkey = str(config_data.get("hotkey") or "Ctrl + Alt + Space")
        idle = config_data.get("idle_unload_minutes")
        if idle is None and isinstance(config_data.get("advanced_settings"), dict):
            idle = config_data["advanced_settings"].get("model.idle_unload_minutes")
        report.add(
            CheckResult(
                "model.idle_unload_minutes",
                True,
                str(normalize_idle_unload_minutes(idle if idle is not None else DEFAULT_IDLE_UNLOAD_MINUTES)),
                critical=False,
            )
        )

    report.checks.extend(
        collect_mic_checks(
            devices,
            default_index=default_device_index,
            configured_index=configured_index,
            configured_name=configured_name,
        )
    )

    loadable, load_detail = model_appears_loadable(model_name or "tiny.en")
    # Missing cache is warning for doctor (first-run download), critical only in selftest strict? keep non-critical
    report.add(
        CheckResult(
            "model.path",
            True if loadable else (not selftest),
            f"{model_name or 'tiny.en'} — {load_detail}",
            critical=selftest and not loadable,
        )
    )
    report.add(
        CheckResult(
            "model.faster_whisper",
            faster_whisper_importable,
            "importable" if faster_whisper_importable else "faster-whisper is not installed",
            critical=True,
        )
    )

    hk_ok, hk_detail = parse_hotkey_label(hotkey or "Ctrl + Alt + Space")
    report.add(CheckResult("hotkey.label", hk_ok, hk_detail, critical=True))

    report.checks.extend(collect_compute_checks(cuda_devices=cuda_devices))

    events_path = runtime_events_path or resolve_runtime_events_path()
    try:
        has_events = events_path.is_file() and events_path.stat().st_size > 0
    except OSError:
        has_events = False
    runtime_events = read_runtime_events(events_path)
    report.add(
        CheckResult(
            "runtime_events.tail",
            True,
            "event log present; content omitted" if has_events else "no runtime event log entries",
            critical=False,
        )
    )
    if runtime_events:
        try:
            engine_check, pipeline_outcome = reduce_runtime_events(
                runtime_events,
                now=time.time() if runtime_now is None else runtime_now,
                freshness_seconds=30.0,
            )
        except (TypeError, ValueError, OverflowError):
            engine_check = CheckResult(
                "runtime.engine_ready",
                False,
                "runtime timestamp validation failed",
                critical=True,
            )
            pipeline_outcome = None
        report.add(engine_check)
        if pipeline_outcome is not None:
            success = bool(pipeline_outcome.get("success"))
            status = pipeline_outcome.get("status")
            category = pipeline_outcome.get("failure_category")
            error_class = pipeline_outcome.get("error_class")
            if status not in _SAFE_EVENT_STATUSES:
                status = "unknown"
            if category not in _SAFE_FAILURE_CATEGORIES:
                category = "unknown"
            if error_class not in _SAFE_ERROR_CLASSES and error_class not in {"none"}:
                error_class = "unknown"
            report.add(
                CheckResult(
                    "runtime.pipeline",
                    success,
                    (
                        f"{'success' if success else 'failed'} "
                        f"status={status} failure_category={category} error_class={error_class}"
                    ),
                    critical=not success,
                )
            )
        else:
            report.add(
                CheckResult(
                    "runtime.pipeline",
                    False,
                    "no terminal pipeline event",
                    critical=False,
                )
            )
    else:
        if has_events:
            report.add(
                CheckResult(
                    "runtime.engine_ready",
                    False,
                    "unusable runtime event log",
                    critical=True,
                )
            )
        else:
            report.add(
                CheckResult(
                    "runtime.events",
                    False,
                    "no usable runtime events",
                    critical=False,
                )
            )

    if selftest:
        report.add(
            CheckResult(
                "selftest.mode",
                True,
                "non-destructive checks only (no model load, no hotkey register)",
                critical=False,
            )
        )
    return report


def load_config_dict(path: Path) -> Optional[dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def run_doctor(
    *,
    selftest: bool = False,
    output_format: str = "text",
    stream: Optional[TextIO] = None,
    config_path: Optional[Path] = None,
    runtime_events_path: Optional[Path] = None,
    runtime_now: Any = None,
    list_devices: Optional[Callable[[], list[dict[str, Any]]]] = None,
    choose_default: Optional[Callable[[list[dict[str, Any]]], Optional[int]]] = None,
    probe_gpu: Optional[Callable[[], Sequence[Any]]] = None,
    faster_whisper_importable: Optional[bool] = None,
) -> int:
    """Run read-only diagnostics and print a human-readable or JSON report."""
    if output_format not in {"text", "json"}:
        raise ValueError("output_format must be text or json")
    out = stream or sys.stdout
    resolved_config_path = Path(config_path) if config_path is not None else resolve_config_path()
    config_data = load_config_dict(resolved_config_path)

    devices: list[dict[str, Any]] = []
    default_index: Optional[int] = None
    device_error = False
    try:
        if list_devices is not None:
            devices = list(list_devices())
            if choose_default is not None:
                default_index = choose_default(devices)
            else:
                default_index = choose_default_input_device(devices)
        else:
            import sounddevice as sd  # local import; query-only adapter

            devices = enumerate_input_devices(sounddevice_module=sd)
            explicit_default = getattr(getattr(sd, "default", None), "device", None)
            if choose_default is not None:
                default_index = choose_default(devices)
            else:
                default_index = choose_default_input_device(devices, explicit_default)
    except Exception:  # pragma: no cover - hardware dependent
        devices = []
        default_index = None
        device_error = True

    try:
        cuda_devices = (
            probe_gpu() if probe_gpu is not None else probe_gpu_inventory()
        )
    except Exception:  # pragma: no cover - subprocess dependent
        cuda_devices = ()

    if faster_whisper_importable is None:
        try:
            import faster_whisper  # noqa: F401  # importability check only

            fw_ok = True
        except Exception:
            fw_ok = False
    else:
        fw_ok = bool(faster_whisper_importable)

    model_name = ""
    hotkey = ""
    if config_data:
        model_name = str(config_data.get("model_name") or "")
        hotkey = str(config_data.get("hotkey") or "")

    report = build_doctor_report(
        config_path=resolved_config_path,
        config_data=config_data,
        devices=devices,
        default_device_index=default_index,
        model_name=model_name or "tiny.en",
        hotkey=hotkey or "Ctrl + Alt + Space",
        cuda_devices=cuda_devices,
        runtime_events_path=runtime_events_path,
        runtime_now=runtime_now,
        faster_whisper_importable=fw_ok,
        selftest=selftest,
    )
    if device_error:
        report.add(
            CheckResult(
                "microphone.query",
                False,
                "read-only input inventory unavailable",
                critical=True,
            )
        )

    if output_format == "json":
        print(report.format_json(), file=out)
    else:
        title = "GlitchScribe selftest" if selftest else "GlitchScribe doctor"
        print(f"{title}\n{'=' * len(title)}", file=out)
        print(report.format_text(), file=out)
    return report.exit_code()


def doctor_cli_main(
    argv: Optional[Sequence[str]] = None,
    *,
    runner: Callable[..., int] = run_doctor,
) -> int:
    """Parse the import-safe doctor CLI and dispatch one read-only run."""
    parser = argparse.ArgumentParser(
        prog="drew_local_voice doctor",
        description="Run GlitchScribe read-only diagnostics.",
    )
    parser.add_argument("mode", nargs="?", choices=("doctor", "selftest"))
    parser.add_argument("--doctor", action="store_true", help="run doctor checks")
    parser.add_argument("--selftest", action="store_true", help="run non-destructive selftest checks")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        parsed = parser.parse_args(args)
    except SystemExit as exc:
        return int(exc.code)
    if parsed.mode is None and not parsed.doctor and not parsed.selftest:
        parser.print_usage(sys.stderr)
        print(
            "drew_local_voice doctor: error: one of doctor, selftest, --doctor, or --selftest is required",
            file=sys.stderr,
        )
        return 2
    selftest = bool(parsed.selftest or parsed.mode == "selftest")
    return int(runner(selftest=selftest, output_format=parsed.format))


def parse_cli_args(argv: Optional[Sequence[str]] = None) -> tuple[bool, bool, bool]:
    """Return (want_doctor, want_selftest, consumed).

    Supports:
      python -m drew_local_voice doctor
      python -m drew_local_voice selftest
      local_voice.py --doctor
      local_voice.py --selftest
    """
    args = list(sys.argv[1:] if argv is None else argv)
    lowered = [arg.strip().casefold() for arg in args]
    first = lowered[0] if lowered else ""
    want_selftest = first == "selftest" or "--selftest" in lowered
    want_doctor = first == "doctor" or "--doctor" in lowered or want_selftest
    return want_doctor, want_selftest, want_doctor or want_selftest


# Valid choices for the CLI overrides below. Kept in lock-step with the values
# already exposed in ``settings.py`` / ``dictation_overlay.py`` so we never
# accept an unknown style at the command line.
_VALID_BUBBLE_STYLES = {
    "minimal",
    "glitch_glass",
    "neon_edge",
    "high_contrast",
}
_VALID_THEMES = {"dark", "light", "system"}
_VALID_ACCENTS = {"violet", "cyan", "blue", "emerald", "rose"}


def parse_cli_overrides(
    argv: Optional[Sequence[str]] = None,
) -> dict[str, str]:
    """Return a dict of UI overrides parsed from ``argv``.

    Supported flags (all optional, all safe to ignore if absent):

      ``--bubble-style <name>``  — one of ``minimal`` / ``glitch_glass`` /
                                   ``neon_edge`` / ``high_contrast``.
      ``--theme <name>``         — one of ``dark`` / ``light`` / ``system``.
      ``--accent <name>``        — one of ``violet`` / ``cyan`` / ``blue`` /
                                   ``emerald`` / ``rose``.
      ``--opacity <0..1>``       — bubble opacity as a float in [0, 1].

    Unknown values are silently dropped (caller falls back to saved settings).
    The returned dict uses settings-key names (``ui.bubble_visual_style``,
    ``ui.theme``, ``ui.accent_color``, ``ui.bubble_opacity``) so it can be
    applied directly to a ``SettingsRegistry``.
    """
    args = list(sys.argv[1:] if argv is None else argv)
    overrides: dict[str, str] = {}
    index = 0
    while index < len(args):
        raw = args[index]
        flag = str(raw).strip().casefold()
        if flag == "--bubble-style" and index + 1 < len(args):
            value = str(args[index + 1]).strip().casefold()
            if value in _VALID_BUBBLE_STYLES:
                overrides["ui.bubble_visual_style"] = value
            index += 2
            continue
        if flag == "--theme" and index + 1 < len(args):
            value = str(args[index + 1]).strip().casefold()
            if value in _VALID_THEMES:
                overrides["ui.theme"] = value
            index += 2
            continue
        if flag == "--accent" and index + 1 < len(args):
            value = str(args[index + 1]).strip().casefold()
            if value in _VALID_ACCENTS:
                overrides["ui.accent_color"] = value
            index += 2
            continue
        if flag == "--opacity" and index + 1 < len(args):
            try:
                parsed = float(str(args[index + 1]).strip())
            except (TypeError, ValueError):
                index += 2
                continue
            if 0.0 <= parsed <= 1.0:
                overrides["ui.bubble_opacity"] = f"{parsed:.3f}"
            index += 2
            continue
        index += 1
    return overrides
