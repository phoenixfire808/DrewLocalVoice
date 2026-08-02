import ctypes
import json
import tempfile
import threading
import time
import unittest
import wave
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from dictation_features import LiveCommitter
from streaming_dictation import StreamResult

from local_voice import (
    AppConfig,
    append_runtime_event,
    AudioRecorder,
    CaretContext,
    FocusedTargetInfo,
    INPUT,
    LocalVoiceApp,
    RuntimeProfile,
    SpeechEndDetector,
    WhisperBackend,
    create_uia_automation,
    choose_runtime_profile,
    choose_session_preceding_text,
    choose_saved_device,
    insertion_target_is_safe,
    insertion_target_safety,
    main,
    normalize_transcript,
    uia_control_is_editable,
    probe_gpu_free_vram_mb,
    preferred_bubble_anchor,
    replace_hotkey,
    resample_audio,
    resolve_hotkey,
    tail_is_quiet,
    write_wav,
)


class CoreTests(unittest.TestCase):
    def test_bubble_anchor_prefers_text_caret_then_falls_back_to_mouse(self):
        self.assertEqual(
            preferred_bubble_anchor((600, 500), (900, 700)),
            (600, 500),
        )
        self.assertEqual(preferred_bubble_anchor(None, (900, 700)), (900, 700))
        self.assertIsNone(preferred_bubble_anchor(None, None))

    def test_app_preparation_suppresses_inferred_period_but_preserves_internal_dot(self):
        app = LocalVoiceApp.__new__(LocalVoiceApp)
        app.config = AppConfig(
            automatic_punctuation=True,
            suppress_inferred_trailing_period=True,
        )
        app.active_dictation_profile = None

        self.assertEqual(
            app._prepare_dictated_text("python script.py."),
            "python script.py",
        )

    def test_exact_slash_final_insertion_has_no_automatic_space(self):
        class Variable:
            def set(self, _value):
                pass

        class Widget:
            def configure(self, **_kwargs):
                pass

            def delete(self, *_args):
                pass

            def insert(self, *_args):
                pass

        app = LocalVoiceApp.__new__(LocalVoiceApp)
        app.config = SimpleNamespace(
            show_overlay=False,
            hotkey="Ctrl + Alt + Space",
            filter_profanity=False,
            automatic_punctuation=True,
            custom_replacements="",
            custom_vocabulary="",
            smart_continuation=True,
            live_insert=True,
        )
        app.record_button = Widget()
        app.metrics_var = Variable()
        app.transcript_label_var = Variable()
        app.text = Widget()
        app.live_committer = LiveCommitter(holdback_words=0)
        app.live_insertion_suspended = False
        app.session_live_payload = ""
        app.session_preceding_text = ""
        app.last_inserted_payload = ""
        app.last_inserted_target = 0
        app.last_inserted_at = 0.0
        app._target_is_active = lambda _target: True
        app._set_status = lambda *_args: None

        with patch("local_voice.type_unicode") as send:
            app._finish_transcription(
                "slash",
                {"stop_to_text_seconds": 0.01, "reused_partial": False},
                0.5,
                True,
                41,
            )

        send.assert_called_once_with("/", 41)

    def test_direct_empty_caret_context_beats_stale_same_window_history(self):
        self.assertEqual(
            choose_session_preceding_text(
                CaretContext(supported=True, preceding_text=""),
                same_recent_target=True,
                last_inserted_payload="stale prior text ",
            ),
            "",
        )

    def test_recent_same_target_history_is_only_a_context_fallback(self):
        self.assertEqual(
            choose_session_preceding_text(
                CaretContext(supported=False),
                same_recent_target=True,
                last_inserted_payload="prior fragment ",
            ),
            "prior fragment ",
        )
        self.assertEqual(
            choose_session_preceding_text(
                CaretContext(supported=False),
                same_recent_target=False,
                last_inserted_payload="prior fragment ",
            ),
            "",
        )

    def test_custom_uia_control_requires_edit_pattern_and_keyboard_focus(self):
        self.assertTrue(
            uia_control_is_editable(
                50025,
                keyboard_focusable=True,
                text_pattern_available=True,
                value_pattern_available=False,
                read_only=False,
            )
        )
        self.assertFalse(
            uia_control_is_editable(
                50025,
                keyboard_focusable=True,
                text_pattern_available=False,
                value_pattern_available=False,
                read_only=False,
            )
        )
        self.assertFalse(
            uia_control_is_editable(
                50025,
                keyboard_focusable=True,
                text_pattern_available=True,
                value_pattern_available=False,
                read_only=True,
            )
        )

    def test_insertion_safety_reports_specific_rejection_reason(self):
        safe, reason = insertion_target_safety(
            41,
            inspector=lambda: FocusedTargetInfo(True, False, False),
            foreground_getter=lambda: 41,
        )
        self.assertFalse(safe)
        self.assertEqual(reason, "unsupported_control")

        safe, reason = insertion_target_safety(
            41,
            inspector=lambda: FocusedTargetInfo(True, False, True),
            foreground_getter=lambda: 99,
        )
        self.assertFalse(safe)
        self.assertEqual(reason, "foreground_changed")

    def test_overlay_position_defaults_are_persistable(self):
        config = AppConfig()
        self.assertIsNone(config.overlay_x)
        self.assertIsNone(config.overlay_y)
        self.assertEqual((config.overlay_width, config.overlay_height), (300, 64))
        self.assertTrue(config.streaming_bubble)
        self.assertEqual(config.bubble_width, 420)
        self.assertAlmostEqual(config.bubble_opacity, 0.82)
        self.assertEqual((config.bubble_offset_x, config.bubble_offset_y), (18, -88))
        self.assertEqual(config.theme_mode, "dark")
        self.assertEqual(config.accent_color, "violet")

    def test_sendinput_structure_matches_native_windows_abi(self):
        expected_size = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
        self.assertEqual(ctypes.sizeof(INPUT), expected_size)

    def test_runtime_trace_records_structured_metadata_without_transcript(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "runtime-events.jsonl"

            append_runtime_event(
                "partial",
                path=path,
                target_window=41,
                text_chars=12,
                target_safe=True,
            )

            event = json.loads(path.read_text(encoding="utf-8").strip())
            self.assertEqual(event["event"], "partial")
            self.assertEqual(event["target_window"], 41)
            self.assertEqual(event["text_chars"], 12)
            self.assertNotIn("text", event)

    def test_stable_partial_streams_into_original_active_chat_target(self):
        app = LocalVoiceApp.__new__(LocalVoiceApp)
        app.recording = True
        app.speech_end_detector = None
        app.last_recognized_partial = ""
        app._prepare_dictated_text = lambda text: text
        app.transcript_label_var = SimpleNamespace(set=lambda value: None)
        app.text = SimpleNamespace(
            delete=lambda *args: None,
            insert=lambda *args: None,
        )
        app.metrics_var = SimpleNamespace(set=lambda value: None)
        app.config = SimpleNamespace(
            show_overlay=False,
            hotkey_auto_insert=True,
            live_insert=True,
        )
        app.command_debouncer = SimpleNamespace(update=lambda text: None)
        app.hotkey_started_recording = True
        app.live_insertion_suspended = False
        app.live_committer = SimpleNamespace(
            accept_stable=lambda text: SimpleNamespace(
                conflict=False,
                text_to_insert="hello",
            )
        )
        app.target_window = 41
        app._target_is_active = lambda target: target == 41
        app.session_live_payload = ""

        result = StreamResult(
            text="hello world",
            processed_samples=32_000,
            inference_seconds=0.08,
            completed_at=1.0,
            stable_text="hello",
        )
        with patch("local_voice.type_unicode") as type_unicode:
            app._show_partial(result)

        type_unicode.assert_called_once_with("hello", 41)
        self.assertEqual(app.session_live_payload, "hello")

    def test_review_mode_previews_partial_without_typing_then_commits_complete_final(self):
        class Widget:
            def configure(self, **_kwargs):
                pass

            def delete(self, *_args):
                pass

            def insert(self, *_args):
                pass

        app = LocalVoiceApp.__new__(LocalVoiceApp)
        app.recording = True
        app.speech_end_detector = None
        app.last_recognized_partial = ""
        app.transcript_label_var = SimpleNamespace(set=lambda _value: None)
        app.metrics_var = SimpleNamespace(set=lambda _value: None)
        app.text = Widget()
        app.record_button = Widget()
        app.config = AppConfig(show_overlay=False, live_insert=False)
        app.active_dictation_profile = None
        app.command_debouncer = SimpleNamespace(update=lambda _text: None)
        app.hotkey_started_recording = True
        app.live_insertion_suspended = False
        app.live_committer = LiveCommitter(holdback_words=2)
        app.target_window = 41
        app._target_is_active = lambda target: target == 41
        app._set_status = lambda *_args: None
        app.session_live_payload = ""
        app.session_preceding_text = ""
        app.last_inserted_payload = ""
        app.last_inserted_target = 0
        app.last_inserted_at = 0.0

        partial = StreamResult(
            text="all of the visible ending",
            processed_samples=32_000,
            inference_seconds=0.08,
            completed_at=1.0,
            stable_text="all of the",
        )
        with patch("local_voice.type_unicode") as send:
            app._show_partial(partial)
            send.assert_not_called()
            app._finish_transcription(
                "all of the visible ending is committed",
                {"stop_to_text_seconds": 0.01, "reused_partial": False},
                0.5,
                True,
                41,
            )

        send.assert_called_once_with(
            "all of the visible ending is committed ",
            41,
        )

    def test_main_hides_large_window_before_building_application(self):
        events = []

        class Root:
            def withdraw(self):
                events.append("withdraw")

            def mainloop(self):
                events.append("mainloop")

        root = Root()
        with patch("local_voice.tk.Tk", return_value=root), patch(
            "local_voice.LocalVoiceApp",
            side_effect=lambda current: events.append("build"),
        ):
            main()

        self.assertEqual(events, ["withdraw", "build", "mainloop"])

    def test_silence_auto_stop_never_arms_before_real_speech(self):
        detector = SpeechEndDetector(
            silence_seconds=2.0,
            min_speech_seconds=0.3,
            rms_threshold=0.001,
        )

        self.assertFalse(detector.observe(0.0002, now=0.0))
        self.assertFalse(detector.observe(0.0002, now=10.0))

    def test_default_speech_threshold_rejects_measured_headset_idle_level(self):
        detector = SpeechEndDetector(silence_seconds=1.0)

        for step in range(20):
            self.assertFalse(detector.observe(0.0011, now=step * 0.1))

        self.assertFalse(detector.speech_started)

    def test_recognizer_armed_detector_ignores_noise_until_text_exists(self):
        detector = SpeechEndDetector(
            silence_seconds=1.0,
            require_recognized_speech=True,
        )

        for step in range(20):
            self.assertFalse(detector.observe(0.02, now=step * 0.1))
        self.assertFalse(detector.speech_started)

        detector.mark_recognized_speech(now=2.0)
        self.assertTrue(detector.speech_started)
        self.assertFalse(detector.observe(0.0001, now=2.9))
        self.assertTrue(detector.observe(0.0001, now=3.01))

    def test_silence_auto_stop_requires_sustained_speech_then_quiet(self):
        detector = SpeechEndDetector(
            silence_seconds=2.0,
            min_speech_seconds=0.3,
            rms_threshold=0.001,
        )

        self.assertFalse(detector.observe(0.005, now=0.0))
        self.assertFalse(detector.observe(0.005, now=0.2))
        self.assertFalse(detector.observe(0.005, now=0.35))
        self.assertFalse(detector.observe(0.0002, now=2.30))
        self.assertTrue(detector.observe(0.0002, now=2.36))

    def test_silence_auto_stop_ignores_short_noise_and_resets_for_more_speech(self):
        detector = SpeechEndDetector(
            silence_seconds=2.0,
            min_speech_seconds=0.3,
            rms_threshold=0.001,
        )

        detector.observe(0.005, now=0.0)
        detector.observe(0.0002, now=0.1)
        self.assertFalse(detector.observe(0.0002, now=5.0))
        detector.observe(0.005, now=6.0)
        detector.observe(0.005, now=6.31)
        self.assertFalse(detector.observe(0.0002, now=8.0))
        self.assertFalse(detector.observe(0.005, now=8.1))
        self.assertFalse(detector.observe(0.0002, now=10.0))
        self.assertTrue(detector.observe(0.0002, now=10.11))

    def test_hotkey_choices_resolve_to_windows_modifiers_and_virtual_keys(self):
        self.assertEqual(resolve_hotkey("Ctrl + Alt + Space"), (0x0003, 0x20))
        self.assertEqual(resolve_hotkey("F8"), (0, 0x77))
        self.assertEqual(resolve_hotkey("F12"), (0, 0x7B))
        with self.assertRaises(ValueError):
            resolve_hotkey("Ctrl + Shift + Mystery")

    def test_hotkey_replacement_restores_previous_binding_on_conflict(self):
        events = []

        class FakeHotkey:
            def __init__(self, callback, label):
                self.label = label
                self.error = "already used" if label == "F8" else None

            def start(self):
                events.append(("start", self.label))

            def stop(self):
                events.append(("stop", self.label))

        current = FakeHotkey(lambda: None, "Ctrl + Alt + Space")
        active, applied, error = replace_hotkey(
            current,
            "F8",
            "Ctrl + Alt + Space",
            lambda: None,
            factory=FakeHotkey,
        )

        self.assertEqual(applied, "Ctrl + Alt + Space")
        self.assertEqual(active.label, "Ctrl + Alt + Space")
        self.assertEqual(error, "already used")
        self.assertEqual(
            events,
            [
                ("stop", "Ctrl + Alt + Space"),
                ("start", "F8"),
                ("stop", "F8"),
                ("start", "Ctrl + Alt + Space"),
            ],
        )

    def test_hotkey_replacement_keeps_available_requested_binding(self):
        class FakeHotkey:
            def __init__(self, callback, label):
                self.label = label
                self.error = None

            def start(self):
                pass

            def stop(self):
                pass

        current = FakeHotkey(lambda: None, "Ctrl + Alt + Space")
        active, applied, error = replace_hotkey(
            current,
            "F9",
            "Ctrl + Alt + Space",
            lambda: None,
            factory=FakeHotkey,
        )

        self.assertEqual(active.label, "F9")
        self.assertEqual(applied, "F9")
        self.assertIsNone(error)

    @unittest.skipUnless(os.name == "nt", "Windows UI Automation only")
    def test_native_uia_constructor_is_available_without_a_progid(self):
        automation = create_uia_automation()

        self.assertIsNotNone(automation)

    def test_live_insert_defaults_to_review_then_complete_commit(self):
        self.assertFalse(AppConfig().live_insert)

    def test_save_settings_preserves_selected_timestamp_live_value(self):
        class Value:
            def __init__(self, value):
                self.value = value

            def get(self):
                return self.value

            def set(self, value):
                self.value = value

        saved = []
        app = LocalVoiceApp.__new__(LocalVoiceApp)
        app.device_var = Value("missing")
        app.devices = []
        app.runtime_profile = SimpleNamespace(model_name="base.en")
        app.live_insert_var = Value(True)
        app.overlay_var = Value(True)
        app.auto_punctuation_var = Value(True)
        app.profanity_var = Value(False)
        app.auto_stop_var = Value(True)
        app.silence_wait_var = Value("Normal (2.0 s)")
        app.command_wait_var = Value("Fast")
        app.config = AppConfig()
        app.config.save = lambda: saved.append(True)

        app._save_settings()

        self.assertTrue(app.config.live_insert)
        self.assertTrue(app.live_insert_var.get())
        self.assertEqual(saved, [True])

    def test_insertion_target_fails_closed_for_password_or_focus_change(self):
        foreground = [41, 41]

        self.assertFalse(
            insertion_target_is_safe(
                41,
                inspector=lambda: FocusedTargetInfo(True, True, True),
                foreground_getter=lambda: foreground.pop(0),
            )
        )
        self.assertFalse(
            insertion_target_is_safe(
                41,
                inspector=lambda: FocusedTargetInfo(False, False, False),
                foreground_getter=lambda: 41,
            )
        )
        changed = iter((41, 99))
        self.assertFalse(
            insertion_target_is_safe(
                41,
                inspector=lambda: FocusedTargetInfo(True, False, True),
                foreground_getter=lambda: next(changed),
            )
        )

    def test_insertion_target_allows_same_accessible_edit_control(self):
        self.assertTrue(
            insertion_target_is_safe(
                41,
                inspector=lambda: FocusedTargetInfo(True, False, True),
                foreground_getter=lambda: 41,
            )
        )

    def test_insertion_target_rejects_active_ime_composition(self):
        self.assertFalse(
            insertion_target_is_safe(
                41,
                inspector=lambda: FocusedTargetInfo(True, False, True, True),
                foreground_getter=lambda: 41,
            )
        )

    def test_backend_instances_share_one_inference_lock(self):
        state_lock = threading.Lock()
        release = threading.Event()
        state = {"concurrent": 0, "maximum": 0}

        class SlowModel:
            def transcribe(self, audio, **kwargs):
                with state_lock:
                    state["concurrent"] += 1
                    state["maximum"] = max(state["maximum"], state["concurrent"])
                release.wait(timeout=1)
                with state_lock:
                    state["concurrent"] -= 1
                return [], SimpleNamespace(language="en", language_probability=1.0)

        profile = RuntimeProfile("base.en", "cpu", "int8", None, "test")
        backends = [WhisperBackend(model_factory=lambda *a, **k: SlowModel()) for _ in range(2)]
        workers = [
            threading.Thread(
                target=backend.transcribe_samples,
                args=(np.zeros(100, dtype=np.float32), profile),
            )
            for backend in backends
        ]
        for worker in workers:
            worker.start()
        time.sleep(0.05)
        release.set()
        for worker in workers:
            worker.join(timeout=1)

        self.assertEqual(state["maximum"], 1)

    def test_saved_microphone_name_wins_over_stale_device_index(self):
        devices = [
            {
                "index": 91,
                "name": "Microphone (3- onn Wired Gaming Headset)",
                "api": "Windows WASAPI",
            },
            {
                "index": 93,
                "name": "Voicemeeter Out B2 (VB-Audio Voicemeeter VAIO)",
                "api": "Windows WASAPI",
            },
        ]

        selected = choose_saved_device(
            devices,
            saved_name="Microphone (onn Wired Gaming Headset)",
            saved_index=93,
        )

        self.assertEqual(selected, 91)

    def test_resample_audio_converts_native_48k_capture_to_16k(self):
        source = np.full(4_800, 0.25, dtype=np.float32)

        converted = resample_audio(source, source_rate=48_000, target_rate=16_000)

        self.assertEqual(converted.dtype, np.float32)
        self.assertEqual(converted.size, 1_600)
        np.testing.assert_allclose(converted, 0.25, atol=1e-6)

    def test_recorder_snapshot_resamples_native_capture_rate(self):
        recorder = AudioRecorder(
            device_index=91, sample_rate=16_000, capture_rate=48_000
        )
        recorder._callback(
            np.ones((4_800, 1), dtype=np.float32), 4_800, None, None
        )

        snapshot = recorder.snapshot()

        self.assertEqual(snapshot.size, 1_600)

    def test_gpu_probe_parses_free_memory_and_fails_closed(self):
        class Result:
            stdout = "8104\n"

        self.assertEqual(
            probe_gpu_free_vram_mb(runner=lambda *args, **kwargs: Result()), 8104
        )

        def failed_runner(*args, **kwargs):
            raise OSError("nvidia-smi unavailable")

        self.assertEqual(probe_gpu_free_vram_mb(runner=failed_runner), 0)

    def test_audio_recorder_snapshot_is_ordered_and_non_destructive(self):
        recorder = AudioRecorder(device_index=0)
        recorder._callback(
            np.array([[0.1], [0.2]], dtype=np.float32), 2, None, None
        )
        recorder._callback(
            np.array([[0.3], [0.4]], dtype=np.float32), 2, None, None
        )

        first = recorder.snapshot()
        second = recorder.snapshot()

        np.testing.assert_allclose(first, [0.1, 0.2, 0.3, 0.4])
        np.testing.assert_array_equal(second, first)
        self.assertIsNot(first, second)

    def test_backend_transcribes_raw_float32_audio_with_profile(self):
        calls = []

        class FakeModel:
            def transcribe(self, audio, **kwargs):
                calls.append((audio, kwargs))
                return [
                    SimpleNamespace(
                        text=" instant local text ",
                        words=[
                            SimpleNamespace(
                                word=" instant", start=0.0, end=0.3, probability=0.98
                            ),
                            SimpleNamespace(
                                word=" local", start=0.3, end=0.6, probability=0.97
                            ),
                            SimpleNamespace(
                                word=" text", start=0.6, end=0.9, probability=0.96
                            ),
                        ],
                    )
                ], SimpleNamespace(
                    language="en", language_probability=1.0
                )

        factory_calls = []

        def factory(model_name, **kwargs):
            factory_calls.append((model_name, kwargs))
            return FakeModel()

        profile = RuntimeProfile("base.en", "cuda", "int8_float16", 0, "Instant")
        backend = WhisperBackend(model_factory=factory)
        text, metrics = backend.transcribe_samples(
            np.ones(8_000, dtype=np.float64), profile, fast=True
        )

        self.assertEqual(text, "instant local text")
        self.assertEqual(factory_calls[0][0], "base.en")
        self.assertEqual(factory_calls[0][1]["device"], "cuda")
        self.assertEqual(factory_calls[0][1]["device_index"], 0)
        self.assertEqual(factory_calls[0][1]["compute_type"], "int8_float16")
        self.assertIsInstance(calls[0][0], np.ndarray)
        self.assertEqual(calls[0][0].dtype, np.float32)
        self.assertEqual(calls[0][1]["beam_size"], 1)
        self.assertTrue(calls[0][1]["word_timestamps"])
        self.assertFalse(calls[0][1]["without_timestamps"])
        self.assertEqual(
            metrics["words"],
            (
                {"word": " instant", "start": 0.0, "end": 0.3, "probability": 0.98},
                {"word": " local", "start": 0.3, "end": 0.6, "probability": 0.97},
                {"word": " text", "start": 0.6, "end": 0.9, "probability": 0.96},
            ),
        )
        self.assertGreaterEqual(metrics["load_seconds"], 0.0)

    def test_backend_warmup_consumes_first_inference(self):
        calls = []

        class FakeModel:
            def transcribe(self, audio, **kwargs):
                calls.append(np.asarray(audio))
                return [], SimpleNamespace(language="en", language_probability=1.0)

        profile = RuntimeProfile("base.en", "cuda", "int8_float16", 0, "Instant")
        backend = WhisperBackend(model_factory=lambda *args, **kwargs: FakeModel())
        metrics = backend.preload_and_warm(profile)

        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].dtype, np.float32)
        self.assertEqual(calls[0].size, 24_000)
        self.assertTrue(metrics["ready"])

    def test_runtime_profile_uses_guarded_gpu_for_instant_mode(self):
        profile = choose_runtime_profile(free_vram_mb=4096, cuda_available=True)
        self.assertEqual(profile.device, "cuda")
        self.assertEqual(profile.device_index, 0)
        self.assertEqual(profile.compute_type, "int8_float16")
        self.assertEqual(profile.model_name, "base.en")

    def test_runtime_profile_uses_selected_distil_model_with_larger_guard(self):
        profile = choose_runtime_profile(
            free_vram_mb=7893,
            cuda_available=True,
            model_name="distil-large-v3.5",
        )
        self.assertEqual(profile.device, "cuda")
        self.assertEqual(profile.device_index, 0)
        self.assertEqual(profile.compute_type, "int8_float16")
        self.assertEqual(profile.model_name, "distil-large-v3.5")

        fallback = choose_runtime_profile(
            free_vram_mb=3500,
            cuda_available=True,
            model_name="distil-large-v3.5",
        )
        self.assertEqual(fallback.device, "cpu")
        self.assertEqual(fallback.model_name, "tiny.en")

    def test_runtime_profile_accepts_a_valid_custom_model_identifier(self):
        profile = choose_runtime_profile(
            free_vram_mb=6000,
            cuda_available=True,
            model_name="Systran/faster-whisper-large-v3",
        )

        self.assertEqual(profile.device, "cuda")
        self.assertEqual(profile.model_name, "Systran/faster-whisper-large-v3")

    def test_backend_passes_personal_vocabulary_and_english_to_distil(self):
        calls = []

        class Segment:
            text = " Drew uses Hermes"
            words = ()

        class Model:
            def transcribe(self, audio, **kwargs):
                calls.append(kwargs)
                return iter([Segment()]), SimpleNamespace(
                    language="en", language_probability=1.0
                )

        backend = WhisperBackend(hotwords="Drew, Hermes, Glitch Factor")
        backend._model = Model()
        backend._signature = (
            "distil-large-v3.5",
            "cuda",
            "int8_float16",
            0,
        )
        profile = RuntimeProfile(
            "distil-large-v3.5", "cuda", "int8_float16", 0, "test"
        )

        backend.transcribe_samples(np.zeros(16_000, dtype=np.float32), profile)

        self.assertEqual(calls[0]["language"], "en")
        self.assertEqual(calls[0]["hotwords"], "Drew, Hermes, Glitch Factor")
        self.assertIn("Drew", calls[0]["initial_prompt"])

    def test_runtime_profile_falls_back_when_gpu_guard_fails(self):
        for free_vram_mb, cuda_available in ((1024, True), (8192, False)):
            with self.subTest(free_vram_mb=free_vram_mb, cuda_available=cuda_available):
                profile = choose_runtime_profile(free_vram_mb, cuda_available)
                self.assertEqual(profile.device, "cpu")
                self.assertIsNone(profile.device_index)
                self.assertEqual(profile.compute_type, "int8")
                self.assertEqual(profile.model_name, "tiny.en")

    def test_quiet_short_tail_can_reuse_latest_partial(self):
        samples = np.zeros(16_000, dtype=np.float32)
        self.assertTrue(
            tail_is_quiet(samples, processed_samples=12_000, max_tail_seconds=0.3)
        )

    def test_spoken_or_stale_tail_requires_final_inference(self):
        speech_tail = np.zeros(16_000, dtype=np.float32)
        speech_tail[12_000:] = 0.02
        self.assertFalse(
            tail_is_quiet(speech_tail, processed_samples=12_000, max_tail_seconds=0.3)
        )
        self.assertFalse(
            tail_is_quiet(np.zeros(16_000, dtype=np.float32), processed_samples=0, max_tail_seconds=0.3)
        )

    def test_normalize_transcript(self):
        self.assertEqual(normalize_transcript("  hello\n  local   voice  "), "hello local voice")

    def test_write_wav_is_16k_mono_pcm(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.wav"
            samples = np.linspace(-0.25, 0.25, 1600, dtype=np.float32)
            write_wav(path, samples)
            with wave.open(str(path), "rb") as wav:
                self.assertEqual(wav.getnchannels(), 1)
                self.assertEqual(wav.getsampwidth(), 2)
                self.assertEqual(wav.getframerate(), 16000)
                self.assertEqual(wav.getnframes(), 1600)


if __name__ == "__main__":
    unittest.main()
