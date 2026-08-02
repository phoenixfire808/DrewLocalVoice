from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from enum import Enum
from typing import Any, Iterable, Optional


class SettingKind(str, Enum):
    BOOLEAN = "boolean"
    NUMBER = "number"
    TEXT = "text"
    CHOICE = "choice"
    PATH = "path"
    STRING_LIST = "string_list"


@dataclass(frozen=True)
class SettingSpec:
    key: str
    label: str
    section: str
    kind: SettingKind
    default: Any
    description: str = ""
    guidance: str = ""
    choices: tuple[Any, ...] = ()
    minimum: Optional[float] = None
    maximum: Optional[float] = None
    restart_required: bool = False
    advanced: bool = False
    sensitive: bool = False


@dataclass(frozen=True)
class EffectRecipe:
    key: str
    title: str
    outcome: str
    changes: tuple[tuple[str, Any], ...]


def built_in_effect_recipes() -> tuple[EffectRecipe, ...]:
    """Coordinated starting points for user-visible dictation outcomes."""
    return (
        EffectRecipe(
            "protect_every_final_word",
            "Protect Every Final Word",
            "Preview speech in the bubble, then commit one complete final transcript with conservative tail protection.",
            (
                ("performance.preset", "reliable_stream"),
                ("typing.live_insert", False),
                ("endpoint.capture_tail_grace_seconds", 0.40),
                ("finalization.decoding_mode", "fast_full_buffer"),
                ("finalization.allow_quiet_tail_reuse", False),
            ),
        ),
        EffectRecipe(
            "fast_bubble_preview",
            "Fast Bubble Preview",
            "Make provisional words appear faster while retaining a complete final recognition pass on stop.",
            (
                ("streaming.enabled", True),
                ("streaming.interval_seconds", 0.28),
                ("streaming.minimum_audio_seconds", 0.55),
                ("streaming.minimum_new_audio_seconds", 0.24),
                ("ui.streaming_bubble", True),
                ("typing.live_insert", False),
            ),
        ),
        EffectRecipe(
            "rapid_speech_accuracy",
            "Rapid-Speech Accuracy",
            "Favor Distil Large and a full two-pass decode when speaking quickly or using long sentences.",
            (
                ("recognition.model", "distil-large-v3.5"),
                ("recognition.two_pass", True),
                ("streaming.maximum_partial_audio_seconds", 45.0),
                ("finalization.decoding_mode", "accurate_full_buffer"),
                ("finalization.allow_quiet_tail_reuse", False),
            ),
        ),
        EffectRecipe(
            "terminal_safe_dictation",
            "Terminal-Safe Dictation",
            "Use literal spoken symbols without inferred prose endings or automatic command execution.",
            (
                ("general.active_profile", "terminal"),
                ("typing.automatic_punctuation", False),
                ("typing.suppress_inferred_trailing_period", True),
                ("typing.spoken_punctuation", True),
                ("typing.trailing_space", False),
                ("commands.confirm_execution", True),
            ),
        ),
        EffectRecipe(
            "bubble_near_cursor",
            "Bubble Near Cursor",
            "Anchor the transcript bubble once near the text caret, fall back to the mouse, and preserve a draggable offset.",
            (
                ("ui.streaming_bubble", True),
                ("ui.preview_near_caret", True),
                ("ui.bubble_width", 420.0),
                ("ui.bubble_offset_x", 18.0),
                ("ui.bubble_offset_y", -88.0),
            ),
        ),
        EffectRecipe(
            "low_glare_streaming",
            "Low-Glare Streaming",
            "Use the Glitch Factor control with soft dark surfaces and restrained violet highlights.",
            (
                ("ui.theme", "dark"),
                ("ui.accent_color", "violet"),
                ("ui.overlay", True),
                ("ui.streaming_bubble", True),
                ("ui.bubble_opacity", 0.78),
            ),
        ),
    )


