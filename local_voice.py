from __future__ import annotations

import ctypes
import json
import os
import re
import subprocess
import tempfile
import threading
import time
import tkinter as tk
import wave
from contextlib import contextmanager
from ctypes import wintypes
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

import numpy as np
import sounddevice as sd
from tkinter import messagebox, ttk

from dictation_features import (
    CommandDebouncer,
    LiveCommitter,
    VoiceCommand,
    contextualize_transcript,
    parse_custom_replacements,
    parse_voice_command,
    prepare_transcript,
    spoken_replacement_is_exact,
    suppress_inferred_trailing_period,
    transcript_needs_trailing_separator,
)
from dictation_overlay import DictationOverlay, StreamingBubble, clamp_overlay_size
from drew_local_voice.plugins import load_extensions
from drew_local_voice.performance import (
    PerformancePresetRegistry,
    built_in_performance_presets,
)
from drew_local_voice.models import (
    BUILT_IN_MODELS,
    configured_model_choices,
    estimated_model_vram_mb,
    validate_model_identifier,
)
from drew_local_voice.settings_ui import SchemaSettingsDialog
from drew_local_voice.theme import apply_ttk_theme, build_palette
from drew_local_voice.tray import SystemTrayIcon
from streaming_dictation import StreamResult, StreamingDictation, tail_is_quiet

try:
    from faster_whisper import WhisperModel
except ImportError:  # surfaced clearly in the UI at runtime
    WhisperModel = None


APP_NAME = "Drew Local Voice"
APP_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "DrewLocalVoice"
CONFIG_PATH = APP_DIR / "config.json"
RUNTIME_EVENTS_PATH = APP_DIR / "runtime-events.jsonl"
SAMPLE_RATE = 16_000
_MODEL_INFERENCE_LOCK = threading.RLock()
_RUNTIME_EVENT_LOCK = threading.Lock()


def append_runtime_event(
    event: str,
    *,
    path: Path = RUNTIME_EVENTS_PATH,
    **fields,
) -> None:
    """Append privacy-safe runtime metadata; transcript content is never accepted."""
    forbidden = {"text", "transcript", "partial", "final_text"}
    payload = {
        "timestamp": round(time.time(), 3),
        "event": str(event),
        **{key: value for key, value in fields.items() if key not in forbidden},
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with _RUNTIME_EVENT_LOCK:
        with path.open("a", encoding="utf-8") as output:
            output.write(json.dumps(payload, sort_keys=True) + "\n")


@contextmanager
def _cooperating_process_inference_lock():
    """Serialize model/GPU work across Drew Local Voice processes on Windows."""
    if os.name != "nt":
        yield
        return
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel32.CreateMutexW(
        None,
        False,
        "Local\\DrewLocalVoiceModelInference",
    )
    if not handle:
        raise OSError("Could not create the model-inference mutex")
    try:
        wait_result = kernel32.WaitForSingleObject(handle, 0xFFFFFFFF)
        if wait_result not in (0x00000000, 0x00000080):
            raise OSError(f"Model-inference mutex wait failed: {wait_result}")
        try:
            yield
        finally:
            kernel32.ReleaseMutex(handle)
    finally:
        kernel32.CloseHandle(handle)
HOTKEY_ID = 0xD120
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
VK_SPACE = 0x20
DEFAULT_HOTKEY = "Ctrl + Alt + Space"
MODEL_CHOICES = BUILT_IN_MODELS
HOTKEY_CHOICES = (
    DEFAULT_HOTKEY,
    "F8",
    "F9",
    "F10",
    "F11",
    "F12",
)
PREFERRED_MICROPHONE = "Microphone (onn Wired Gaming Headset)"
DEFAULT_PROFANITY_TERMS = {
    "asshole",
    "bastard",
    "bitch",
    "damn",
    "fuck",
    "fucking",
    "shit",
}


@dataclass
class AppConfig:
    device_index: Optional[int] = None
    device_name: str = PREFERRED_MICROPHONE
    model_name: str = "base.en"
    custom_model_ids: str = ""
    custom_vocabulary: str = ""
    custom_replacements: str = ""
    compute_device: str = "cpu"
    compute_type: str = "int8"
    hotkey_auto_insert: bool = True
    hotkey: str = DEFAULT_HOTKEY
    performance_mode: str = "instant"
    live_insert: bool = False
    show_overlay: bool = True
    overlay_x: Optional[int] = None
    overlay_y: Optional[int] = None
    overlay_width: int = 300
    overlay_height: int = 64
    streaming_bubble: bool = True
    bubble_width: int = 420
    bubble_opacity: float = 0.82
    bubble_offset_x: int = 18
    bubble_offset_y: int = -88
    theme_mode: str = "dark"
    accent_color: str = "violet"
    automatic_punctuation: bool = True
    filter_profanity: bool = False
    command_wait_seconds: float = 0.6
    auto_stop_on_silence: bool = True
    silence_timeout_seconds: float = 3.0
    capture_tail_grace_seconds: float = 0.40
    suppress_inferred_trailing_period: bool = True
    allow_quiet_tail_reuse: bool = False
    performance_preset: str = "reliable_stream"
    allow_experimental_performance: bool = False
    preview_near_caret: bool = True
    preview_offset_pixels: float = 16.0
    smart_continuation: bool = True
    continuation_window_seconds: float = 30.0
    active_profile: str = "automatic"
    auto_profile: bool = True
    plugins_enabled: bool = True
    plugin_entry_points: bool = True
    plugin_directory: str = "plugins"
    advanced_settings: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def load(cls) -> "AppConfig":
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            loaded = cls(**{k: data[k] for k in asdict(cls()).keys() if k in data})
            if loaded.hotkey not in HOTKEY_CHOICES:
                loaded.hotkey = DEFAULT_HOTKEY
            if loaded.theme_mode not in ("system", "dark", "light"):
                loaded.theme_mode = "dark"
            if loaded.accent_color not in (
                "violet",
                "cyan",
                "blue",
                "emerald",
                "rose",
            ):
                loaded.accent_color = "violet"
            if not isinstance(loaded.advanced_settings, dict):
                loaded.advanced_settings = {}
            return loaded
        except (FileNotFoundError, OSError, ValueError, TypeError):
            return cls()

    def save(self) -> None:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        temp = CONFIG_PATH.with_suffix(".tmp")
        temp.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        os.replace(temp, CONFIG_PATH)


@dataclass(frozen=True)
class FocusedTargetInfo:
    accessible: bool
    is_password: bool
    is_editable: bool
    ime_active: bool = False


@dataclass(frozen=True)
class CaretContext:
    supported: bool = False
    preceding_text: str = ""
    selected_text: str = ""
    source: str = "unavailable"


def choose_session_preceding_text(
    caret_context: CaretContext,
    *,
    same_recent_target: bool,
    last_inserted_payload: str,
) -> str:
    if caret_context.supported:
        return caret_context.preceding_text
    if same_recent_target:
        return last_inserted_payload
    return ""


class _GUIThreadInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_ulong),
        ("flags", ctypes.c_ulong),
        ("hwndActive", ctypes.c_void_p),
        ("hwndFocus", ctypes.c_void_p),
        ("hwndCapture", ctypes.c_void_p),
        ("hwndMenuOwner", ctypes.c_void_p),
        ("hwndMoveSize", ctypes.c_void_p),
        ("hwndCaret", ctypes.c_void_p),
        ("rcCaret", ctypes.c_long * 4),
    ]


def _focused_native_window() -> int:
    user32 = ctypes.windll.user32
    foreground = user32.GetForegroundWindow()
    if not foreground:
        return 0
    thread_id = user32.GetWindowThreadProcessId(foreground, None)
    info = _GUIThreadInfo()
    info.cbSize = ctypes.sizeof(_GUIThreadInfo)
    if user32.GetGUIThreadInfo(thread_id, ctypes.byref(info)):
        return int(info.hwndFocus or foreground)
    return int(foreground)


def window_process_metadata(hwnd: int) -> tuple[str, str]:
    """Return executable basename and title without third-party process access."""
    if os.name != "nt" or not hwnd:
        return "", ""
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.QueryFullProcessImageNameW.restype = ctypes.c_int
    title_length = int(user32.GetWindowTextLengthW(hwnd))
    title_buffer = ctypes.create_unicode_buffer(max(1, title_length + 1))
    user32.GetWindowTextW(hwnd, title_buffer, len(title_buffer))

    process_id = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
    handle = kernel32.OpenProcess(0x1000, False, process_id.value)
    if not handle:
        return "", title_buffer.value
    try:
        capacity = ctypes.c_ulong(32768)
        executable_buffer = ctypes.create_unicode_buffer(capacity.value)
        if not kernel32.QueryFullProcessImageNameW(
            handle,
            0,
            executable_buffer,
            ctypes.byref(capacity),
        ):
            return "", title_buffer.value
        executable = Path(executable_buffer.value).name.lower()
        return executable, title_buffer.value
    finally:
        kernel32.CloseHandle(handle)


def _ime_is_active(hwnd: int) -> bool:
    if not hwnd:
        return False
    imm32 = ctypes.windll.imm32
    context = imm32.ImmGetContext(hwnd)
    if not context:
        return False
    try:
        return bool(imm32.ImmGetOpenStatus(context))
    finally:
        imm32.ImmReleaseContext(hwnd, context)


def create_uia_automation():
    if os.name != "nt":
        raise OSError("Windows UI Automation is unavailable on this platform")
    import comtypes
    from comtypes.client import CreateObject, GetModule

    comtypes.CoInitialize()
    GetModule("UIAutomationCore.dll")
    from comtypes.gen import UIAutomationClient

    return CreateObject(
        UIAutomationClient.CUIAutomation,
        interface=UIAutomationClient.IUIAutomation,
    )


class _GuiThreadInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hwndActive", wintypes.HWND),
        ("hwndFocus", wintypes.HWND),
        ("hwndCapture", wintypes.HWND),
        ("hwndMenuOwner", wintypes.HWND),
        ("hwndMoveSize", wintypes.HWND),
        ("hwndCaret", wintypes.HWND),
        ("rcCaret", wintypes.RECT),
    ]


def native_caret_screen_position(target_window: int) -> Optional[tuple[int, int]]:
    if os.name != "nt" or not target_window:
        return None
    try:
        user32 = ctypes.windll.user32
        process_id = wintypes.DWORD()
        thread_id = user32.GetWindowThreadProcessId(
            int(target_window), ctypes.byref(process_id)
        )
        if not thread_id:
            return None
        info = _GuiThreadInfo()
        info.cbSize = ctypes.sizeof(_GuiThreadInfo)
        if not user32.GetGUIThreadInfo(thread_id, ctypes.byref(info)):
            return None
        caret_window = int(info.hwndCaret or 0)
        if not caret_window:
            return None
        point = wintypes.POINT(info.rcCaret.left, info.rcCaret.bottom)
        if not user32.ClientToScreen(caret_window, ctypes.byref(point)):
            return None
        return int(point.x), int(point.y)
    except (AttributeError, OSError, TypeError, ValueError):
        return None


def uia_caret_screen_position() -> Optional[tuple[int, int]]:
    if os.name != "nt":
        return None
    try:
        automation = create_uia_automation()
        from comtypes.gen import UIAutomationClient

        element = automation.GetFocusedElement()
        if element is None:
            return None
        caret_range = None
        try:
            pattern = element.GetCurrentPattern(UIAutomationClient.UIA_TextPattern2Id)
            pattern2 = pattern.QueryInterface(
                UIAutomationClient.IUIAutomationTextPattern2
            )
            result = pattern2.GetCaretRange()
            caret_range = result[-1] if isinstance(result, tuple) else result
        except Exception:
            pattern = element.GetCurrentPattern(UIAutomationClient.UIA_TextPatternId)
            text_pattern = pattern.QueryInterface(
                UIAutomationClient.IUIAutomationTextPattern
            )
            selection = text_pattern.GetSelection()
            if selection is not None and int(selection.Length) > 0:
                caret_range = selection.GetElement(0)
        if caret_range is None:
            return None
        rectangles = tuple(caret_range.GetBoundingRectangles() or ())
        if len(rectangles) < 4:
            return None
        x, y, _width, height = rectangles[:4]
        return int(round(float(x))), int(round(float(y) + float(height)))
    except Exception:
        return None