class SettingsRegistry:
    def __init__(self, specs: Iterable[SettingSpec] = ()) -> None:
        self._specs: dict[str, SettingSpec] = {}
        for spec in specs:
            self.register(spec)

    def register(self, spec: SettingSpec, *, replace: bool = False) -> None:
        if not spec.key or "." not in spec.key:
            raise ValueError("setting keys must be namespaced, for example typing.live_insert")
        if spec.kind is SettingKind.CHOICE and not spec.choices:
            raise ValueError(f"choice setting has no choices: {spec.key}")
        if not replace and spec.key in self._specs:
            raise KeyError(f"setting already registered: {spec.key}")
        self._specs[spec.key] = spec

    def get(self, key: str) -> SettingSpec:
        return self._specs[key]

    def validate(self, key: str, value: Any) -> Any:
        spec = self.get(key)
        if spec.kind is SettingKind.BOOLEAN:
            if not isinstance(value, bool):
                raise ValueError(f"{key} must be true or false")
            return value
        if spec.kind is SettingKind.NUMBER:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{key} must be numeric")
            numeric = float(value)
            if spec.minimum is not None and numeric < spec.minimum:
                raise ValueError(f"{key} must be at least {spec.minimum}")
            if spec.maximum is not None and numeric > spec.maximum:
                raise ValueError(f"{key} must be at most {spec.maximum}")
            return numeric
        if spec.kind is SettingKind.CHOICE:
            if value not in spec.choices:
                raise ValueError(f"{key} must be one of {spec.choices}")
            return value
        if spec.kind is SettingKind.STRING_LIST:
            if isinstance(value, str):
                return tuple(item.strip() for item in value.split(",") if item.strip())
            if isinstance(value, (list, tuple)) and all(isinstance(item, str) for item in value):
                return tuple(value)
            raise ValueError(f"{key} must be a list of strings")
        if not isinstance(value, str):
            raise ValueError(f"{key} must be text")
        return value

    def defaults(self) -> dict[str, Any]:
        return {key: spec.default for key, spec in self._specs.items()}

    def to_schema(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for spec in self._specs.values():
            row = asdict(spec)
            row["kind"] = spec.kind.value
            row["choices"] = list(spec.choices)
            rows.append(row)
        return rows

    def sections(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(spec.section for spec in self._specs.values()))


_SETTING_HELP: dict[str, tuple[str, str]] = {
    "general.active_profile": ("Chooses rules optimized for prose, chat, documents, terminals, code, or search.", "Use Automatic unless one application is repeatedly classified incorrectly."),
    "general.auto_profile": ("Selects a profile from the focused application's executable and window metadata.", "Leave enabled for mixed-app use; disable to force Active profile everywhere."),
    "general.hotkey": ("The system-wide key combination that starts or stops dictation.", "Ctrl + Alt + Space is the tested default; avoid shortcuts already owned by another app."),
    "performance.preset": ("Loads a tested bundle of streaming, endpoint, and finalization values.", "Use Reliable Stream for protected final words; use Balanced or Instant only after live testing."),
    "performance.allow_experimental": ("Unlocks speed options that intentionally trade away reliability checks.", "Keep disabled when sentence endings matter."),
    "recognition.model": ("The local Faster-Whisper/CTranslate2 model ID or model folder used for transcription.", "Distil Large v3.5 is the current accuracy/speed choice; a new model must already be cached or stored locally."),
    "recognition.additional_models": ("Adds model IDs or local CTranslate2 folders to the model picker without changing the active model.", "Enter comma-separated IDs or paths; test one new model at a time and keep Distil Large installed for rollback."),
    "recognition.device": ("Chooses GPU, CPU, or automatic inference placement.", "Automatic is safest; CUDA is fastest when the RTX GPU has sufficient free VRAM."),
    "recognition.compute_type": ("Controls numerical precision and memory use during inference.", "int8_float16 is the tested GPU balance; float16 uses more VRAM and may not improve dictation."),
    "recognition.language": ("Constrains decoding to a language instead of detecting it on every pass.", "Use en for English dictation; fixed language is faster and reduces language-switch mistakes."),
    "recognition.custom_vocabulary": ("Biases recognition toward names, products, acronyms, and uncommon terms.", "Add short comma-separated terms you actually say; overly long prompts can reduce general accuracy."),
    "recognition.two_pass": ("Uses fast streaming recognition followed by complete final recognition.", "Keep enabled to protect sentence endings and revise uncertain streamed words."),
    "streaming.enabled": ("Runs repeated recognition while you are still speaking.", "Enable for live preview; disabling waits until stop and minimizes provisional disagreement."),
    "streaming.interval_seconds": ("Minimum cadence between partial recognition attempts.", "Lower feels faster but increases GPU work; 0.28–0.35 seconds is a practical range."),
    "streaming.minimum_audio_seconds": ("Audio required before the first partial recognition pass.", "Lower starts preview sooner; below about 0.5 seconds often produces unstable fragments."),
    "streaming.minimum_new_audio_seconds": ("Fresh audio required before another partial pass.", "Lower updates faster but repeats more inference; 0.24–0.30 seconds is stable."),
    "streaming.stability_lag_seconds": ("Keeps the newest timestamped words provisional until more audio confirms them.", "Increase when streamed words change often; decrease only when low latency matters more than correction."),
    "streaming.holdback_words": ("Keeps this many trailing words out of direct insertion while still showing them in preview.", "Use 2–4 for final-word protection; 0–1 is faster but raises reconciliation conflicts."),
    "streaming.timestamp_tolerance_seconds": ("Allows small timestamp movement when deciding whether a word is stable across passes.", "Increase if stable words rarely commit; decrease if mismatched words commit too early."),
    "streaming.maximum_partial_audio_seconds": ("Limits how much recent audio each live pass reprocesses during long dictation.", "30–45 seconds controls latency; finalization still uses the complete recording."),
    "streaming.quiet_tail_rms_threshold": ("Defines how quiet the newest audio must be for quiet-tail logic.", "Leave near 0.003 unless microphone diagnostics show a substantially different noise floor."),
    "typing.live_insert": ("Types timestamp-stable words into the original focused field during speech.", "Leave disabled for the reliable review-in-bubble workflow: press the trigger again to commit one complete final transcript. Enable only if you accept occasional live/final reconciliation conflicts."),
    "typing.smart_continuation": ("Uses recent same-target context to choose spacing and capitalization after stop/start.", "Leave enabled for natural chat and document continuation."),
    "typing.continuation_window_seconds": ("How long a stopped session can still be treated as continuation in the same field.", "30–45 seconds works for conversation; lower it if unrelated phrases are joined."),
    "typing.automatic_punctuation": ("Renders spoken punctuation and applies prose punctuation rules.", "Enable for prose; terminal and code profiles suppress unsafe inferred endings."),
    "typing.suppress_inferred_trailing_period": ("Removes an unspoken final period while preserving explicitly spoken punctuation.", "Leave enabled if Whisper keeps adding periods you did not say."),
    "typing.spoken_punctuation": ("Converts phrases such as slash, comma, and open parenthesis into literal symbols.", "Enable for hands-free terminal and code work."),
    "typing.trailing_space": ("Adds a separator after completed prose so the next insertion does not stick to it.", "Enable for prose; terminal symbol-only phrases deliberately bypass it."),
    "typing.replace_selection": ("Allows final insertion to replace text that was selected when dictation began.", "Disable if selected text should never be overwritten."),
    "endpoint.auto_stop": ("Stops recording only after speech has begun and sustained silence follows.", "Enable for hands-free use; the hotkey can always stop manually."),
    "endpoint.silence_seconds": ("Length of silence required before automatic stop begins finalization.", "Increase to 2.5–3.0 seconds when pauses or the final word are being cut off; lower it for faster stopping."),
    "endpoint.minimum_speech_seconds": ("Sustained above-threshold audio required before silence can stop a session.", "Increase to ignore clicks/noise; decrease only if very short words fail to establish speech."),
    "endpoint.rms_threshold": ("Audio energy threshold used to distinguish speech from background noise.", "Lower if quiet speech is missed; raise if room noise falsely counts as speech."),
    "endpoint.require_recognized_speech": ("Prevents automatic stop until recognition has produced non-empty text.", "Keep enabled so startup noise or silence does not immediately end dictation."),
    "endpoint.capture_tail_grace_seconds": ("Continues draining microphone callbacks briefly after stop before taking the final snapshot.", "Increase to 0.35–0.50 seconds for clipped final consonants or words; higher values add equal stop latency."),
    "endpoint.quiet_tail_reuse_seconds": ("Defines how much terminal quiet is needed before a cached partial may be considered reusable.", "This matters only with quiet-tail reuse; keep short and leave reuse disabled for reliability."),
    "finalization.decoding_mode": ("Chooses fast full-buffer, accurate full-buffer, or cached quiet-partial finalization.", "Use fast_full_buffer normally; accurate_full_buffer may help difficult audio; avoid reuse_when_quiet for missing endings."),
    "finalization.allow_quiet_tail_reuse": ("Allows finalization to skip full decoding when the latest audio appears quiet.", "Keep disabled to ensure every final word receives a complete-buffer pass."),
    "finalization.worker_wait_seconds": ("Maximum wait for an in-flight live inference call before the final pass proceeds.", "Increase only if logs show finalization waiting on a busy model; 3 seconds is normally ample."),
    "audio.microphone": ("Preferred capture device name used for reconnect and startup selection.", "Select the physical headset microphone rather than a truncated duplicate endpoint."),
    "audio.auto_reconnect": ("Attempts to restore the preferred microphone after disconnect or device changes.", "Keep enabled for an always-running app."),
    "audio.noise_calibration": ("Learns a local noise floor for adaptive speech thresholds.", "Leave disabled until calibrated diagnostics are implemented and verified for your room."),
    "audio.input_gain": ("Multiplies captured samples before endpointing and recognition.", "Raise gradually for a quiet microphone; avoid clipping and prefer hardware/Windows gain when available."),
    "audio.callback_block_ms": ("Requested audio block size delivered by the capture callback.", "60–100 ms balances latency and stability; very small blocks increase scheduling pressure."),
    "commands.enabled": ("Enables exact spoken command and replacement processing.", "Leave enabled for symbols; commands trigger only on constrained phrase matches."),
    "commands.wait_seconds": ("Waits briefly for a potential command phrase to stabilize.", "Lower for faster symbols; increase if commands execute before the phrase is complete."),
    "commands.literal_mode": ("Treats speech as literal text rather than interpreting command phrases.", "Enable temporarily when dictating words that resemble commands."),
    "commands.confirm_execution": ("Requires confirmation before future commands with broader side effects execute.", "Keep enabled; plain text and symbol replacements do not need intrusive confirmation."),
    "commands.custom_replacements": ("Defines editable spoken phrase=replacement mappings, one per line.", "Use exact, distinctive phrases and test them in a safe text field before terminal use."),
    "ui.theme": ("Chooses a polished light appearance, a low-glare dark appearance, or follows the Windows app theme.", "Use dark for the softest low-glare workspace, light for daylight, or system to follow Windows after each app start."),
    "ui.accent_color": ("Changes interactive highlights, selected tabs, progress, and bubble outlines without changing readability colors.", "Violet is the balanced default; cyan, blue, emerald, and rose provide distinct alternatives."),
    "ui.overlay": ("Shows the compact non-activating availability and recognition flyout.", "Enable to see readiness and live recognition without opening settings."),
    "ui.overlay_compact": ("Uses the small flyout rather than an expanded status panel.", "Keep enabled for minimal screen obstruction."),
    "ui.overlay_width": ("Sets the width of the persistent READY/listening control rectangle.", "Drag its lower-right grip for direct resizing, or use 260–500 pixels for a compact control."),
    "ui.overlay_height": ("Sets the height of the persistent READY/listening control rectangle.", "Drag its lower-right grip for direct resizing; 56–90 pixels keeps the controls compact."),
    "ui.microphone_meter": ("Displays local microphone energy while listening.", "Use it to confirm input activity; it never exposes transcript text."),
    "ui.meter_interval_ms": ("Refresh cadence for the meter and endpoint checks.", "60–80 ms feels responsive; lower values add UI and audio polling overhead."),
    "ui.sounds": ("Plays local cues for start, stop, and errors.", "Enable when visual feedback is easy to miss; disable during streams if cues leak into capture."),
    "ui.streaming_bubble": ("Shows recognized speech in a separate translucent bubble while you talk.", "Keep enabled for visual feedback without putting transcript text in the persistent control rectangle."),
    "ui.bubble_width": ("Sets the width of the temporary translucent speech bubble.", "Use 360–520 pixels for normal chat; increase it if long provisional phrases feel cramped."),
    "ui.bubble_opacity": ("Controls how solid the temporary speech bubble appears.", "0.70–0.85 remains readable without blocking much of the application behind it."),
    "ui.preview_near_caret": ("Anchors the speech bubble near the caret once when recording starts.", "The anchor remains fixed for that recording and does not chase the caret as text is inserted."),
    "ui.preview_offset_pixels": ("Vertical gap between the initial text caret and the speech bubble.", "12–20 pixels usually clears the text line; increase if the bubble covers nearby content."),
    "ui.bubble_offset_x": ("Horizontal offset from the session's caret or mouse anchor to the speech bubble.", "Drag the visible bubble to update this automatically; positive values move it right."),
    "ui.bubble_offset_y": ("Vertical offset from the session's caret or mouse anchor to the speech bubble.", "Drag the visible bubble to update this automatically; negative values move it above the anchor."),
    "privacy.transcript_history": ("Would retain private local transcript recovery data between sessions.", "Keep disabled unless you explicitly want recovery history; current diagnostics remain transcript-free."),
    "privacy.raw_audio_retention": ("Would save microphone recordings locally for review or opt-in adaptation.", "Keep disabled unless you explicitly approve storage and cleanup rules."),
    "privacy.runtime_diagnostics": ("Stores timing, counts, target safety, and error metadata without transcript content.", "Keep enabled because it makes reliability bugs diagnosable without recording what you said."),
    "plugins.directory": ("Folder scanned for local Python extension modules.", "Use a project-relative folder and install only code you trust."),
    "plugins.enabled": ("Loads extensions from the configured local plugin directory.", "Disable to troubleshoot startup or isolate third-party behavior."),
    "plugins.entry_points": ("Loads installed packages that register Drew Local Voice entry points.", "Enable only for trusted installed extensions; local plugins are easier to audit."),
    "compatibility.custom_text_controls": ("Allows UI Automation Custom controls only when they expose supported text patterns.", "Keep enabled for Electron and browser editors; safety checks still reject unknown targets."),
    "compatibility.fail_closed": ("Refuses insertion when focus, integrity, password state, or text support is uncertain.", "Keep enabled; disabling would risk typing into the wrong or unsafe window."),
}


def built_in_settings() -> tuple[SettingSpec, ...]:
    B, N, T, C, P, L = (
        SettingKind.BOOLEAN,
        SettingKind.NUMBER,
        SettingKind.TEXT,
        SettingKind.CHOICE,
        SettingKind.PATH,
        SettingKind.STRING_LIST,
    )
    specs = (
        SettingSpec("general.active_profile", "Active profile", "General", C, "automatic", choices=("automatic", "general", "chat", "document", "terminal", "code", "search")),
        SettingSpec("general.auto_profile", "Choose profile from active application", "General", B, True),
        SettingSpec("general.hotkey", "Global dictation hotkey", "General", T, "Ctrl + Alt + Space"),
        SettingSpec("performance.preset", "Performance preset", "Performance Lab", C, "reliable_stream", choices=("reliable_stream", "balanced", "instant", "experimental_turbo"), description="Start from a tested group of latency and reliability settings, then customize every value below."),
        SettingSpec("performance.allow_experimental", "Allow experimental speed trade-offs", "Performance Lab", B, False, description="Required before selecting options that can omit final verification."),
        SettingSpec("recognition.model", "Recognition model ID or local path", "Recognition", T, "distil-large-v3.5", restart_required=True),
        SettingSpec("recognition.additional_models", "Additional model IDs or local paths", "Recognition", L, ()),
        SettingSpec("recognition.device", "Compute device", "Recognition", C, "automatic", choices=("automatic", "cuda", "cpu"), restart_required=True),
        SettingSpec("recognition.compute_type", "Compute precision", "Recognition", C, "int8_float16", choices=("int8", "int8_float16", "float16", "float32"), restart_required=True, advanced=True),
        SettingSpec("recognition.language", "Recognition language", "Recognition", T, "en"),
        SettingSpec("recognition.custom_vocabulary", "Personal vocabulary", "Recognition", L, ()),
        SettingSpec("recognition.two_pass", "Accurate final recognition pass", "Recognition", B, True),
        SettingSpec("streaming.enabled", "Progressive live recognition", "Streaming", B, True),
        SettingSpec("streaming.interval_seconds", "Partial recognition interval", "Streaming", N, 0.35, minimum=0.1, maximum=3.0, advanced=True),
        SettingSpec("streaming.minimum_audio_seconds", "Audio before first pass", "Streaming", N, 0.75, minimum=0.2, maximum=5.0, advanced=True),
        SettingSpec("streaming.minimum_new_audio_seconds", "New audio before another pass", "Streaming", N, 0.30, minimum=0.02, maximum=3.0, advanced=True),
        SettingSpec("streaming.stability_lag_seconds", "Stable-word lag", "Streaming", N, 0.45, minimum=0.0, maximum=3.0, advanced=True),
        SettingSpec("streaming.holdback_words", "Provisional trailing words", "Streaming", N, 2, minimum=0, maximum=12, advanced=True),
        SettingSpec("streaming.timestamp_tolerance_seconds", "Timestamp agreement tolerance", "Streaming", N, 0.45, minimum=0.0, maximum=2.0, advanced=True),
        SettingSpec("streaming.maximum_partial_audio_seconds", "Rolling partial window", "Streaming", N, 45.0, minimum=5.0, maximum=300.0, advanced=True),
        SettingSpec("streaming.quiet_tail_rms_threshold", "Quiet-tail RMS threshold", "Streaming", N, 0.003, minimum=0.00001, maximum=0.1, advanced=True),
        SettingSpec("typing.live_insert", "Type stable words while speaking (advanced)", "Typing", B, False),
        SettingSpec("typing.smart_continuation", "Smart continuation across sessions", "Typing", B, True),
        SettingSpec("typing.continuation_window_seconds", "Continuation memory", "Typing", N, 30.0, minimum=0.0, maximum=600.0),
        SettingSpec("typing.automatic_punctuation", "Automatic punctuation", "Typing", B, True),
        SettingSpec("typing.suppress_inferred_trailing_period", "Suppress inferred final period", "Typing", B, True, description="Preserve explicitly spoken punctuation while preventing Whisper from appending an unwanted final period."),
        SettingSpec("typing.spoken_punctuation", "Spoken punctuation commands", "Typing", B, True),
        SettingSpec("typing.trailing_space", "Add a separator after prose", "Typing", B, True),
        SettingSpec("typing.replace_selection", "Replace selected text", "Typing", B, True),
        SettingSpec("endpoint.auto_stop", "Stop after speech and silence", "Endpointing", B, True),
        SettingSpec("endpoint.silence_seconds", "Silence before stopping", "Endpointing", N, 3.0, minimum=0.5, maximum=10.0),
        SettingSpec("endpoint.minimum_speech_seconds", "Minimum sustained speech", "Endpointing", N, 0.30, minimum=0.1, maximum=3.0, advanced=True),
        SettingSpec("endpoint.rms_threshold", "Speech RMS threshold", "Endpointing", N, 0.002, minimum=0.00001, maximum=0.1, advanced=True),
        SettingSpec("endpoint.require_recognized_speech", "Require recognized text before auto-stop", "Endpointing", B, True, advanced=True),
        SettingSpec("endpoint.capture_tail_grace_seconds", "Capture drain grace", "Endpointing", N, 0.40, minimum=0.0, maximum=1.0, advanced=True),
        SettingSpec("endpoint.quiet_tail_reuse_seconds", "Reusable quiet tail", "Endpointing", N, 0.05, minimum=0.0, maximum=0.5, advanced=True),
        SettingSpec("finalization.decoding_mode", "Final decoding mode", "Finalization", C, "fast_full_buffer", choices=("fast_full_buffer", "accurate_full_buffer", "reuse_when_quiet"), description="Full-buffer modes protect the last words; reuse_when_quiet is the fastest and least reliable."),
        SettingSpec("finalization.allow_quiet_tail_reuse", "Reuse a quiet rolling partial", "Finalization", B, False, description="Experimental latency optimization. Disabled in Reliable Stream because a quiet audio tail does not prove the final word was recognized."),
        SettingSpec("finalization.worker_wait_seconds", "Wait for live inference before final pass", "Finalization", N, 3.0, minimum=0.1, maximum=15.0, advanced=True),
        SettingSpec("audio.microphone", "Preferred microphone", "Audio", T, "automatic"),
        SettingSpec("audio.auto_reconnect", "Reconnect preferred microphone", "Audio", B, True),
        SettingSpec("audio.noise_calibration", "Adaptive noise calibration", "Audio", B, False),
        SettingSpec("audio.input_gain", "Software input gain", "Audio", N, 1.0, minimum=0.25, maximum=4.0, advanced=True),
        SettingSpec("audio.callback_block_ms", "Capture callback block", "Audio", N, 100.0, minimum=10.0, maximum=500.0, advanced=True, description="Smaller blocks can reduce capture latency but increase callback overhead."),
        SettingSpec("commands.enabled", "Voice commands", "Commands", B, True),
        SettingSpec("commands.wait_seconds", "Command stability wait", "Commands", N, 0.6, minimum=0.0, maximum=3.0),
        SettingSpec("commands.literal_mode", "Start in literal mode", "Commands", B, False),
        SettingSpec("commands.confirm_execution", "Confirm command execution", "Commands", B, True),
        SettingSpec("commands.custom_replacements", "Custom spoken replacements", "Commands", T, ""),
        SettingSpec("ui.theme", "Theme", "Interface", C, "dark", choices=("system", "dark", "light")),
        SettingSpec("ui.accent_color", "Accent color", "Interface", C, "violet", choices=("violet", "cyan", "blue", "emerald", "rose")),
        SettingSpec("ui.overlay", "Floating availability flyout", "Interface", B, True),
        SettingSpec("ui.overlay_compact", "Compact flyout", "Interface", B, True),
        SettingSpec("ui.overlay_width", "Control rectangle width", "Interface", N, 300.0, minimum=260.0, maximum=720.0),
        SettingSpec("ui.overlay_height", "Control rectangle height", "Interface", N, 64.0, minimum=56.0, maximum=240.0),
        SettingSpec("ui.microphone_meter", "Microphone activity meter", "Interface", B, True),
        SettingSpec("ui.meter_interval_ms", "Meter and endpoint refresh interval", "Interface", N, 80.0, minimum=20.0, maximum=500.0, advanced=True),
        SettingSpec("ui.sounds", "Start, stop, and error sounds", "Interface", B, True),
        SettingSpec("ui.streaming_bubble", "Separate translucent speech bubble", "Interface", B, True),
        SettingSpec("ui.bubble_width", "Speech bubble width", "Interface", N, 420.0, minimum=280.0, maximum=900.0),
        SettingSpec("ui.bubble_opacity", "Speech bubble opacity", "Interface", N, 0.82, minimum=0.35, maximum=0.98, advanced=True),
        SettingSpec("ui.preview_near_caret", "Anchor bubble near caret at recording start", "Interface", B, True),
        SettingSpec("ui.preview_offset_pixels", "Caret preview gap", "Interface", N, 16.0, minimum=0.0, maximum=120.0, advanced=True),
        SettingSpec("ui.bubble_offset_x", "Bubble horizontal anchor offset", "Interface", N, 18, minimum=-1200, maximum=1200, advanced=True),
        SettingSpec("ui.bubble_offset_y", "Bubble vertical anchor offset", "Interface", N, -88, minimum=-1200, maximum=1200, advanced=True),
        SettingSpec("privacy.transcript_history", "Private local transcript recovery", "Privacy", B, False),
        SettingSpec("privacy.raw_audio_retention", "Retain raw audio", "Privacy", B, False, sensitive=True),
        SettingSpec("privacy.runtime_diagnostics", "Transcript-free diagnostics", "Privacy", B, True),
        SettingSpec("plugins.directory", "Local plugin directory", "Plugins", P, "plugins"),
        SettingSpec("plugins.enabled", "Enable local plugins", "Plugins", B, True),
        SettingSpec("plugins.entry_points", "Enable installed entry-point plugins", "Plugins", B, True, advanced=True),
        SettingSpec("compatibility.custom_text_controls", "Allow pattern-backed Custom controls", "Compatibility", B, True),
        SettingSpec("compatibility.fail_closed", "Fail closed when target safety is uncertain", "Compatibility", B, True),
    )
    return tuple(
        replace(
            spec,
            description=_SETTING_HELP[spec.key][0],
            guidance=_SETTING_HELP[spec.key][1],
        )
        for spec in specs
    )