def focused_caret_screen_position(target_window: int) -> Optional[tuple[int, int]]:
    return native_caret_screen_position(target_window) or uia_caret_screen_position()


def cursor_screen_position() -> Optional[tuple[int, int]]:
    if os.name != "nt":
        return None
    point = wintypes.POINT()
    if not ctypes.windll.user32.GetCursorPos(ctypes.byref(point)):
        return None
    return int(point.x), int(point.y)


def preferred_bubble_anchor(
    caret: Optional[tuple[int, int]],
    mouse: Optional[tuple[int, int]],
) -> Optional[tuple[int, int]]:
    return caret or mouse


def uia_control_is_editable(
    control_type: int,
    *,
    keyboard_focusable: bool,
    text_pattern_available: bool,
    value_pattern_available: bool,
    read_only: bool,
) -> bool:
    if read_only or not keyboard_focusable:
        return False
    if int(control_type) in {50004, 50030}:  # Edit, Document
        return True
    if int(control_type) == 50025:  # Custom/contenteditable host
        return bool(text_pattern_available or value_pattern_available)
    return False


def _inspect_focused_control() -> FocusedTargetInfo:
    if os.name != "nt":
        return FocusedTargetInfo(False, False, False)
    try:
        automation = create_uia_automation()
        from comtypes.gen import UIAutomationClient

        element = automation.GetFocusedElement()
        if element is None:
            return FocusedTargetInfo(False, False, False)
        control_type = int(element.CurrentControlType)
        keyboard_focusable = bool(element.CurrentIsKeyboardFocusable)
        text_pattern_available = bool(
            element.GetCurrentPropertyValue(
                UIAutomationClient.UIA_IsTextPatternAvailablePropertyId
            )
        )
        value_pattern_available = bool(
            element.GetCurrentPropertyValue(
                UIAutomationClient.UIA_IsValuePatternAvailablePropertyId
            )
        )
        read_only = False
        if value_pattern_available:
            try:
                pattern = element.GetCurrentPattern(
                    UIAutomationClient.UIA_ValuePatternId
                )
                value_pattern = pattern.QueryInterface(
                    UIAutomationClient.IUIAutomationValuePattern
                )
                read_only = bool(value_pattern.CurrentIsReadOnly)
            except Exception:
                pass
        return FocusedTargetInfo(
            accessible=True,
            is_password=bool(element.CurrentIsPassword),
            is_editable=uia_control_is_editable(
                control_type,
                keyboard_focusable=keyboard_focusable,
                text_pattern_available=text_pattern_available,
                value_pattern_available=value_pattern_available,
                read_only=read_only,
            ),
            ime_active=_ime_is_active(_focused_native_window()),
        )
    except Exception:
        return FocusedTargetInfo(False, False, False)


def insertion_target_safety(
    target_window: int,
    *,
    inspector: Callable[[], FocusedTargetInfo] = _inspect_focused_control,
    foreground_getter: Optional[Callable[[], int]] = None,
) -> tuple[bool, str]:
    if not target_window:
        return False, "missing_target"
    if foreground_getter is None:
        if os.name != "nt":
            return False, "platform_unsupported"
        foreground_getter = lambda: int(ctypes.windll.user32.GetForegroundWindow())
    if foreground_getter() != target_window:
        return False, "foreground_changed"
    focused = inspector()
    if not focused.accessible:
        return False, "uia_unavailable"
    if focused.is_password:
        return False, "password_field"
    if not focused.is_editable:
        return False, "unsupported_control"
    if focused.ime_active:
        return False, "ime_active"
    if foreground_getter() != target_window:
        return False, "focus_changed_during_check"
    return True, "safe"


def insertion_target_is_safe(
    target_window: int,
    *,
    inspector: Callable[[], FocusedTargetInfo] = _inspect_focused_control,
    foreground_getter: Optional[Callable[[], int]] = None,
) -> bool:
    safe, _reason = insertion_target_safety(
        target_window,
        inspector=inspector,
        foreground_getter=foreground_getter,
    )
    return safe


@dataclass(frozen=True)
class RuntimeProfile:
    model_name: str
    device: str
    compute_type: str
    device_index: Optional[int]
    label: str


def choose_runtime_profile(
    free_vram_mb: int,
    cuda_available: bool,
    minimum_free_vram_mb: int = 2_048,
    model_name: str = "base.en",
) -> RuntimeProfile:
    try:
        selected_model = validate_model_identifier(model_name)
    except ValueError:
        selected_model = "base.en"
    required_vram_mb = max(
        minimum_free_vram_mb,
        estimated_model_vram_mb(selected_model),
    )
    if cuda_available and free_vram_mb >= required_vram_mb:
        model_label = "High accuracy" if required_vram_mb >= 4_096 else "Instant"
        return RuntimeProfile(
            model_name=selected_model,
            device="cuda",
            compute_type="int8_float16",
            device_index=0,
            label=f"{model_label} — RTX 5060",
        )
    return RuntimeProfile(
        model_name="tiny.en",
        device="cpu",
        compute_type="int8",
        device_index=None,
        label="Fast fallback — CPU",
    )


def probe_gpu_free_vram_mb(gpu_index: int = 0, runner=subprocess.run) -> int:
    try:
        result = runner(
            [
                "nvidia-smi",
                f"--id={gpu_index}",
                "--query-gpu=memory.free",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=2,
            check=True,
        )
        return max(0, int(result.stdout.strip().splitlines()[0]))
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return 0


def normalize_transcript(text: str) -> str:
    """Clean Whisper spacing while preserving dictated punctuation."""
    return " ".join(text.replace("\n", " ").split()).strip()


def write_wav(path: Path, samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> None:
    mono = np.asarray(samples, dtype=np.float32).reshape(-1)
    pcm = np.clip(mono, -1.0, 1.0)
    pcm16 = (pcm * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(sample_rate)
        output.writeframes(pcm16.tobytes())


def resample_audio(
    samples: np.ndarray,
    source_rate: int,
    target_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    audio = np.asarray(samples, dtype=np.float32).reshape(-1)
    if not audio.size or source_rate == target_rate:
        return audio.astype(np.float32, copy=True)
    if source_rate > target_rate and source_rate % target_rate == 0:
        factor = source_rate // target_rate
        usable = (audio.size // factor) * factor
        if not usable:
            return np.zeros(0, dtype=np.float32)
        return audio[:usable].reshape(-1, factor).mean(axis=1, dtype=np.float32)
    output_size = max(1, int(round(audio.size * target_rate / source_rate)))
    source_positions = np.arange(audio.size, dtype=np.float64)
    target_positions = np.arange(output_size, dtype=np.float64) * (
        source_rate / target_rate
    )
    return np.interp(target_positions, source_positions, audio).astype(np.float32)


def list_input_devices() -> list[dict]:
    host_apis = sd.query_hostapis()
    result = []
    for index, device in enumerate(sd.query_devices()):
        if int(device["max_input_channels"]) < 1:
            continue
        api_name = host_apis[int(device["hostapi"])]["name"]
        result.append(
            {
                "index": index,
                "name": str(device["name"]),
                "api": str(api_name),
                "rate": int(float(device["default_samplerate"])),
                "label": f"[{index}] {device['name']} — {api_name}",
            }
        )
    return result


def _canonical_device_name(name: str) -> str:
    value = re.sub(r"(?<=\()\s*\d+\s*[-–—]\s*", "", name.casefold())
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def choose_default_device(devices: list[dict]) -> Optional[int]:
    if not devices:
        return None
    try:
        default_index = int(sd.default.device[0])
    except (TypeError, ValueError, IndexError):
        default_index = -1
    # Prefer a WASAPI copy of the current default microphone when available.
    default = next((d for d in devices if d["index"] == default_index), None)
    if default:
        default_name = _canonical_device_name(default["name"])
        exact = next(
            (
                d
                for d in devices
                if d["api"] == "Windows WASAPI"
                and (
                    _canonical_device_name(d["name"]) == default_name
                    or _canonical_device_name(d["name"]).startswith(default_name)
                    or default_name.startswith(_canonical_device_name(d["name"]))
                )
            ),
            None,
        )
        if exact:
            return int(exact["index"])
        return int(default["index"])
    return int(devices[0]["index"])


def choose_saved_device(
    devices: list[dict],
    saved_name: str,
    saved_index: Optional[int],
) -> Optional[int]:
    if not devices:
        return None
    desired = _canonical_device_name(saved_name)
    if desired:
        named = [
            device
            for device in devices
            if desired in _canonical_device_name(device["name"])
            or _canonical_device_name(device["name"]) in desired
        ]
        if named:
            named.sort(
                key=lambda device: (
                    device["api"] == "Windows WASAPI",
                    _canonical_device_name(device["name"]) == desired,
                ),
                reverse=True,
            )
            return int(named[0]["index"])
    if any(int(device["index"]) == saved_index for device in devices):
        return saved_index
    return choose_default_device(devices) if devices else None


class SpeechEndDetector:
    def __init__(
        self,
        *,
        silence_seconds: float = 2.0,
        min_speech_seconds: float = 0.3,
        rms_threshold: float = 0.002,
        require_recognized_speech: bool = False,
    ):
        self.silence_seconds = max(0.5, float(silence_seconds))
        self.min_speech_seconds = max(0.1, float(min_speech_seconds))
        self.rms_threshold = max(0.00001, float(rms_threshold))
        self.require_recognized_speech = bool(require_recognized_speech)
        self.speech_candidate_at: Optional[float] = None
        self.speech_started = False
        self.last_speech_at: Optional[float] = None

    def observe(self, rms: float, *, now: Optional[float] = None) -> bool:
        current = time.monotonic() if now is None else float(now)
        if float(rms) >= self.rms_threshold:
            if self.speech_started:
                self.last_speech_at = current
            elif self.require_recognized_speech:
                return False
            else:
                if self.speech_candidate_at is None:
                    self.speech_candidate_at = current
                if current - self.speech_candidate_at >= self.min_speech_seconds:
                    self.speech_started = True
                    self.last_speech_at = current
            return False
        if not self.speech_started:
            self.speech_candidate_at = None
            return False
        return bool(
            self.last_speech_at is not None
            and current - self.last_speech_at >= self.silence_seconds
        )

    def mark_recognized_speech(self, *, now: Optional[float] = None) -> None:
        current = time.monotonic() if now is None else float(now)
        self.speech_started = True
        self.speech_candidate_at = None
        self.last_speech_at = current


class AudioRecorder:
    def __init__(
        self,
        device_index: int,
        sample_rate: int = SAMPLE_RATE,
        capture_rate: Optional[int] = None,
        callback_block_ms: float = 100.0,
    ):
        self.device_index = device_index
        self.sample_rate = sample_rate
        self.capture_rate = int(capture_rate or sample_rate)
        self._capture_rate_explicit = capture_rate is not None
        self.callback_block_ms = max(10.0, float(callback_block_ms))
        self._chunks: list[np.ndarray] = []
        self._chunks_lock = threading.Lock()
        self._stream: Optional[sd.InputStream] = None
        self.started_at = 0.0
        self.peak = 0.0
        self.latest_rms = 0.0

    def _callback(self, indata, frames, time_info, status) -> None:
        del frames, time_info
        if status:
            # PortAudio warnings are nonfatal; keep audio and surface capture failures on stop.
            pass
        chunk = np.asarray(indata[:, 0], dtype=np.float32).copy()
        if chunk.size:
            self.peak = max(self.peak * 0.94, float(np.max(np.abs(chunk))))
            self.latest_rms = float(np.sqrt(np.mean(np.square(chunk))))
        with self._chunks_lock:
            self._chunks.append(chunk)

    def start(self) -> None:
        with self._chunks_lock:
            self._chunks = []
        self.peak = 0.0
        self.latest_rms = 0.0
        if not self._capture_rate_explicit:
            device = sd.query_devices(self.device_index)
            self.capture_rate = int(float(device["default_samplerate"]))
        self._stream = sd.InputStream(
            device=self.device_index,
            channels=1,
            samplerate=self.capture_rate,
            dtype="float32",
            callback=self._callback,
            blocksize=max(1, int(self.capture_rate * self.callback_block_ms / 1000.0)),
        )
        self._stream.start()
        self.started_at = time.monotonic()

    def snapshot(self) -> np.ndarray:
        with self._chunks_lock:
            chunks = list(self._chunks)
        if not chunks:
            return np.zeros(0, dtype=np.float32)
        return resample_audio(
            np.concatenate(chunks),
            source_rate=self.capture_rate,
            target_rate=self.sample_rate,
        )

    def stop(self) -> tuple[np.ndarray, float]:
        if self._stream is None:
            return np.zeros(0, dtype=np.float32), 0.0
        elapsed = time.monotonic() - self.started_at
        self._stream.stop()
        self._stream.close()
        self._stream = None
        return self.snapshot(), elapsed


class WhisperBackend:
    def __init__(self, model_factory=None, hotwords: str = ""):
        self._model = None
        self._signature = None
        self._lock = threading.Lock()
        self._model_factory = model_factory or WhisperModel
        self.hotwords = normalize_transcript(hotwords)

    @contextmanager
    def _inference_guard(self):
        with _MODEL_INFERENCE_LOCK:
            with _cooperating_process_inference_lock():
                with self._lock:
                    yield

    def _load_profile(self, profile: RuntimeProfile) -> float:
        if self._model_factory is None:
            raise RuntimeError("faster-whisper is not installed")
        signature = (
            profile.model_name,
            profile.device,
            profile.compute_type,
            profile.device_index,
        )
        if signature == self._signature and self._model is not None:
            return 0.0
        started = time.perf_counter()
        kwargs = {
            "device": profile.device,
            "compute_type": profile.compute_type,
            "local_files_only": True,
        }
        if profile.device_index is not None:
            kwargs["device_index"] = profile.device_index
        self._model = self._model_factory(profile.model_name, **kwargs)
        self._signature = signature
        return time.perf_counter() - started

    def load(self, model_name: str, device: str, compute_type: str) -> float:
        profile = RuntimeProfile(model_name, device, compute_type, None, device)
        with self._inference_guard():
            return self._load_profile(profile)

    def _transcribe_unlocked(
        self,
        audio,
        profile: RuntimeProfile,
        fast: bool,
    ) -> tuple[str, dict]:
        load_seconds = self._load_profile(profile)
        started = time.perf_counter()
        kwargs = {
            "language": (
                "en"
                if profile.model_name.endswith(".en")
                or profile.model_name.startswith("distil-")
                else None
            ),
            "beam_size": 1 if fast else 3,
            "best_of": 1 if fast else 3,
            "vad_filter": not fast,
            "condition_on_previous_text": False,
            "temperature": 0.0,
            "without_timestamps": False,
            "word_timestamps": True,
        }
        if self.hotwords:
            kwargs["hotwords"] = self.hotwords
            kwargs["initial_prompt"] = f"Preferred vocabulary: {self.hotwords}."
        if not fast:
            kwargs["vad_parameters"] = {"min_silence_duration_ms": 350}
        segments, info = self._model.transcribe(audio, **kwargs)
        segment_list = list(segments)
        text = normalize_transcript(" ".join(segment.text for segment in segment_list))
        words = tuple(
            {
                "word": str(getattr(word, "word", "")),
                "start": float(getattr(word, "start", 0.0) or 0.0),
                "end": float(getattr(word, "end", 0.0) or 0.0),
                "probability": float(getattr(word, "probability", 0.0) or 0.0),
            }
            for segment in segment_list
            for word in (getattr(segment, "words", None) or ())
            if str(getattr(word, "word", "")).strip()
        )
        transcribe_seconds = time.perf_counter() - started
        return text, {
            "load_seconds": load_seconds,
            "transcribe_seconds": transcribe_seconds,
            "words": words,
            "language": getattr(info, "language", "unknown"),
            "language_probability": float(
                getattr(info, "language_probability", 0.0) or 0.0
            ),
            "profile": profile.label,
        }

    def transcribe_samples(
        self,
        samples: np.ndarray,
        profile: RuntimeProfile,
        fast: bool = True,
    ) -> tuple[str, dict]:
        audio = np.ascontiguousarray(
            np.asarray(samples, dtype=np.float32).reshape(-1)
        )
        with self._inference_guard():
            return self._transcribe_unlocked(audio, profile, fast)

    def preload_and_warm(self, profile: RuntimeProfile) -> dict:
        with self._inference_guard():
            load_seconds = self._load_profile(profile)
            warm_started = time.perf_counter()
            warm_audio = np.zeros(int(SAMPLE_RATE * 1.5), dtype=np.float32)
            self._transcribe_unlocked(warm_audio, profile, fast=True)
            return {
                "ready": True,
                "profile": profile.label,
                "load_seconds": load_seconds,
                "warm_seconds": time.perf_counter() - warm_started,
            }

    def transcribe(
        self, wav_path: Path, model_name: str, device: str, compute_type: str
    ) -> tuple[str, dict]:
        profile = RuntimeProfile(model_name, device, compute_type, None, device)
        with self._inference_guard():
            return self._transcribe_unlocked(str(wav_path), profile, fast=False)


# Direct Unicode input avoids replacing or exposing the user's clipboard.
ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_ushort),
        ("wScan", ctypes.c_ushort),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", ctypes.c_ulong),
        ("wParamL", ctypes.c_ushort),
        ("wParamH", ctypes.c_ushort),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", ctypes.c_ulong), ("u", INPUT_UNION)]


def type_unicode(text: str, target_window: int = 0) -> None:
    if os.name != "nt" or not text:
        return
    if target_window and not insertion_target_is_safe(target_window):
        raise PermissionError(
            "Target changed, is inaccessible, is secure, or has active IME composition"
        )
    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_UNICODE = 0x0004
    utf16 = text.encode("utf-16-le")
    units = [utf16[i] | (utf16[i + 1] << 8) for i in range(0, len(utf16), 2)]
    events = []
    for unit in units:
        events.append(
            INPUT(
                type=1,
                ki=KEYBDINPUT(0, unit, KEYEVENTF_UNICODE, 0, 0),
            )
        )
        events.append(
            INPUT(
                type=1,
                ki=KEYBDINPUT(0, unit, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, 0),
            )
        )
    array_type = INPUT * len(events)
    event_array = array_type(*events)
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SendInput.argtypes = (
        ctypes.c_uint,
        ctypes.POINTER(INPUT),
        ctypes.c_int,
    )
    user32.SendInput.restype = ctypes.c_uint
    ctypes.set_last_error(0)
    sent = user32.SendInput(len(events), event_array, ctypes.sizeof(INPUT))
    if sent != len(events):
        error_code = ctypes.get_last_error()
        raise OSError(
            error_code,
            f"Windows accepted only {sent}/{len(events)} input events",
        )


def send_keypress(key: str, *, modifiers: tuple[str, ...] = (), repeat: int = 1) -> None:
    if os.name != "nt" or repeat < 1:
        return
    key_codes = {
        "backspace": 0x08,
        "tab": 0x09,
        "enter": 0x0D,
        "space": 0x20,
        "left": 0x25,
        "b": 0x42,
        "c": 0x43,
        "i": 0x49,
        "u": 0x55,
        "v": 0x56,
        "x": 0x58,
        "y": 0x59,
        "z": 0x5A,
    }
    modifier_codes = {"shift": 0x10, "ctrl": 0x11, "alt": 0x12}
    if key not in key_codes or any(item not in modifier_codes for item in modifiers):
        raise ValueError(f"Unsupported key combination: {modifiers}+{key}")
    KEYEVENTF_KEYUP = 0x0002
    user32 = ctypes.windll.user32
    for modifier in modifiers:
        user32.keybd_event(modifier_codes[modifier], 0, 0, 0)
    try:
        for _ in range(repeat):
            user32.keybd_event(key_codes[key], 0, 0, 0)
            user32.keybd_event(key_codes[key], 0, KEYEVENTF_KEYUP, 0)
    finally:
        for modifier in reversed(modifiers):
            user32.keybd_event(modifier_codes[modifier], 0, KEYEVENTF_KEYUP, 0)


def resolve_hotkey(label: str) -> tuple[int, int]:
    if label == DEFAULT_HOTKEY:
        return MOD_CONTROL | MOD_ALT, VK_SPACE
    if re.fullmatch(r"F(?:[8-9]|1[0-2])", label):
        return 0, 0x70 + int(label[1:]) - 1
    raise ValueError(f"Unsupported global hotkey: {label}")


class GlobalHotkey:
    def __init__(self, callback: Callable[[], None], label: str = DEFAULT_HOTKEY):
        self.callback = callback
        self.label = label
        self.modifiers, self.virtual_key = resolve_hotkey(label)
        self.thread: Optional[threading.Thread] = None
        self.thread_id = 0
        self.registered = threading.Event()
        self.error: Optional[str] = None

    def start(self) -> None:
        if os.name != "nt" or self.thread:
            return
        self.thread = threading.Thread(target=self._run, daemon=True, name="voice-hotkey")
        self.thread.start()
        self.registered.wait(timeout=2.0)

    def _run(self) -> None:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self.thread_id = kernel32.GetCurrentThreadId()
        if not user32.RegisterHotKey(
            None, HOTKEY_ID, self.modifiers, self.virtual_key
        ):
            self.error = f"{self.label} is already used by another application"
            self.registered.set()
            return
        self.registered.set()
        message = ctypes.wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                if message.message == WM_HOTKEY and message.wParam == HOTKEY_ID:
                    self.callback()
        finally:
            user32.UnregisterHotKey(None, HOTKEY_ID)

    def stop(self) -> None:
        if self.thread_id and os.name == "nt":
            ctypes.windll.user32.PostThreadMessageW(self.thread_id, WM_QUIT, 0, 0)
        if self.thread and self.thread is not threading.current_thread():
            self.thread.join(timeout=2.0)


def replace_hotkey(
    current,
    requested_label: str,
    previous_label: str,
    callback: Callable[[], None],
    *,
    factory=None,
):
    """Replace a hotkey, restoring the previous binding if registration fails."""
    factory = factory or GlobalHotkey
    current.stop()
    candidate = factory(callback, requested_label)
    candidate.start()
    if not candidate.error:
        return candidate, requested_label, None
    error = candidate.error
    candidate.stop()
    rollback = factory(callback, previous_label)
    rollback.start()
    if rollback.error:
        error = f"{error}; previous hotkey also failed: {rollback.error}"
    return rollback, previous_label, error


class LocalVoiceApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"{APP_NAME} — Local Dictation")
        self.root.geometry("940x820")
        self.root.minsize(820, 720)
        self.config = AppConfig.load()
        plugin_path = Path(self.config.plugin_directory).expanduser()
        if not plugin_path.is_absolute():
            plugin_path = APP_DIR / plugin_path
        self.extensions, self.plugin_report = load_extensions(
            plugin_path if self.config.plugins_enabled else None,
            include_entry_points=(
                self.config.plugins_enabled and self.config.plugin_entry_points
            ),
        )
        self.settings_registry = self.extensions.settings
        self.profile_registry = self.extensions.profiles
        self.performance_presets = PerformancePresetRegistry(
            built_in_performance_presets()
        )
        try:
            self.active_dictation_profile = self.profile_registry.resolve(
                explicit_id=self.config.active_profile,
            )
        except KeyError:
            self.config.active_profile = "automatic"
            self.active_dictation_profile = self.profile_registry.get("general")
        append_runtime_event(
            "extensions_loaded",
            loaded_plugins=len(self.plugin_report.loaded),
            failed_plugins=len(self.plugin_report.failed),
            registered_profiles=len(self.profile_registry.all()),
            registered_settings=len(self.settings_registry.to_schema()),
        )
        self.devices = list_input_devices()
        self.config.device_index = choose_saved_device(
            self.devices,
            self.config.device_name,
            self.config.device_index,
        )
        matched_device = next(
            (d for d in self.devices if d["index"] == self.config.device_index),
            None,
        )
        if matched_device:
            self.config.device_name = matched_device["name"]
            self.config.save()
        self.backend = WhisperBackend(hotwords=self.config.custom_vocabulary)
        free_vram_mb = probe_gpu_free_vram_mb(0)
        self.runtime_profile = choose_runtime_profile(
            free_vram_mb=free_vram_mb,
            cuda_available=free_vram_mb > 0,
            model_name=self.config.model_name,
        )
        self.engine_ready = threading.Event()
        self.closing = threading.Event()
        self.engine_warmup_thread: Optional[threading.Thread] = None
        self._pending_model_rollback: Optional[tuple[str, RuntimeProfile]] = None
        self.finalizer_thread: Optional[threading.Thread] = None
        self.streaming: Optional[StreamingDictation] = None
        self.recorder: Optional[AudioRecorder] = None
        self.speech_end_detector: Optional[SpeechEndDetector] = None
        self.recording = False
        self.busy = False
        self.hotkey_started_recording = False
        self.target_window = 0
        self.last_text = ""
        self.live_committer = LiveCommitter(holdback_words=0)
        self.command_debouncer = CommandDebouncer(self.config.command_wait_seconds)
        self.live_insertion_suspended = False
        self.session_live_payload = ""
        self.last_inserted_payload = ""
        self.last_inserted_target = 0
        self.last_inserted_at = 0.0
        self.session_preceding_text = ""
        self.last_target_rejection_reason = "safe"
        self.last_recognized_partial = ""
        self._build_style()
        self._build_ui()
        self._select_config_values()
        overlay_position = (
            (self.config.overlay_x, self.config.overlay_y)
            if self.config.overlay_x is not None and self.config.overlay_y is not None
            else None
        )
        self.overlay = DictationOverlay(
            self.root,
            self._toggle_from_overlay,
            self._show_settings,
            position=overlay_position,
            on_position_changed=self._save_overlay_position,
            size=(self.config.overlay_width, self.config.overlay_height),
            on_size_changed=self._save_overlay_size,
            palette=self.palette,
        )
        self.streaming_bubble = StreamingBubble(
            self.root,
            width=self.config.bubble_width,
            opacity=self.config.bubble_opacity,
            palette=self.palette,
            on_offset_changed=self._save_bubble_offset,
        )
        self.tray_icon = SystemTrayIcon(
            self.root,
            APP_DIR / "assets" / "drew-local-voice-tray.ico",
            on_toggle_dictation=self._toggle_from_tray,
            on_open_settings=self._show_settings,
            on_toggle_flyout=self._toggle_flyout_visibility,
        )
        self.tray_icon.start()
        append_runtime_event(
            "tray_icon_started",
            pid=os.getpid(),
            started=bool(self.tray_icon.started.is_set()),
            error_type=("" if self.tray_icon.error is None else "tray_start_failed"),
        )
        self._hotkey_callback = lambda: self._post_to_ui(self._toggle_from_hotkey)
        self.hotkey = GlobalHotkey(self._hotkey_callback, self.config.hotkey)
        self.hotkey.start()
        if self.hotkey.error:
            self._set_status(self.hotkey.error, "error")
        else:
            self._set_status(f"Warming {self.runtime_profile.label}…", "working")
            self._start_engine_warmup()
        self.root.protocol("WM_DELETE_WINDOW", self._hide_settings)

    def _toggle_from_overlay(self) -> None:
        self.toggle_recording(True)

    def _toggle_from_tray(self, target_window: int) -> None:
        if self.busy:
            self._set_status("Still transcribing the previous recording", "working")
        elif self.recording:
            self.stop_recording()
        else:
            self.start_recording(True, target_window_override=target_window)

    def _toggle_flyout_visibility(self) -> None:
        shell = getattr(self.overlay, "shell", None)
        if shell is not None and shell.winfo_viewable():
            self.overlay.hide()
        else:
            self.overlay.show_idle(self.config.hotkey)

    def _show_settings(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def _hide_settings(self) -> None:
        self.root.withdraw()

    def _save_overlay_position(self, x: int, y: int) -> None:
        self.config.overlay_x = int(x)
        self.config.overlay_y = int(y)
        self.config.save()

    def _save_overlay_size(self, width: int, height: int) -> None:
        self.config.overlay_width, self.config.overlay_height = clamp_overlay_size(
            width, height
        )
        self.config.advanced_settings.update(
            {
                "ui.overlay_width": self.config.overlay_width,
                "ui.overlay_height": self.config.overlay_height,
            }
        )
        self.config.save()

    def _save_bubble_offset(self, offset_x: int, offset_y: int) -> None:
        self.config.bubble_offset_x = int(offset_x)
        self.config.bubble_offset_y = int(offset_y)
        self.config.advanced_settings.update(
            {
                "ui.bubble_offset_x": self.config.bubble_offset_x,
                "ui.bubble_offset_y": self.config.bubble_offset_y,
            }
        )
        self.config.save()

    def _hide_streaming_bubble(self) -> None:
        bubble = getattr(self, "streaming_bubble", None)
        if bubble is not None:
            bubble.hide()

    def _build_style(self) -> None:
        self.palette = build_palette(
            self.config.theme_mode,
            self.config.accent_color,
        )
        self.style = apply_ttk_theme(self.root, self.palette)

    def _status_color(self, kind: str) -> str:
        return {
            "ready": self.palette.accent,
            "recording": self.palette.danger,
            "error": self.palette.danger,
            "working": self.palette.accent_soft,
        }.get(kind, self.palette.accent)

    def _apply_theme(self) -> None:
        self.palette = build_palette(
            self.config.theme_mode,
            self.config.accent_color,
        )
        self.style = apply_ttk_theme(self.root, self.palette)
        if hasattr(self, "status_label"):
            self.status_label.configure(
                bg=self.palette.window,
                fg=self._status_color(getattr(self, "_status_kind", "ready")),
            )
        if hasattr(self, "text"):
            self.text.configure(
                bg=self.palette.field,
                fg=self.palette.text,
                insertbackground=self.palette.accent,
                selectbackground=self.palette.accent,
            )
        overlay = getattr(self, "overlay", None)
        if overlay is not None:
            overlay.apply_palette(self.palette)
        bubble = getattr(self, "streaming_bubble", None)
        if bubble is not None:
            bubble.apply_palette(self.palette)
        dialog = getattr(self, "advanced_settings_dialog", None)
        if dialog is not None and dialog.window.winfo_exists():
            dialog.apply_palette(self.palette)

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, style="App.TFrame", padding=24)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="DREW LOCAL VOICE", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            outer,
            text="Private offline dictation • no Microsoft speech service • no cloud transcription",
            style="Sub.TLabel",
        ).pack(anchor="w", pady=(2, 18))

        settings = ttk.Frame(outer, style="Panel.TFrame", padding=16)
        settings.pack(fill="x")
        ttk.Label(settings, text="MICROPHONE", style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(settings, text="ENGINE MODEL", style="Panel.TLabel").grid(row=0, column=1, sticky="w", padx=(16, 0))
        ttk.Label(settings, text="GLOBAL HOTKEY", style="Panel.TLabel").grid(
            row=0, column=2, sticky="w", padx=(16, 0)
        )
        self.device_var = tk.StringVar()
        self.device_box = ttk.Combobox(
            settings,
            textvariable=self.device_var,
            values=[d["label"] for d in self.devices],
            state="readonly",
        )
        self.device_box.grid(row=1, column=0, sticky="ew", pady=(5, 0))
        self.device_box.bind("<<ComboboxSelected>>", lambda event: self._save_settings())
        self.model_var = tk.StringVar()
        self.model_box = ttk.Combobox(
            settings,
            textvariable=self.model_var,
            values=list(configured_model_choices(self.config.custom_model_ids)),
            state="normal",
            width=30,
        )
        self.model_box.grid(row=1, column=1, sticky="ew", padx=(16, 0), pady=(5, 0))
        self.model_box.bind("<<ComboboxSelected>>", self._change_model)
        self.model_box.bind("<Return>", self._change_model)
        self.hotkey_var = tk.StringVar(value=self.config.hotkey)
        self.hotkey_box = ttk.Combobox(
            settings,
            textvariable=self.hotkey_var,
            values=list(HOTKEY_CHOICES),
            state="readonly",
            width=20,
        )
        self.hotkey_box.grid(
            row=1, column=2, sticky="ew", padx=(16, 0), pady=(5, 0)
        )
        self.hotkey_box.bind("<<ComboboxSelected>>", self._change_hotkey)

        options = ttk.Frame(settings, style="Panel.TFrame")
        options.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(14, 0))
        self.live_insert_var = tk.BooleanVar(value=self.config.live_insert)
        self.overlay_var = tk.BooleanVar(value=self.config.show_overlay)
        self.auto_punctuation_var = tk.BooleanVar(
            value=self.config.automatic_punctuation
        )
        self.profanity_var = tk.BooleanVar(value=self.config.filter_profanity)
        self.auto_stop_var = tk.BooleanVar(value=self.config.auto_stop_on_silence)
        self.smart_continuation_var = tk.BooleanVar(
            value=self.config.smart_continuation
        )
        for label, variable in (
            ("Type while speaking (advanced)", self.live_insert_var),
            ("Floating live overlay", self.overlay_var),
            ("Automatic punctuation", self.auto_punctuation_var),
            ("Smart continuation", self.smart_continuation_var),
            ("Filter profanity", self.profanity_var),
        ):
            check = ttk.Checkbutton(
                options,
                text=label,
                variable=variable,
                command=self._save_settings,
            )
            check.pack(side="left", padx=(0, 14))
        command_options = ttk.Frame(settings, style="Panel.TFrame")
        command_options.grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(9, 0)
        )
        ttk.Label(
            command_options, text="COMMAND TIMING", style="Panel.TLabel"
        ).pack(side="left", padx=(0, 6))
        self.command_wait_var = tk.StringVar(value="Normal")
        self.command_wait_box = ttk.Combobox(
            command_options,
            textvariable=self.command_wait_var,
            values=["Fast", "Normal", "Patient"],
            state="readonly",
            width=9,
        )
        self.command_wait_box.pack(side="left")
        self.command_wait_box.bind(
            "<<ComboboxSelected>>", lambda event: self._save_settings()
        )
        ttk.Checkbutton(
            command_options,
            text="Auto-stop after silence",
            variable=self.auto_stop_var,
            command=self._save_settings,
        ).pack(side="left", padx=(18, 10))
        ttk.Label(
            command_options, text="SILENCE", style="Panel.TLabel"
        ).pack(side="left", padx=(0, 6))
        self.silence_wait_var = tk.StringVar(value="Normal (2.0 s)")
        self.silence_wait_box = ttk.Combobox(
            command_options,
            textvariable=self.silence_wait_var,
            values=["Quick (1.2 s)", "Normal (2.0 s)", "Patient (3.0 s)"],
            state="readonly",
            width=16,
        )
        self.silence_wait_box.pack(side="left")
        self.silence_wait_box.bind(
            "<<ComboboxSelected>>", lambda event: self._save_settings()
        )

        profiles = ttk.Frame(settings, style="Panel.TFrame")
        profiles.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        ttk.Label(profiles, text="ACTIVE PROFILE", style="Panel.TLabel").pack(
            side="left", padx=(0, 8)
        )
        self.profile_labels = {"Automatic": "automatic"}
        self.profile_labels.update(
            {profile.label: profile.id for profile in self.profile_registry.all()}
        )
        self.profile_var = tk.StringVar(value="Automatic")
        self.profile_box = ttk.Combobox(
            profiles,
            textvariable=self.profile_var,
            values=list(self.profile_labels),
            state="readonly",
            width=16,
        )
        self.profile_box.pack(side="left")
        self.profile_box.bind(
            "<<ComboboxSelected>>", lambda _event: self._save_settings()
        )
        self.auto_profile_var = tk.BooleanVar(value=self.config.auto_profile)
        ttk.Checkbutton(
            profiles,
            text="Detect application automatically",
            variable=self.auto_profile_var,
            command=self._save_settings,
        ).pack(side="left", padx=(14, 8))
        plugin_summary = (
            f"Plugins: {len(self.plugin_report.loaded)} loaded"
            + (
                f", {len(self.plugin_report.failed)} failed"
                if self.plugin_report.failed
                else ""
            )
        )
        ttk.Label(profiles, text=plugin_summary, style="Sub.TLabel").pack(
            side="left", padx=(8, 0)
        )
        ttk.Button(
            profiles,
            text="ADVANCED SETTINGS",
            style="Secondary.TButton",
            command=self._show_advanced_settings,
        ).pack(side="right")

        vocabulary = ttk.Frame(settings, style="Panel.TFrame")
        vocabulary.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        ttk.Label(
            vocabulary, text="PERSONAL VOCABULARY", style="Panel.TLabel"
        ).pack(side="left", padx=(0, 8))
        self.custom_vocabulary_var = tk.StringVar(
            value=self.config.custom_vocabulary
        )
        self.custom_vocabulary_entry = ttk.Entry(
            vocabulary, textvariable=self.custom_vocabulary_var
        )
        self.custom_vocabulary_entry.pack(side="left", fill="x", expand=True)
        self.custom_vocabulary_entry.bind(
            "<Return>", lambda _event: self._save_settings()
        )
        self.custom_vocabulary_entry.bind(
            "<FocusOut>", lambda _event: self._save_settings()
        )

        replacements = ttk.Frame(settings, style="Panel.TFrame")
        replacements.grid(
            row=6, column=0, columnspan=3, sticky="ew", pady=(10, 0)
        )
        ttk.Label(
            replacements,
            text="SPOKEN REPLACEMENTS",
            style="Panel.TLabel",
        ).pack(side="left", padx=(0, 8))
        self.custom_replacements_var = tk.StringVar(
            value=self.config.custom_replacements
        )
        self.custom_replacements_entry = ttk.Entry(
            replacements,
            textvariable=self.custom_replacements_var,
        )
        self.custom_replacements_entry.pack(side="left", fill="x", expand=True)
        self.custom_replacements_entry.bind(
            "<Return>", lambda _event: self._save_settings()
        )
        self.custom_replacements_entry.bind(
            "<FocusOut>", lambda _event: self._save_settings()
        )
        ttk.Label(
            replacements,
            text="phrase=text; phrase=text",
            style="Panel.TLabel",
        ).pack(side="left", padx=(8, 0))

        settings.columnconfigure(0, weight=4)
        settings.columnconfigure(1, weight=1)
        settings.columnconfigure(2, weight=1)

        control = ttk.Frame(outer, style="App.TFrame")
        control.pack(fill="x", pady=18)
        self.record_button = ttk.Button(
            control,
            text="START DICTATION",
            command=lambda: self.toggle_recording(False),
            style="Primary.TButton",
        )
        self.record_button.pack(side="left")
        self.hotkey_label = ttk.Label(
            control,
            text=f"Global hotkey: {self.config.hotkey}",
            style="Sub.TLabel",
        )
        self.hotkey_label.pack(side="left", padx=18)
        ttk.Button(
            control,
            text="EXIT LOCAL VOICE",
            command=self.close,
            style="Secondary.TButton",
        ).pack(side="right")
        self.meter_var = tk.DoubleVar(value=0)
        self.meter = ttk.Progressbar(
            outer,
            maximum=100,
            variable=self.meter_var,
            style="Ready.Horizontal.TProgressbar",
        )
        self.meter.pack(fill="x")

        self.status_var = tk.StringVar(value="Starting…")
        self.status_label = tk.Label(
            outer,
            textvariable=self.status_var,
            bg=self.palette.window,
            fg=self.palette.accent,
            font=("Segoe UI Semibold", 11),
            anchor="w",
        )
        self.status_label.pack(fill="x", pady=(10, 12))

        text_panel = ttk.Frame(outer, style="Panel.TFrame", padding=16)
        text_panel.pack(fill="both", expand=True)
        self.transcript_label_var = tk.StringVar(value="LAST TRANSCRIPT")
        ttk.Label(text_panel, textvariable=self.transcript_label_var, style="Panel.TLabel").pack(anchor="w")
        self.text = tk.Text(
            text_panel,
            wrap="word",
            height=6,
            bg=self.palette.field,
            fg=self.palette.text,
            insertbackground=self.palette.accent,
            selectbackground=self.palette.accent,
            relief="flat",
            font=("Segoe UI", 13),
            padx=14,
            pady=12,
        )
        self.text.pack(fill="both", expand=True, pady=(8, 12))
        actions = ttk.Frame(text_panel, style="Panel.TFrame")
        actions.pack(fill="x")
        ttk.Button(
            actions,
            text="INSERT INTO ACTIVE APP",
            command=self.insert_text,
            style="Secondary.TButton",
        ).pack(side="left")
        ttk.Button(
            actions,
            text="COPY",
            command=self.copy_text,
            style="Secondary.TButton",
        ).pack(side="left", padx=(8, 0))
        ttk.Button(
            actions,
            text="CLEAR",
            command=lambda: self.text.delete("1.0", "end"),
            style="Secondary.TButton",
        ).pack(side="left", padx=(8, 0))
        self.metrics_var = tk.StringVar(value="Warming local Instant engine…")
        ttk.Label(actions, textvariable=self.metrics_var, style="Panel.TLabel").pack(side="right")

    def _select_config_values(self) -> None:
        selected = next(
            (d["label"] for d in self.devices if d["index"] == self.config.device_index),
            self.devices[0]["label"] if self.devices else "No input device found",
        )
        self.device_var.set(selected)
        self.model_box.configure(
            values=list(configured_model_choices(self.config.custom_model_ids))
        )
        self.model_var.set(self.runtime_profile.model_name)
        self.hotkey_var.set(self.config.hotkey)
        self.live_insert_var.set(self.config.live_insert)
        self.overlay_var.set(self.config.show_overlay)
        self.auto_punctuation_var.set(self.config.automatic_punctuation)
        self.smart_continuation_var.set(self.config.smart_continuation)
        self.profanity_var.set(self.config.filter_profanity)
        self.auto_stop_var.set(self.config.auto_stop_on_silence)
        selected_profile_label = next(
            (
                label
                for label, profile_id in self.profile_labels.items()
                if profile_id == self.config.active_profile
            ),
            "Automatic",
        )
        self.profile_var.set(selected_profile_label)
        self.auto_profile_var.set(self.config.auto_profile)
        timing = min(
            ((0.3, "Fast"), (0.6, "Normal"), (1.0, "Patient")),
            key=lambda item: abs(item[0] - self.config.command_wait_seconds),
        )[1]
        self.command_wait_var.set(timing)
        silence_timing = min(
            (
                (1.2, "Quick (1.2 s)"),
                (2.0, "Normal (2.0 s)"),
                (3.0, "Patient (3.0 s)"),
            ),
            key=lambda item: abs(item[0] - self.config.silence_timeout_seconds),
        )[1]
        self.silence_wait_var.set(silence_timing)

    def _save_settings(self) -> None:
        label = self.device_var.get()
        selected = next((d for d in self.devices if d["label"] == label), None)
        if selected:
            self.config.device_index = int(selected["index"])
            self.config.device_name = selected["name"]
        selected_model = (
            self.model_var.get()
            if hasattr(self, "model_var")
            else self.runtime_profile.model_name
        )
        if selected_model == self.runtime_profile.model_name:
            self.config.model_name = selected_model
        if hasattr(self, "custom_vocabulary_var"):
            self.config.custom_vocabulary = normalize_transcript(
                self.custom_vocabulary_var.get()
            )
            self.backend.hotwords = self.config.custom_vocabulary
        if hasattr(self, "custom_replacements_var"):
            self.config.custom_replacements = (
                self.custom_replacements_var.get().strip()
            )
        self.config.live_insert = bool(self.live_insert_var.get())
        self.config.show_overlay = bool(self.overlay_var.get())
        self.config.automatic_punctuation = bool(
            self.auto_punctuation_var.get()
        )
        if hasattr(self, "smart_continuation_var"):
            self.config.smart_continuation = bool(
                self.smart_continuation_var.get()
            )
        self.config.filter_profanity = bool(self.profanity_var.get())
        self.config.auto_stop_on_silence = bool(self.auto_stop_var.get())
        if hasattr(self, "profile_var"):
            self.config.active_profile = self.profile_labels.get(
                self.profile_var.get(),
                "automatic",
            )
        if hasattr(self, "auto_profile_var"):
            self.config.auto_profile = bool(self.auto_profile_var.get())
        self.config.silence_timeout_seconds = {
            "Quick (1.2 s)": 1.2,
            "Normal (2.0 s)": 2.0,
            "Patient (3.0 s)": 3.0,
        }.get(
            self.silence_wait_var.get(),
            getattr(self.config, "silence_timeout_seconds", 2.0),
        )
        self.config.command_wait_seconds = {
            "Fast": 0.3,
            "Normal": 0.6,
            "Patient": 1.0,
        }.get(
            self.command_wait_var.get(),
            getattr(self.config, "command_wait_seconds", 0.6),
        )
        advanced_settings = getattr(self.config, "advanced_settings", None)
        if not isinstance(advanced_settings, dict):
            advanced_settings = {}
            self.config.advanced_settings = advanced_settings
        advanced_settings.update(
            {
                "general.active_profile": self.config.active_profile,
                "general.auto_profile": self.config.auto_profile,
                "typing.live_insert": self.config.live_insert,
                "typing.smart_continuation": self.config.smart_continuation,
                "typing.automatic_punctuation": self.config.automatic_punctuation,
                "endpoint.auto_stop": self.config.auto_stop_on_silence,
                "endpoint.silence_seconds": self.config.silence_timeout_seconds,
                "commands.wait_seconds": self.config.command_wait_seconds,
                "commands.custom_replacements": self.config.custom_replacements,
                "ui.theme": self.config.theme_mode,
                "ui.accent_color": self.config.accent_color,
                "ui.overlay": self.config.show_overlay,
            }
        )
        self.command_debouncer = CommandDebouncer(
            self.config.command_wait_seconds
        )
        self.config.save()
        if hasattr(self, "overlay") and not self.recording:
            if self.config.show_overlay and self.engine_ready.is_set():
                self.overlay.show_idle(self.config.hotkey)
            elif not self.config.show_overlay:
                self.overlay.hide()

    def _advanced_setting_values(self) -> dict[str, Any]:
        values = self.settings_registry.defaults()
        try:
            values.update(
                self.performance_presets.settings_for(self.config.performance_preset)
            )
        except KeyError:
            self.config.performance_preset = "reliable_stream"
            values.update(
                self.performance_presets.settings_for("reliable_stream")
            )
        values.update(self.config.advanced_settings)
        values.update(
            {
                "general.active_profile": self.config.active_profile,
                "general.auto_profile": self.config.auto_profile,
                "general.hotkey": self.config.hotkey,
                "performance.preset": self.config.performance_preset,
                "performance.allow_experimental": self.config.allow_experimental_performance,
                "recognition.model": self.config.model_name,
                "recognition.additional_models": tuple(
                    item
                    for item in configured_model_choices(self.config.custom_model_ids)
                    if item not in MODEL_CHOICES
                ),
                "recognition.device": self.config.compute_device,
                "recognition.compute_type": self.config.compute_type,
                "recognition.custom_vocabulary": tuple(
                    item.strip()
                    for item in self.config.custom_vocabulary.split(",")
                    if item.strip()
                ),
                "typing.live_insert": self.config.live_insert,
                "typing.smart_continuation": self.config.smart_continuation,
                "typing.continuation_window_seconds": self.config.continuation_window_seconds,
                "typing.automatic_punctuation": self.config.automatic_punctuation,
                "typing.suppress_inferred_trailing_period": self.config.suppress_inferred_trailing_period,
                "endpoint.auto_stop": self.config.auto_stop_on_silence,
                "endpoint.silence_seconds": self.config.silence_timeout_seconds,
                "endpoint.capture_tail_grace_seconds": self.config.capture_tail_grace_seconds,
                "finalization.allow_quiet_tail_reuse": self.config.allow_quiet_tail_reuse,
                "commands.wait_seconds": self.config.command_wait_seconds,
                "commands.custom_replacements": self.config.custom_replacements,
                "ui.theme": self.config.theme_mode,
                "ui.accent_color": self.config.accent_color,
                "ui.overlay": self.config.show_overlay,
                "ui.overlay_width": self.config.overlay_width,
                "ui.overlay_height": self.config.overlay_height,
                "ui.streaming_bubble": self.config.streaming_bubble,
                "ui.bubble_width": self.config.bubble_width,
                "ui.bubble_opacity": self.config.bubble_opacity,
                "ui.preview_near_caret": self.config.preview_near_caret,
                "ui.preview_offset_pixels": self.config.preview_offset_pixels,
                "ui.bubble_offset_x": self.config.bubble_offset_x,
                "ui.bubble_offset_y": self.config.bubble_offset_y,
                "plugins.directory": self.config.plugin_directory,
                "plugins.enabled": self.config.plugins_enabled,
                "plugins.entry_points": self.config.plugin_entry_points,
            }
        )
        return values

    def _save_advanced_settings(self, values: dict[str, Any]) -> None:
        requested_preset = str(values["performance.preset"])
        allow_experimental = bool(values["performance.allow_experimental"])
        if requested_preset == "experimental_turbo" and not allow_experimental:
            raise ValueError(
                "Enable 'Allow experimental speed trade-offs' before selecting Experimental Turbo."
            )
        if requested_preset != self.config.performance_preset:
            values.update(self.performance_presets.settings_for(requested_preset))
            values["performance.preset"] = requested_preset
            values["performance.allow_experimental"] = allow_experimental
        self.config.performance_preset = requested_preset
        self.config.allow_experimental_performance = allow_experimental
        additional_models = tuple(values["recognition.additional_models"])
        for identifier in additional_models:
            validate_model_identifier(str(identifier))
        self.config.custom_model_ids = ", ".join(str(item) for item in additional_models)
        self.model_box.configure(
            values=list(configured_model_choices(self.config.custom_model_ids))
        )
        self.config.advanced_settings = dict(values)
        requested_model = str(values["recognition.model"])
        if requested_model != self.config.model_name:
            self.model_var.set(requested_model)
            self._change_model()
            values["recognition.model"] = self.config.model_name
        requested_hotkey = str(values["general.hotkey"])
        if requested_hotkey != self.config.hotkey and requested_hotkey in HOTKEY_CHOICES:
            self.hotkey_var.set(requested_hotkey)
            self._change_hotkey()
            values["general.hotkey"] = self.config.hotkey

        self.config.active_profile = str(values["general.active_profile"])
        self.config.auto_profile = bool(values["general.auto_profile"])
        self.config.compute_device = str(values["recognition.device"])
        self.config.compute_type = str(values["recognition.compute_type"])
        self.config.custom_vocabulary = ", ".join(
            str(item) for item in values["recognition.custom_vocabulary"]
        )
        self.config.live_insert = bool(values["typing.live_insert"])
        self.config.smart_continuation = bool(values["typing.smart_continuation"])
        self.config.continuation_window_seconds = float(
            values["typing.continuation_window_seconds"]
        )
        self.config.automatic_punctuation = bool(
            values["typing.automatic_punctuation"]
        )
        self.config.suppress_inferred_trailing_period = bool(
            values["typing.suppress_inferred_trailing_period"]
        )
        self.config.auto_stop_on_silence = bool(values["endpoint.auto_stop"])
        self.config.silence_timeout_seconds = float(
            values["endpoint.silence_seconds"]
        )
        self.config.capture_tail_grace_seconds = float(
            values["endpoint.capture_tail_grace_seconds"]
        )
        self.config.allow_quiet_tail_reuse = bool(
            values["finalization.allow_quiet_tail_reuse"]
        )
        self.config.command_wait_seconds = float(values["commands.wait_seconds"])
        self.config.custom_replacements = str(
            values["commands.custom_replacements"]
        )
        self.config.theme_mode = str(values["ui.theme"])
        self.config.accent_color = str(values["ui.accent_color"])
        self.config.show_overlay = bool(values["ui.overlay"])
        (
            self.config.overlay_width,
            self.config.overlay_height,
        ) = clamp_overlay_size(
            int(values["ui.overlay_width"]),
            int(values["ui.overlay_height"]),
        )
        self.config.streaming_bubble = bool(values["ui.streaming_bubble"])
        self.config.bubble_width = min(
            max(int(values["ui.bubble_width"]), 280), 900
        )
        self.config.bubble_opacity = min(
            max(float(values["ui.bubble_opacity"]), 0.35), 0.98
        )
        self.config.preview_near_caret = bool(values["ui.preview_near_caret"])
        self.config.preview_offset_pixels = float(values["ui.preview_offset_pixels"])
        self.config.bubble_offset_x = int(values["ui.bubble_offset_x"])
        self.config.bubble_offset_y = int(values["ui.bubble_offset_y"])
        self.config.plugin_directory = str(values["plugins.directory"])
        self.config.plugins_enabled = bool(values["plugins.enabled"])
        self.config.plugin_entry_points = bool(values["plugins.entry_points"])
        self.config.advanced_settings = dict(values)
        self.config.save()
        self._apply_theme()
        self._select_config_values()
        self.custom_vocabulary_var.set(self.config.custom_vocabulary)
        self.custom_replacements_var.set(self.config.custom_replacements)
        self.backend.hotwords = self.config.custom_vocabulary
        self.command_debouncer = CommandDebouncer(self.config.command_wait_seconds)
        self.overlay.width = self.config.overlay_width
        self.overlay.height = self.config.overlay_height
        self.streaming_bubble.configure(
            width=self.config.bubble_width,
            opacity=self.config.bubble_opacity,
        )
        if not self.recording:
            self.streaming_bubble.hide()
            if self.config.show_overlay and self.engine_ready.is_set():
                self.overlay.show_idle(self.config.hotkey)
            elif not self.config.show_overlay:
                self.overlay.hide()

    def _show_advanced_settings(self) -> None:
        dialog = getattr(self, "advanced_settings_dialog", None)
        if dialog is not None and dialog.window.winfo_exists():
            dialog.show()
            return
        self.advanced_settings_dialog = SchemaSettingsDialog(
            self.root,
            self.settings_registry,
            self._advanced_setting_values(),
            self._save_advanced_settings,
            palette=self.palette,
            palette_provider=lambda: self.palette,
        )

    def _change_model(self, event=None) -> None:
        try:
            requested = validate_model_identifier(self.model_var.get())
        except ValueError as exc:
            self.model_var.set(self.config.model_name)
            self._set_status(str(exc), "error")
            return
        previous = self.config.model_name
        if requested == previous:
            return
        if self.recording or self.busy:
            self.model_var.set(previous)
            self._set_status("Stop dictation before changing models", "error")
            return
        free_vram_mb = probe_gpu_free_vram_mb(0)
        candidate = choose_runtime_profile(
            free_vram_mb=free_vram_mb,
            cuda_available=free_vram_mb > 0,
            model_name=requested,
        )
        if candidate.model_name != requested or candidate.device != "cuda":
            self.model_var.set(previous)
            self._set_status(
                f"{requested} needs at least {estimated_model_vram_mb(requested) / 1024:.1f} GB free on the RTX 5060 Ti",
                "error",
            )
            return
        choices = configured_model_choices(self.config.custom_model_ids)
        if requested not in choices:
            custom = [item for item in choices if item not in MODEL_CHOICES]
            custom.append(requested)
            self.config.custom_model_ids = ", ".join(custom)
            self.model_box.configure(
                values=list(configured_model_choices(self.config.custom_model_ids))
            )
        self._pending_model_rollback = (previous, self.runtime_profile)
        self.config.model_name = requested
        self.config.save()
        self.runtime_profile = candidate
        self.engine_ready.clear()
        self._set_status(f"Warming {candidate.label}…", "working")
        self._start_engine_warmup()

    def _change_hotkey(self, event=None) -> None:
        requested = self.hotkey_var.get()
        previous = self.config.hotkey
        if requested == previous:
            return
        self.hotkey, applied, error = replace_hotkey(
            self.hotkey,
            requested,
            previous,
            self._hotkey_callback,
        )
        self.config.hotkey = applied
        self.hotkey_var.set(applied)
        self.hotkey_label.configure(text=f"Global hotkey: {applied}")
        self.config.save()
        if self.config.show_overlay and self.engine_ready.is_set():
            self.overlay.show_idle(applied)
        if error:
            self._set_status(
                f"Could not use {requested}; restored {applied}: {error}",
                "error",
            )
        else:
            self._set_status(
                f"Hotkey changed to {applied} — assign that key in Razer Synapse",
                "ready",
            )

    def _start_engine_warmup(self) -> None:
        self.engine_ready.clear()
        self.engine_warmup_thread = threading.Thread(
            target=self._warm_engine_worker,
            daemon=False,
            name="instant-engine-warmup",
        )
        self.engine_warmup_thread.start()

    def _post_to_ui(self, callback: Callable[[], None]) -> bool:
        if self.closing.is_set():
            return False
        try:
            self.root.after(0, callback)
            return True
        except (tk.TclError, RuntimeError):
            return False

    def _warm_engine_worker(self) -> None:
        fallback_reason = ""
        try:
            metrics = self.backend.preload_and_warm(self.runtime_profile)
        except Exception as exc:
            pending_rollback = self._pending_model_rollback
            if pending_rollback is not None:
                fallback_reason = str(exc)
                self.runtime_profile = pending_rollback[1]
                try:
                    metrics = self.backend.preload_and_warm(self.runtime_profile)
                except Exception as fallback_exc:
                    message = f"Model switch and rollback failed: {fallback_exc}"
                    self._post_to_ui(lambda current=message: self._finish_error(current))
                    return
            elif self.runtime_profile.device != "cuda":
                message = f"Engine warm-up failed: {exc}"
                self._post_to_ui(lambda current=message: self._finish_error(current))
                return
            else:
                fallback_reason = str(exc)
                self.runtime_profile = choose_runtime_profile(0, False)
                try:
                    metrics = self.backend.preload_and_warm(self.runtime_profile)
                except Exception as fallback_exc:
                    message = f"Engine warm-up failed: {fallback_exc}"
                    self._post_to_ui(lambda current=message: self._finish_error(current))
                    return
        self.engine_ready.set()
        self._post_to_ui(lambda: self._engine_ready_ui(metrics, fallback_reason))

    def _engine_ready_ui(self, metrics: dict, fallback_reason: str) -> None:
        pending_rollback = self._pending_model_rollback
        rollback_message = ""
        if fallback_reason and pending_rollback is not None:
            requested = self.config.model_name
            self.config.model_name = pending_rollback[0]
            self.config.save()
            rollback_message = (
                f"Could not load {requested}; restored {self.config.model_name}"
            )
            append_runtime_event(
                "model_switch_rolled_back",
                requested_model=requested,
                restored_model=self.config.model_name,
                error_type="model_load_failed",
            )
        self._pending_model_rollback = None
        self.model_var.set(self.runtime_profile.model_name)
        total = float(metrics["load_seconds"] + metrics["warm_seconds"])
        self.metrics_var.set(f"Warm and ready • startup {total:.2f}s")
        if rollback_message:
            self._set_status(rollback_message, "error")
        elif fallback_reason:
            self._set_status(
                f"GPU unavailable; {self.runtime_profile.label} is ready",
                "ready",
            )
        else:
            self._set_status(
                f"{self.runtime_profile.label} ready — {self.config.hotkey} to dictate",
                "ready",
            )
        if self.config.show_overlay:
            self.overlay.show_idle(self.config.hotkey)

    def _set_status(self, text: str, kind: str = "ready") -> None:
        self._status_kind = kind
        self.status_var.set(text)
        self.status_label.configure(fg=self._status_color(kind))
        tray = getattr(self, "tray_icon", None)
        if tray is not None:
            state = {
                "ready": "Ready",
                "recording": "Listening",
                "working": "Working",
                "error": "Needs attention",
            }.get(kind, "Running")
            tray.update_tooltip(f"Drew Local Voice — {state}")

    def _profile_setting(self, key: str, fallback: Any) -> Any:
        profile = getattr(self, "active_dictation_profile", None)
        if profile is not None and key in profile.overrides:
            return profile.overrides[key]
        advanced = getattr(self.config, "advanced_settings", {})
        if isinstance(advanced, dict) and key in advanced:
            return advanced[key]
        presets = getattr(self, "performance_presets", None)
        preset_id = getattr(self.config, "performance_preset", "reliable_stream")
        if presets is not None:
            try:
                preset_settings = presets.settings_for(preset_id)
            except KeyError:
                preset_settings = presets.settings_for("reliable_stream")
            if key in preset_settings:
                return preset_settings[key]
        return fallback

    def _resolve_profile_for_target(self, target_window: int) -> None:
        executable, title = window_process_metadata(target_window)
        explicit_id = self.config.active_profile
        if not self.config.auto_profile and explicit_id == "automatic":
            explicit_id = "general"
        self.active_dictation_profile = self.profile_registry.resolve(
            explicit_id=explicit_id,
            executable=executable if self.config.auto_profile else "",
            window_title=title if self.config.auto_profile else "",
        )
        append_runtime_event(
            "profile_resolved",
            profile_id=self.active_dictation_profile.id,
            executable=executable,
            auto_profile=bool(self.config.auto_profile),
        )

    def _effective_replacements(self) -> dict[str, str]:
        extensions = getattr(self, "extensions", None)
        replacements = (
            extensions.commands.replacements() if extensions is not None else {}
        )
        replacements.update(
            parse_custom_replacements(
                getattr(self.config, "custom_replacements", "")
            )
        )
        return replacements

    def _prepare_dictated_text(self, text: str) -> str:
        terms = DEFAULT_PROFANITY_TERMS if self.config.filter_profanity else ()
        replacements = self._effective_replacements()
        prepared = prepare_transcript(
            text,
            automatic_punctuation=bool(
                self._profile_setting(
                    "typing.automatic_punctuation",
                    self.config.automatic_punctuation,
                )
            ),
            profanity_terms=terms,
            custom_replacements=replacements,
        )
        return suppress_inferred_trailing_period(
            prepared,
            text,
            enabled=bool(
                self._profile_setting(
                    "typing.suppress_inferred_trailing_period",
                    getattr(
                        self.config,
                        "suppress_inferred_trailing_period",
                        True,
                    ),
                )
            ),
        )

    def _contextualize_prepared_text(self, prepared: str):
        vocabulary = getattr(self.config, "custom_vocabulary", "")
        protected_terms = tuple(
            term.strip() for term in vocabulary.split(",") if term.strip()
        )
        preceding = (
            getattr(self, "session_preceding_text", "")
            if self._profile_setting(
                "typing.smart_continuation",
                getattr(self.config, "smart_continuation", True),
            )
            else ""
        )
        return contextualize_transcript(
            prepared,
            preceding,
            protected_terms=protected_terms,
        )

    def _target_is_active(self, target_window: int) -> bool:
        safe, reason = insertion_target_safety(target_window)
        self.last_target_rejection_reason = reason
        return safe

    def _select_last_inserted_phrase(self, target_window: int) -> bool:
        if (
            not self.last_inserted_payload
            or self.last_inserted_target != target_window
            or not self._target_is_active(target_window)
        ):
            return False
        send_keypress(
            "left",
            modifiers=("shift",),
            repeat=len(self.last_inserted_payload),
        )
        return True

    def _execute_voice_command(
        self, command: VoiceCommand, target_window: int
    ) -> bool:
        if command.kind == "stop":
            return True
        if not self._target_is_active(target_window):
            return False
        if command.kind == "key" and command.value:
            send_keypress(command.value)
            return True
        if command.kind == "undo":
            send_keypress("z", modifiers=("ctrl",))
            return True
        if command.kind == "redo":
            send_keypress("y", modifiers=("ctrl",))
            return True
        if command.kind == "paste":
            send_keypress("v", modifiers=("ctrl",))
            return True
        if command.kind == "insert" and command.value:
            payload = command.value + " "
            type_unicode(payload, target_window)
            self.last_inserted_payload = payload
            self.last_inserted_target = target_window
            return True
        if command.kind == "delete_that":
            if not self.last_inserted_payload or self.last_inserted_target != target_window:
                return False
            send_keypress("backspace", repeat=len(self.last_inserted_payload))
            self.last_inserted_payload = ""
            return True
        if command.kind == "select_that":
            return self._select_last_inserted_phrase(target_window)
        if command.kind in {"cut_that", "copy_that", "format_that"}:
            if not self._select_last_inserted_phrase(target_window):
                return False
            if command.kind == "cut_that":
                send_keypress("x", modifiers=("ctrl",))
                self.last_inserted_payload = ""
            elif command.kind == "copy_that":
                send_keypress("c", modifiers=("ctrl",))
            else:
                key = {"bold": "b", "italic": "i", "underline": "u"}.get(
                    command.value or ""
                )
                if not key:
                    return False
                send_keypress(key, modifiers=("ctrl",))
            return True
        return False

    def _meter_tick(self) -> None:
        if not self.recording or not self.recorder:
            self.meter_var.set(0)
            return
        peak = max(self.recorder.peak, 1e-7)
        db = 20.0 * np.log10(peak)
        meter_percent = float(
            np.clip((db + 60.0) * (100.0 / 60.0), 0, 100)
        )
        self.meter_var.set(meter_percent)
        if self.config.show_overlay:
            self.overlay.set_meter(meter_percent)
        if (
            self.config.auto_stop_on_silence
            and self.speech_end_detector is not None
            and self.speech_end_detector.observe(self.recorder.latest_rms)
        ):
            self._set_status("Silence detected — finalizing locally…", "working")
            self.stop_recording()
            return
        elapsed = time.monotonic() - self.recorder.started_at
        if self.config.auto_stop_on_silence:
            phase = (
                "stops after silence"
                if self.speech_end_detector and self.speech_end_detector.speech_started
                else "waiting for speech"
            )
        else:
            phase = "press hotkey again to stop"
        self._set_status(
            f"Recording locally… {elapsed:.1f}s — {phase}", "recording"
        )
        self.root.after(
            int(self._profile_setting("ui.meter_interval_ms", 80.0)),
            self._meter_tick,
        )

    def _toggle_from_hotkey(self) -> None:
        self.toggle_recording(True)

    def toggle_recording(self, from_hotkey: bool) -> None:
        if self.busy:
            self._set_status("Still transcribing the previous recording", "working")
            return
        if self.recording:
            self.stop_recording()
        else:
            self.start_recording(from_hotkey)

    def start_recording(
        self,
        from_hotkey: bool,
        target_window_override: Optional[int] = None,
    ) -> None:
        target_window = (
            int(target_window_override)
            if target_window_override
            else int(ctypes.windll.user32.GetForegroundWindow())
            if os.name == "nt"
            else 0
        )
        append_runtime_event(
            "recording_start",
            pid=os.getpid(),
            from_hotkey=bool(from_hotkey),
            target_window=target_window,
            live_insert=bool(self.config.live_insert),
            auto_insert=bool(self.config.hotkey_auto_insert),
        )
        self._save_settings()
        self._resolve_profile_for_target(target_window)
        if self.config.device_index is None:
            self._set_status("No microphone is available", "error")
            return
        try:
            self.recorder = AudioRecorder(
                self.config.device_index,
                callback_block_ms=float(
                    self._profile_setting("audio.callback_block_ms", 100.0)
                ),
            )
            self.recorder.start()
        except Exception as exc:
            self._set_status(f"Microphone failed: {exc}", "error")
            return
        self.recording = True
        self.speech_end_detector = SpeechEndDetector(
            silence_seconds=float(
                self._profile_setting(
                    "endpoint.silence_seconds",
                    self.config.silence_timeout_seconds,
                )
            ),
            min_speech_seconds=float(
                self._profile_setting("endpoint.minimum_speech_seconds", 0.30)
            ),
            rms_threshold=float(
                self._profile_setting("endpoint.rms_threshold", 0.002)
            ),
            require_recognized_speech=bool(
                self._profile_setting("endpoint.require_recognized_speech", True)
            ),
        )
        self.streaming = StreamingDictation(
            self.backend,
            self.runtime_profile,
            on_partial=self._queue_partial,
            on_error=self._queue_stream_error,
            interval_seconds=float(
                self._profile_setting("streaming.interval_seconds", 0.35)
            ),
            min_audio_seconds=float(
                self._profile_setting("streaming.minimum_audio_seconds", 0.75)
            ),
            min_new_audio_seconds=float(
                self._profile_setting("streaming.minimum_new_audio_seconds", 0.30)
            ),
            max_quiet_tail_seconds=float(
                self._profile_setting("endpoint.quiet_tail_reuse_seconds", 0.05)
            ),
            quiet_rms_threshold=float(
                self._profile_setting("streaming.quiet_tail_rms_threshold", 0.003)
            ),
            max_partial_audio_seconds=float(
                self._profile_setting(
                    "streaming.maximum_partial_audio_seconds",
                    45.0,
                )
            ),
            allow_quiet_tail_reuse=(
                bool(
                    self._profile_setting(
                        "finalization.allow_quiet_tail_reuse",
                        getattr(self.config, "allow_quiet_tail_reuse", False),
                    )
                )
                and bool(
                    getattr(self.config, "allow_experimental_performance", False)
                )
            ),
            timestamp_stability_lag_seconds=float(
                self._profile_setting("streaming.stability_lag_seconds", 0.45)
            ),
            timestamp_holdback_words=int(
                self._profile_setting("streaming.holdback_words", 2)
            ),
            timestamp_tolerance_seconds=float(
                self._profile_setting("streaming.timestamp_tolerance_seconds", 0.45)
            ),
            final_decoding_mode=str(
                self._profile_setting(
                    "finalization.decoding_mode",
                    "fast_full_buffer",
                )
            ),
            final_worker_wait_seconds=float(
                self._profile_setting("finalization.worker_wait_seconds", 3.0)
            ),
        )
        self.streaming.start(self.recorder)
        self.hotkey_started_recording = from_hotkey
        self.target_window = target_window
        self.live_committer.reset()
        self.command_debouncer.reset()
        self.live_insertion_suspended = False
        continuation_window = max(
            0.0,
            float(
                self._profile_setting(
                    "typing.continuation_window_seconds",
                    getattr(self.config, "continuation_window_seconds", 30.0),
                )
            ),
        )
        same_recent_target = bool(
            target_window
            and target_window == self.last_inserted_target
            and time.monotonic() - self.last_inserted_at <= continuation_window
        )
        self.session_preceding_text = (
            self.last_inserted_payload if same_recent_target else ""
        )
        self.session_live_payload = ""
        self.last_recognized_partial = ""
        self.record_button.configure(text="STOP & TRANSCRIBE")
        if from_hotkey and self.config.show_overlay:
            caret = (
                focused_caret_screen_position(self.target_window)
                if self.config.preview_near_caret
                else None
            )
            bubble_anchor = preferred_bubble_anchor(caret, cursor_screen_position())
            self.overlay.show(self.target_window)
            if self.config.streaming_bubble:
                self.streaming_bubble.begin(
                    self.target_window,
                    caret=bubble_anchor,
                    caret_gap=int(self.config.preview_offset_pixels),
                    fallback_position=self.overlay.position,
                    offset=(
                        int(self.config.bubble_offset_x),
                        int(self.config.bubble_offset_y),
                    ),
                )
            foreground_after_overlay = int(ctypes.windll.user32.GetForegroundWindow())
            append_runtime_event(
                "overlay_shown",
                pid=os.getpid(),
                target_window=self.target_window,
                foreground_window=foreground_after_overlay,
                target_unchanged=foreground_after_overlay == self.target_window,
            )
        if os.name == "nt":
            import winsound

            winsound.MessageBeep(0x00000040)
        self._meter_tick()

    def _queue_partial(self, result: StreamResult) -> None:
        self._post_to_ui(lambda current=result: self._show_partial(current))

    def _queue_stream_error(self, error: Exception) -> None:
        message = str(error)
        self._post_to_ui(lambda current=message: self._show_stream_error(current))

    def _show_stream_error(self, message: str) -> None:
        if not self.recording:
            return
        self.transcript_label_var.set("LIVE PARTIAL PAUSED — FINAL PASS STILL ACTIVE")
        self.metrics_var.set(f"Partial update paused: {message}")
        if self.config.show_overlay:
            self.overlay.error(message)

    def _show_partial(self, result: StreamResult) -> None:
        if not self.recording or not result.text:
            return
        normalized_partial = normalize_transcript(result.text)
        if (
            self.speech_end_detector is not None
            and normalized_partial != self.last_recognized_partial
        ):
            self.speech_end_detector.mark_recognized_speech()
            self.last_recognized_partial = normalized_partial
        prepared_context = self._contextualize_prepared_text(
            self._prepare_dictated_text(result.text)
        )
        prepared = prepared_context.text
        self.transcript_label_var.set("LIVE PARTIAL — FINALIZING AS YOU SPEAK")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", prepared)
        self.metrics_var.set(
            f"Live partial • {result.inference_seconds * 1000:.0f} ms inference"
        )
        if self.config.show_overlay:
            self.overlay.update_partial(prepared)
            if self.config.streaming_bubble:
                self.streaming_bubble.update(prepared)
        append_runtime_event(
            "partial_received",
            pid=os.getpid(),
            target_window=self.target_window,
            text_chars=len(prepared),
            stable_chars=len(result.stable_text or ""),
            insertion_suspended=bool(self.live_insertion_suspended),
        )

        stable_command = self.command_debouncer.update(result.text)
        if stable_command and self.hotkey_started_recording:
            if self.config.show_overlay:
                self.overlay.update_partial(
                    f"Command: {result.text}",
                    state="COMMAND RECOGNIZED",
                    target_window=self.target_window,
                )
                if self.config.streaming_bubble:
                    self.streaming_bubble.update(
                        f"Command: {result.text}",
                        state="COMMAND RECOGNIZED",
                    )
            self.stop_recording()
            return

        if (
            not self.hotkey_started_recording
            or not self.config.hotkey_auto_insert
            or not self.config.live_insert
            or self.live_insertion_suspended
            or parse_voice_command(result.text) is not None
        ):
            return
        if not result.stable_text:
            return
        stable_context = self._contextualize_prepared_text(
            self._prepare_dictated_text(result.stable_text)
        )
        stable_prepared = stable_context.text
        decision = self.live_committer.accept_stable(stable_prepared)
        if decision.conflict:
            self.live_insertion_suspended = True
            self._set_status(
                "Live text changed; final transcript will be retained for review",
                "working",
            )
            if self.config.show_overlay:
                self.overlay.update_partial(
                    prepared, state="LIVE INSERT PAUSED • REVIEW FINAL"
                )
                if self.config.streaming_bubble:
                    self.streaming_bubble.update(
                        prepared,
                        state="LIVE INSERT PAUSED",
                    )
            return
        if not decision.text_to_insert:
            return
        target_safe = self._target_is_active(self.target_window)
        if not target_safe:
            self.live_insertion_suspended = True
            append_runtime_event(
                "live_insert_blocked",
                pid=os.getpid(),
                target_window=self.target_window,
                reason=getattr(
                    self,
                    "last_target_rejection_reason",
                    "target_not_safe_or_active",
                ),
                pending_chars=len(decision.text_to_insert),
            )
            if self.config.show_overlay:
                reason = getattr(self, "last_target_rejection_reason", "blocked")
                self.overlay.update_partial(
                    prepared,
                    state=f"INSERTION PAUSED • {reason.replace('_', ' ').upper()}",
                )
                if self.config.streaming_bubble:
                    self.streaming_bubble.update(
                        prepared,
                        state="INSERTION PAUSED",
                    )
            return
        try:
            payload = decision.text_to_insert
            if not self.session_live_payload and stable_context.prefix:
                payload = stable_context.prefix + payload
            type_unicode(payload, self.target_window)
            self.session_live_payload += payload
            append_runtime_event(
                "live_insert_sent",
                pid=os.getpid(),
                target_window=self.target_window,
                sent_chars=len(payload),
            )
        except OSError as exc:
            self.live_insertion_suspended = True
            append_runtime_event(
                "live_insert_failed",
                pid=os.getpid(),
                target_window=self.target_window,
                error_type=type(exc).__name__,
            )
            self._set_status(f"Live insertion paused: {exc}", "error")

    def stop_recording(self) -> None:
        if not self.recorder or getattr(self, "stop_pending", False):
            return
        self.recording = False
        self.busy = True
        self.stop_pending = True
        self.record_button.configure(text="TRANSCRIBING…", state="disabled")
        grace_seconds = max(
            0.0,
            float(
                self._profile_setting(
                    "endpoint.capture_tail_grace_seconds",
                    getattr(self.config, "capture_tail_grace_seconds", 0.12),
                )
            ),
        )
        if grace_seconds:
            self.root.after(
                max(1, int(round(grace_seconds * 1000))),
                self._complete_stop_recording,
            )
        else:
            self._complete_stop_recording()

    def _complete_stop_recording(self) -> None:
        self.stop_pending = False
        if not self.recorder:
            self._finish_error("Microphone stopped before final capture")
            return
        samples, elapsed = self.recorder.stop()
        stream = self.streaming
        peak = float(np.max(np.abs(samples))) if samples.size else 0.0
        self.meter_var.set(0)
        if self.config.show_overlay:
            self.overlay.finalizing()
            if self.config.streaming_bubble:
                self.streaming_bubble.finalizing()
        if elapsed < 0.35 or samples.size < SAMPLE_RATE // 4:
            if stream:
                stream.cancel()
            self._finish_error("Recording was too short")
            return
        if peak < 0.00003:
            if stream:
                stream.cancel()
            self._finish_error("No usable microphone signal was captured")
            return
        if stream is None:
            self._finish_error("Streaming engine was not available")
            return
        auto_insert = self.hotkey_started_recording and self.config.hotkey_auto_insert
        target = self.target_window
        self._set_status("Finalizing the warm local transcript…", "working")
        self.finalizer_thread = threading.Thread(
            target=self._finalize_stream_worker,
            args=(stream, samples, elapsed, auto_insert, target),
            daemon=False,
            name="instant-finalizer",
        )
        self.finalizer_thread.start()

    def _finalize_stream_worker(
        self,
        stream: StreamingDictation,
        samples: np.ndarray,
        audio_seconds: float,
        auto_insert: bool,
        target_window: int,
    ) -> None:
        try:
            result = stream.finalize(samples)
            metrics = {
                "load_seconds": 0.0,
                "transcribe_seconds": result.inference_seconds,
                "stop_to_text_seconds": result.stop_to_text_seconds,
                "reused_partial": result.reused_partial,
            }
            self._post_to_ui(
                lambda current=result: self._finish_transcription(
                    current.text,
                    metrics,
                    audio_seconds,
                    auto_insert,
                    target_window,
                ),
            )
        except Exception as exc:
            message = str(exc)
            self._post_to_ui(lambda current=message: self._finish_error(current))

    def _finish_transcription(
        self,
        text: str,
        metrics: dict,
        audio_seconds: float,
        auto_insert: bool,
        target_window: int,
    ) -> None:
        self.busy = False
        self.finalizer_thread = None
        self.streaming = None
        self._hide_streaming_bubble()
        self.record_button.configure(text="START DICTATION", state="normal")
        if not text:
            if self.config.show_overlay:
                self.overlay.show_idle(self.config.hotkey)
            self._set_status("No speech detected — nothing was inserted", "error")
            return

        command = parse_voice_command(text)
        replacements = self._effective_replacements()
        exact_literal = spoken_replacement_is_exact(text, replacements)
        prepared_context = self._contextualize_prepared_text(
            self._prepare_dictated_text(text)
        )
        prepared = prepared_context.text
        stop_latency = float(metrics.get("stop_to_text_seconds", 0.0))
        source = "cached live partial" if metrics.get("reused_partial") else "warm final pass"
        self.metrics_var.set(
            f"STOP→TEXT {stop_latency * 1000:.0f} ms • {audio_seconds:.1f}s audio • {source}"
        )

        if command is not None and auto_insert:
            self.transcript_label_var.set("VOICE COMMAND")
            self.text.delete("1.0", "end")
            self.text.insert("1.0", f"Command: {text}")
            executed = self._execute_voice_command(command, target_window)
            if executed:
                self._set_status(f"Voice command completed: {text}", "ready")
            else:
                self._set_status(
                    f"Command recognized but target/action was unavailable: {text}",
                    "error",
                )
            if self.config.show_overlay:
                self.overlay.show_idle(self.config.hotkey)
            if os.name == "nt":
                import winsound

                winsound.MessageBeep(0x00000040)
            return

        if not prepared:
            if self.config.show_overlay:
                self.overlay.show_idle(self.config.hotkey)
            self._set_status("No usable dictated text remained", "error")
            return
        self.last_text = prepared
        self.transcript_label_var.set("LAST TRANSCRIPT — FINAL")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", prepared)

        inserted = False
        insertion_conflict = False
        if auto_insert and os.name == "nt":
            decision = self.live_committer.finalize(prepared)
            insertion_conflict = decision.conflict or self.live_insertion_suspended
            final_target_safe = self._target_is_active(target_window)
            append_runtime_event(
                "final_insert_decision",
                pid=os.getpid(),
                target_window=target_window,
                final_chars=len(prepared),
                pending_chars=len(decision.text_to_insert),
                conflict=bool(insertion_conflict),
                target_safe=bool(final_target_safe),
            )
            if not insertion_conflict and final_target_safe:
                try:
                    payload = decision.text_to_insert
                    if not self.session_live_payload and prepared_context.prefix:
                        payload = prepared_context.prefix + payload
                    if self._profile_setting("typing.trailing_space", True) and transcript_needs_trailing_separator(
                        prepared,
                        exact_literal=exact_literal,
                    ):
                        payload += " "
                    if payload:
                        type_unicode(payload, target_window)
                        self.session_live_payload += payload
                    self.last_inserted_payload = self.session_live_payload
                    self.last_inserted_target = target_window
                    self.last_inserted_at = time.monotonic()
                    inserted = True
                    append_runtime_event(
                        "final_insert_sent",
                        pid=os.getpid(),
                        target_window=target_window,
                        sent_chars=len(payload),
                    )
                except OSError as exc:
                    append_runtime_event(
                        "final_insert_failed",
                        pid=os.getpid(),
                        target_window=target_window,
                        error_type=type(exc).__name__,
                    )
                    self._set_status(
                        f"Transcript ready; insertion failed: {exc}", "error"
                    )
        if inserted:
            mode = "streamed live" if self.config.live_insert else "inserted"
            self._set_status(
                f"Transcript {mode} into the active app — ready for the next dictation",
                "ready",
            )
        elif insertion_conflict:
            self._set_status(
                "Final transcript differs from live text; retained for safe review",
                "error",
            )
        elif auto_insert:
            self._set_status(
                "Transcript ready; active window changed, so remaining text was not inserted",
                "ready",
            )
        else:
            self._set_status("Transcript ready", "ready")
        if self.config.show_overlay:
            self.overlay.show_idle(self.config.hotkey)
        if os.name == "nt":
            import winsound

            winsound.MessageBeep(0x00000040)

    def _finish_error(self, message: str) -> None:
        self.busy = False
        self.recording = False
        self.finalizer_thread = None
        self.streaming = None
        self._hide_streaming_bubble()
        self.transcript_label_var.set("LAST TRANSCRIPT")
        self.record_button.configure(text="START DICTATION", state="normal")
        if self.config.show_overlay:
            self.overlay.show_idle(self.config.hotkey)
        self._set_status(message, "error")

    def insert_text(self) -> None:
        text = normalize_transcript(self.text.get("1.0", "end"))
        if not text:
            self._set_status("There is no transcript to insert", "error")
            return
        target_window = self.target_window
        if not target_window or target_window == self.root.winfo_id():
            self._set_status(
                "No verified target is available; start dictation with the global hotkey",
                "error",
            )
            return
        self.root.iconify()
        self.root.after(
            300,
            lambda: self._insert_after_minimize(text, target_window),
        )

    def _insert_after_minimize(self, text: str, target_window: int) -> None:
        if not self._target_is_active(target_window):
            self.root.deiconify()
            self._set_status(
                "Insertion blocked: target changed, is inaccessible, or is a secure field",
                "error",
            )
            return
        try:
            type_unicode(text + " ", target_window)
            self._set_status("Inserted into the verified active app", "ready")
        except OSError as exc:
            self.root.deiconify()
            self._set_status(f"Insertion failed: {exc}", "error")

    def copy_text(self) -> None:
        text = normalize_transcript(self.text.get("1.0", "end"))
        if not text:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()
        self._set_status("Copied transcript", "ready")

    def close(self) -> None:
        if self.closing.is_set():
            return
        self.closing.set()
        try:
            if self.streaming:
                self.streaming.cancel(timeout=10.0)
            if self.recording and self.recorder:
                self.recorder.stop()
            for thread in (
                getattr(self, "finalizer_thread", None),
                getattr(self, "engine_warmup_thread", None),
            ):
                if (
                    thread
                    and thread.is_alive()
                    and thread is not threading.current_thread()
                ):
                    thread.join()
        finally:
            self.hotkey.stop()
            tray = getattr(self, "tray_icon", None)
            if tray:
                tray.stop()
            overlay = getattr(self, "overlay", None)
            if overlay:
                overlay.destroy()
            bubble = getattr(self, "streaming_bubble", None)
            if bubble:
                bubble.destroy()
            self.root.destroy()


def main() -> None:
    root = tk.Tk()
    root.withdraw()
    try:
        LocalVoiceApp(root)
        root.mainloop()
    except Exception as exc:
        messagebox.showerror(APP_NAME, f"Startup failed:\n\n{exc}")
        raise


if __name__ == "__main__":
    main()
