import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from drew_local_voice.doctor import (
    DOCTOR_SCHEMA_VERSION,
    CheckResult,
    DoctorReport,
    build_doctor_report,
    choose_default_input_device,
    doctor_cli_main,
    enumerate_input_devices,
    idle_unload_due,
    model_appears_loadable,
    normalize_idle_unload_minutes,
    parse_cli_args,
    parse_hotkey_label,
    probe_gpu_inventory,
    read_runtime_events,
    reduce_runtime_events,
    run_doctor,
    sanitize_runtime_event,
    tail_text_file,
)


class IdleUnloadTimerTests(unittest.TestCase):
    def test_normalize_defaults_and_clamps(self):
        self.assertEqual(normalize_idle_unload_minutes(None), 10.0)
        self.assertEqual(normalize_idle_unload_minutes("bad"), 10.0)
        self.assertEqual(normalize_idle_unload_minutes(-3), 0.0)
        self.assertEqual(normalize_idle_unload_minutes(0), 0.0)
        self.assertEqual(normalize_idle_unload_minutes(15), 15.0)
        self.assertEqual(normalize_idle_unload_minutes(99999), 24 * 60)

    def test_due_only_after_idle_window_when_loaded(self):
        self.assertFalse(
            idle_unload_due(
                last_activity_monotonic=100.0,
                now_monotonic=100.0 + 9 * 60,
                idle_unload_minutes=10,
                model_loaded=True,
            )
        )
        self.assertTrue(
            idle_unload_due(
                last_activity_monotonic=100.0,
                now_monotonic=100.0 + 10 * 60,
                idle_unload_minutes=10,
                model_loaded=True,
            )
        )

    def test_not_due_when_disabled_busy_or_unloaded(self):
        self.assertFalse(
            idle_unload_due(
                last_activity_monotonic=0.0,
                now_monotonic=3600.0,
                idle_unload_minutes=0,
                model_loaded=True,
            )
        )
        self.assertFalse(
            idle_unload_due(
                last_activity_monotonic=0.0,
                now_monotonic=3600.0,
                idle_unload_minutes=10,
                model_loaded=False,
            )
        )
        self.assertFalse(
            idle_unload_due(
                last_activity_monotonic=0.0,
                now_monotonic=3600.0,
                idle_unload_minutes=10,
                model_loaded=True,
                recording=True,
            )
        )
        self.assertFalse(
            idle_unload_due(
                last_activity_monotonic=0.0,
                now_monotonic=3600.0,
                idle_unload_minutes=10,
                model_loaded=True,
                busy=True,
            )
        )


class DoctorPureTests(unittest.TestCase):
    def test_hotkey_parse(self):
        ok, _ = parse_hotkey_label("Ctrl + Alt + Space")
        self.assertTrue(ok)
        ok, _ = parse_hotkey_label("F8")
        self.assertTrue(ok)
        ok, detail = parse_hotkey_label("Ctrl+Shift+Z")
        self.assertFalse(ok)
        self.assertIn("unsupported", detail)

    def test_model_path_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            model_dir = Path(tmp) / "ct2-model"
            model_dir.mkdir()
            ok, detail = model_appears_loadable(
                str(model_dir),
                path_exists=lambda p: Path(p).exists(),
            )
            self.assertTrue(ok)
            self.assertIn("local path", detail)

    def test_report_exit_codes(self):
        report = DoctorReport()
        report.add(CheckResult("a", True, "ok", critical=True))
        self.assertEqual(report.exit_code(), 0)
        report.add(CheckResult("b", False, "nope", critical=True))
        self.assertEqual(report.exit_code(), 1)
        soft = DoctorReport()
        soft.add(CheckResult("c", False, "warn", critical=False))
        self.assertEqual(soft.exit_code(), 0)

    def test_report_json_contract_is_versioned_ordered_and_deterministic(self):
        report = DoctorReport()
        report.add(CheckResult("first", True, "ready", critical=True))
        report.add(CheckResult("second", False, "warning", critical=False))

        first = report.format_json()
        second = report.format_json()
        payload = json.loads(first)

        self.assertEqual(first, second)
        self.assertEqual(DOCTOR_SCHEMA_VERSION, 1)
        self.assertEqual(
            payload,
            {
                "schema_version": 1,
                "status": "pass",
                "exit_code": 0,
                "checks": [
                    {
                        "name": "first",
                        "ok": True,
                        "critical": True,
                        "detail": "ok",
                    },
                    {
                        "name": "second",
                        "ok": False,
                        "critical": False,
                        "detail": "warning",
                    },
                ],
            },
        )
        self.assertIn("RESULT: PASS", report.format_text())

    def test_report_json_failure_matches_exit_code(self):
        report = DoctorReport([CheckResult("broken", False, "unavailable")])

        payload = report.to_dict()

        self.assertEqual(payload["status"], "fail")
        self.assertEqual(payload["exit_code"], 1)
        self.assertEqual(payload["checks"][0]["detail"], "failed")

    def test_report_structured_output_never_serializes_human_detail(self):
        secret = "REPORT_DETAIL_SECRET_SENTINEL"
        report = DoctorReport(
            [
                CheckResult("safe.pass", True, secret, critical=True),
                CheckResult("safe.warn", False, secret, critical=False),
                CheckResult("safe.fail", False, secret, critical=True),
            ]
        )

        payload = report.to_dict()
        encoded = report.format_json()

        self.assertEqual(
            [check["detail"] for check in payload["checks"]],
            ["ok", "warning", "failed"],
        )
        self.assertNotIn(secret, json.dumps(payload, sort_keys=True))
        self.assertNotIn(secret, encoded)
        self.assertIn(secret, report.format_text())

    def test_build_report_never_emits_raw_runtime_event_lines(self):
        secret = "RUNTIME_EVENT_SECRET_SENTINEL"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            events_path = root / "runtime-events.jsonl"
            events_path.write_text(
                json.dumps(
                    {
                        "event": "pipeline_failed",
                        "timestamp": 1000.0,
                        "transcript": secret,
                        "secret": secret,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            report = build_doctor_report(
                config_path=root / "missing-config.json",
                config_data=None,
                devices=(),
                default_device_index=None,
                model_name="tiny.en",
                hotkey="Ctrl + Alt + Space",
                cuda_devices=(),
                runtime_events_path=events_path,
                faster_whisper_importable=True,
                selftest=False,
            )

        self.assertNotIn(secret, report.format_text())
        self.assertNotIn(secret, report.format_json())
        tail_check = next(c for c in report.checks if c.name == "runtime_events.tail")
        self.assertEqual(tail_check.detail, "event log present; content omitted")

    def test_runtime_event_sanitizer_allowlists_health_metadata(self):
        event = {
            "event": "engine_ready",
            "timestamp": "2026-08-10T23:00:00Z",
            "pid": 123,
            "process_name": "GlitchScribe.exe",
            "success": True,
            "status": "ready",
            "failure_category": "none",
            "error_class": "DeviceError",
            "device_index": 2,
            "device_name": "Headset",
            "host_api": "WASAPI",
            "channels": 1,
            "sample_rate": 48000,
            "gpu_name": "RTX",
            "free_vram_mb": 7000,
            "compute_type": "int8_float16",
            "runtime_version": "4.6.0",
            "listener_active": True,
            "overlay_visible": False,
            "overlay_rect": {"left": 10, "top": 20, "right": 110, "bottom": 70},
            "control_rects": {
                "stop": {"x": 1, "y": 2, "width": 30, "height": 20},
            },
            "target_hwnd": 999,
            "target_process": "editor.exe",
            "duration_ms": 125.5,
            "latency_ms": 42,
        }

        sanitized = sanitize_runtime_event(event)

        self.assertEqual(
            sanitized,
            {
                "event": "engine_ready",
                "timestamp": "2026-08-10T23:00:00Z",
                "status": "ready",
                "failure_category": "none",
                "error_class": "deviceerror",
                "success": True,
                "listener_active": True,
                "overlay_visible": False,
                "pid": 123,
                "device_index": 2,
                "channels": 1,
                "sample_rate": 48000,
                "free_vram_mb": 7000,
                "target_hwnd": 999,
                "duration_ms": 125.5,
                "latency_ms": 42,
                "overlay_rect": {"left": 10, "top": 20, "right": 110, "bottom": 70},
                "control_rects": {
                    "stop": {"x": 1, "y": 2, "width": 30, "height": 20},
                },
            },
        )
        self.assertEqual(
            json.dumps(sanitized, sort_keys=True),
            json.dumps(sanitize_runtime_event(event), sort_keys=True),
        )

    def test_runtime_event_sanitizer_drops_content_secrets_and_unknown_nested_data(self):
        secret = "TOP_SECRET_SENTINEL"
        event = {
            "event": "pipeline_failed",
            "timestamp": 1000.0,
            "failure_category": "insertion",
            "transcript": secret,
            "text": secret,
            "selected_text": secret,
            "selection": secret,
            "prompt": secret,
            "messages": [secret],
            "clipboard": secret,
            "audio": secret,
            "samples": [1, 2],
            "payload": {"safe_looking": secret},
            "api_key": secret,
            "token": secret,
            "password": secret,
            "secret": secret,
            "auth": secret,
            "authorization": secret,
            "unknown": {"nested": secret},
            "overlay_rect": {"left": 1, "top": "unsafe", "unknown": secret},
        }

        sanitized = sanitize_runtime_event(event)
        encoded = json.dumps(sanitized, sort_keys=True)

        self.assertEqual(
            sanitized,
            {
                "event": "pipeline_failed",
                "timestamp": 1000.0,
                "failure_category": "insertion",
                "overlay_rect": {"left": 1},
            },
        )
        self.assertNotIn(secret, encoded)

    def test_runtime_event_sanitizer_drops_semantically_untrusted_strings(self):
        secret = "SEMANTIC_STRING_SECRET_SENTINEL"
        formerly_free_form = (
            "event",
            "event_name",
            "type",
            "timestamp",
            "ts",
            "process_name",
            "status",
            "failure_category",
            "error_class",
            "device_name",
            "host_api",
            "api",
            "gpu_name",
            "compute_type",
            "runtime_version",
            "ctranslate2_version",
            "target_process",
        )

        for key in formerly_free_form:
            with self.subTest(key=key):
                event = {"event": "engine_ready", "timestamp": 1000.0, key: secret}
                sanitized = sanitize_runtime_event(event)
                self.assertNotIn(secret, json.dumps(sanitized, sort_keys=True))

    def test_runtime_event_sanitizer_restricts_error_classes_to_health_allowlist(self):
        accepted = {
            "unknown": "unknown",
            "PortAudioError": "portaudioerror",
            "DeviceError": "deviceerror",
            "RuntimeError": "runtimeerror",
            "TimeoutError": "timeouterror",
            "ValueError": "valueerror",
            "OSError": "oserror",
            "CudaError": "cudaerror",
            "CTranslate2Error": "ctranslate2error",
            "TranscriptionError": "transcriptionerror",
            "InsertionError": "insertionerror",
            "HotkeyError": "hotkeyerror",
            "OverlayError": "overlayerror",
            "TargetError": "targeterror",
            "ConfigError": "configerror",
        }
        for raw_class, expected in accepted.items():
            with self.subTest(raw_class=raw_class):
                sanitized = sanitize_runtime_event(
                    {"event": "pipeline_failed", "timestamp": 999.0, "error_class": raw_class}
                )
                self.assertEqual(sanitized.get("error_class"), expected)
                self.assertLessEqual(len(expected), 64)

        rejected = (
            None,
            "SecretError",
            "TOP_SECRET_SENTINEL_Error",
            "A" * 300 + "Error",
            "UnrecognizedException",
        )
        for raw_class in rejected:
            with self.subTest(raw_class=raw_class):
                event = {
                    "event": "pipeline_failed",
                    "timestamp": 999.0,
                    "error_class": raw_class,
                }
                sanitized = sanitize_runtime_event(event)
                self.assertNotIn("error_class", sanitized)
                encoded = json.dumps(sanitized, sort_keys=True)
                if isinstance(raw_class, str):
                    self.assertNotIn(raw_class, encoded)
                _, outcome = reduce_runtime_events(
                    [
                        {"event": "engine_ready", "timestamp": 995.0},
                        event,
                    ],
                    now=1000.0,
                    freshness_seconds=30.0,
                )
                self.assertIsNotNone(outcome)
                self.assertEqual(outcome["error_class"], "unknown")
                if isinstance(raw_class, str):
                    self.assertNotIn(raw_class, json.dumps(outcome, sort_keys=True))

    def test_runtime_event_reducer_rejects_invalid_timestamp_aliases(self):
        cases = (
            (
                "malformed timestamp with valid ts",
                {"timestamp": "not-a-timestamp", "ts": 1000.0},
            ),
            (
                "nonfinite timestamp with valid ts",
                {"timestamp": float("nan"), "ts": 1000.0},
            ),
            (
                "out-of-range timestamp with valid ts",
                {"timestamp": 10**400, "ts": 1000.0},
            ),
            (
                "valid timestamp with malformed ts",
                {"timestamp": 1000.0, "ts": "not-a-timestamp"},
            ),
            (
                "conflicting valid aliases",
                {"timestamp": 1000.0, "ts": "1970-01-01T00:16:41Z"},
            ),
        )
        for label, aliases in cases:
            with self.subTest(label=label):
                event = {"event": "engine_ready", **aliases}
                sanitized = sanitize_runtime_event(event)
                self.assertNotIn("not-a-timestamp", json.dumps(sanitized, sort_keys=True))
                check, _ = reduce_runtime_events(
                    [event], now=1010.0, freshness_seconds=30.0
                )
                self.assertFalse(check.ok)
                self.assertTrue(check.critical)

        same_instant = {
            "event": "engine_ready",
            "timestamp": 1000.0,
            "ts": "1970-01-01T00:16:40Z",
        }
        check, _ = reduce_runtime_events(
            [same_instant], now=1010.0, freshness_seconds=30.0
        )
        self.assertTrue(check.ok)

    def test_runtime_event_sanitizer_drops_non_finite_numbers(self):
        sanitized = sanitize_runtime_event(
            {
                "event": "engine_ready",
                "timestamp": float("nan"),
                "free_vram_mb": float("inf"),
                "latency_ms": float("-inf"),
                "overlay_rect": {"left": float("nan"), "top": 10},
            }
        )

        self.assertEqual(
            sanitized,
            {"event": "engine_ready", "overlay_rect": {"top": 10}},
        )
        self.assertEqual(
            json.dumps(sanitized, allow_nan=False, sort_keys=True),
            '{"event": "engine_ready", "overlay_rect": {"top": 10}}',
        )

    def test_runtime_event_sanitizer_drops_nonfinite_numbers_and_unknown_controls(self):
        secret = "TOP_SECRET_SENTINEL"
        sanitized = sanitize_runtime_event(
            {
                "event": "engine_ready",
                "timestamp": float("nan"),
                "latency_ms": float("inf"),
                "overlay_rect": {"left": float("-inf"), "top": 2},
                "control_rects": {
                    "stop": {"x": 1, "y": 2, "width": 3, "height": 4},
                    secret: {"x": 9, "y": 9, "width": 9, "height": 9},
                },
            }
        )

        self.assertEqual(
            sanitized,
            {
                "event": "engine_ready",
                "overlay_rect": {"top": 2},
                "control_rects": {
                    "stop": {"x": 1, "y": 2, "width": 3, "height": 4},
                },
            },
        )
        self.assertNotIn(secret, json.dumps(sanitized, allow_nan=False))

    def test_runtime_event_reducer_reports_fresh_engine_and_latest_terminal_outcome(self):
        secret = "TOP_SECRET_SENTINEL"
        events = [
            None,
            {"event": "engine_ready", "timestamp": 980.0},
            {
                "event": "pipeline_failed",
                "timestamp": 990.0,
                "status": "failed",
                "failure_category": "Audio Capture",
                "error_class": "DeviceError",
                "transcript": secret,
            },
            {
                "event": "pipeline_succeeded",
                "timestamp": 1005.0,
                "success": True,
                "status": "complete",
                "text": secret,
            },
            {"event": "engine_ready", "timestamp": 1000.0, "prompt": secret},
        ]

        engine_check, outcome = reduce_runtime_events(
            events,
            now=1010.0,
            freshness_seconds=30.0,
        )

        self.assertEqual(engine_check.name, "runtime.engine_ready")
        self.assertTrue(engine_check.ok)
        self.assertTrue(engine_check.critical)
        self.assertEqual(
            engine_check.detail,
            "fresh age_seconds=10.000 threshold_seconds=30.000",
        )
        self.assertEqual(
            outcome,
            {
                "event": "pipeline_succeeded",
                "timestamp": 1005.0,
                "success": True,
                "status": "complete",
                "failure_category": "none",
                "error_class": "none",
            },
        )
        self.assertNotIn(secret, json.dumps(outcome, sort_keys=True))

    def test_runtime_event_reducer_selects_newest_engine_ready_by_timestamp(self):
        engine_check, _ = reduce_runtime_events(
            [
                {"event": "engine_ready", "timestamp": 1000.0},
                {"event": "engine_ready", "timestamp": 990.0},
            ],
            now=1010.0,
            freshness_seconds=15.0,
        )

        self.assertTrue(engine_check.ok)
        self.assertEqual(
            engine_check.detail,
            "fresh age_seconds=10.000 threshold_seconds=15.000",
        )

    def test_runtime_event_reducer_fails_for_any_malformed_engine_timestamp_order(self):
        cases = (
            [
                {"event": "engine_ready", "timestamp": "malformed"},
                {"event": "engine_ready", "timestamp": 1000.0},
            ],
            [
                {"event": "engine_ready", "timestamp": 1000.0},
                {"event": "engine_ready", "timestamp": "malformed"},
            ],
            [
                {"event": "engine_ready"},
                {"event": "engine_ready", "timestamp": 1000.0},
            ],
        )
        for events in cases:
            with self.subTest(events=events):
                check, _ = reduce_runtime_events(
                    events, now=1010.0, freshness_seconds=30.0
                )
                self.assertFalse(check.ok)
                self.assertIn("malformed timestamp", check.detail)

    def test_runtime_event_reducer_rejects_future_engine_timestamps(self):
        cases = (
            (1010.0, 1000.0),
            ("2026-08-10T23:00:10Z", "2026-08-10T23:00:00Z"),
        )
        for event_timestamp, now in cases:
            with self.subTest(event_timestamp=event_timestamp):
                check, _ = reduce_runtime_events(
                    [{"event": "engine_ready", "timestamp": event_timestamp}],
                    now=now,
                    freshness_seconds=30.0,
                )
                self.assertFalse(check.ok)
                self.assertIn("future timestamp", check.detail)

    def test_runtime_event_reducer_fails_without_raising_for_out_of_range_timestamps(self):
        cases = (10**400, "9999-12-31T23:59:59Z", "10000-01-01T00:00:00Z")
        for event_timestamp in cases:
            with self.subTest(event_timestamp=str(event_timestamp)[:32]):
                check, _ = reduce_runtime_events(
                    [{"event": "engine_ready", "timestamp": event_timestamp}],
                    now=1000.0,
                    freshness_seconds=30.0,
                )
                self.assertFalse(check.ok)

    def test_runtime_event_reducer_fails_closed_for_missing_stale_and_malformed_engine_ready(self):
        cases = (
            ([], "missing engine_ready event"),
            ([{"event": "engine_ready", "timestamp": 900.0}], "stale age_seconds=100.000 threshold_seconds=30.000"),
            ([{"event": "engine_ready", "timestamp": "not-a-timestamp"}], "malformed timestamp on engine_ready event"),
        )

        for events, expected_detail in cases:
            with self.subTest(expected_detail=expected_detail):
                engine_check, outcome = reduce_runtime_events(
                    events,
                    now=1000.0,
                    freshness_seconds=30.0,
                )
                self.assertFalse(engine_check.ok)
                self.assertTrue(engine_check.critical)
                self.assertEqual(engine_check.detail, expected_detail)
                self.assertIsNone(outcome)

    def test_runtime_event_reducer_ignores_invalid_events_deterministically(self):
        engine_check, outcome = reduce_runtime_events(
            [None, 42, {"unknown": {"nested": "discard"}}, {"event": "pipeline_failed", "timestamp": "bad"}],
            now=1000.0,
            freshness_seconds=30.0,
        )

        self.assertEqual(engine_check.to_dict(), {
            "name": "runtime.engine_ready",
            "ok": False,
            "critical": True,
            "detail": "failed",
        })
        self.assertIsNone(outcome)

    def test_contract_import_has_no_runtime_side_effects(self):
        root = Path(__file__).resolve().parents[1]
        script = (
            "import json, sys; "
            "from drew_local_voice.doctor import reduce_runtime_events, sanitize_runtime_event; "
            "sanitize_runtime_event({'event': 'selftest'}); "
            "reduce_runtime_events([], now=1000.0, freshness_seconds=30.0); "
            "forbidden = {'tkinter', 'sounddevice', 'local_voice', 'faster_whisper', 'pyperclip', 'requests', 'httpx'}; "
            "assert not any(name == item or name.startswith(item + '.') for name in sys.modules for item in forbidden); "
            "print(json.dumps({'contract': 'pure', 'schema': 1}, sort_keys=True))"
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = str(root)
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), '{"contract": "pure", "schema": 1}')
        self.assertEqual(result.stderr, "")

    def test_runtime_event_reducer_normalizes_failed_pipeline_metadata(self):
        _, outcome = reduce_runtime_events(
            [
                {
                    "event": "pipeline_failed",
                    "timestamp": "2026-08-10T23:00:01Z",
                    "status": "FAILED",
                    "failure_category": "Audio Capture",
                    "error_class": "PortAudioError",
                    "payload": {"text": "TOP_SECRET_SENTINEL"},
                },
                {"event": "engine_ready", "timestamp": "2026-08-10T23:00:02Z"},
            ],
            now="2026-08-10T23:00:03Z",
            freshness_seconds=30.0,
        )

        self.assertEqual(
            outcome,
            {
                "event": "pipeline_failed",
                "timestamp": "2026-08-10T23:00:01Z",
                "success": False,
                "status": "failed",
                "failure_category": "audio_capture",
                "error_class": "portaudioerror",
            },
        )
        self.assertNotIn("TOP_SECRET_SENTINEL", json.dumps(outcome))

    def test_pipeline_reducer_handles_blocked_conflicts_and_lookalikes(self):
        cases = (
            (
                {
                    "event": "pipeline_stage",
                    "timestamp": 999.0,
                    "status": "blocked",
                    "success": True,
                },
                {
                    "event": "pipeline_stage",
                    "timestamp": 999.0,
                    "success": False,
                    "status": "blocked",
                    "failure_category": "blocked",
                    "error_class": "unknown",
                },
            ),
            (
                {
                    "event": "pipeline_completed",
                    "timestamp": 999.0,
                    "status": "completed",
                    "success": False,
                },
                {
                    "event": "pipeline_completed",
                    "timestamp": 999.0,
                    "success": False,
                    "status": "completed",
                    "failure_category": "unknown",
                    "error_class": "unknown",
                },
            ),
            (
                {
                    "event": "pipeline_stage",
                    "timestamp": 999.0,
                    "status": "failed",
                    "success": True,
                },
                {
                    "event": "pipeline_stage",
                    "timestamp": 999.0,
                    "success": False,
                    "status": "failed",
                    "failure_category": "unknown",
                    "error_class": "unknown",
                },
            ),
            (
                {
                    "event": "pipeline_failed",
                    "timestamp": 999.0,
                    "status": "completed",
                    "success": True,
                },
                {
                    "event": "pipeline_failed",
                    "timestamp": 999.0,
                    "success": False,
                    "status": "completed",
                    "failure_category": "unknown",
                    "error_class": "unknown",
                },
            ),
            (
                {
                    "event": "pipeline_blocked",
                    "timestamp": 999.0,
                    "status": "completed",
                    "success": True,
                },
                {
                    "event": "pipeline_blocked",
                    "timestamp": 999.0,
                    "success": False,
                    "status": "completed",
                    "failure_category": "blocked",
                    "error_class": "unknown",
                },
            ),
            (
                {
                    "event": "pipeline-failed",
                    "timestamp": 999.0,
                    "status": "failed",
                },
                None,
            ),
            (
                {
                    "event": "pipeline_failed_preview",
                    "timestamp": 999.0,
                    "status": "failed",
                },
                None,
            ),
        )

        for event, expected in cases:
            with self.subTest(event=event["event"], status=event["status"]):
                _, outcome = reduce_runtime_events(
                    [
                        {"event": "engine_ready", "timestamp": 995.0},
                        event,
                    ],
                    now=1000.0,
                    freshness_seconds=30.0,
                )
                self.assertEqual(outcome, expected)

    def test_build_report_includes_mic_and_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "config.json"
            cfg.write_text(
                '{"model_name":"tiny.en","hotkey":"Ctrl + Alt + Space","device_index":0}',
                encoding="utf-8",
            )
            import json

            data = json.loads(cfg.read_text(encoding="utf-8"))
            devices = [
                {"index": 0, "name": "Mic", "api": "Windows WASAPI", "label": "[0] Mic"}
            ]
            report = build_doctor_report(
                config_path=cfg,
                config_data=data,
                devices=devices,
                default_device_index=0,
                model_name="tiny.en",
                hotkey="Ctrl + Alt + Space",
                cuda_devices=(),
                runtime_events_path=Path(tmp) / "runtime-events.jsonl",
                faster_whisper_importable=True,
                selftest=True,
            )
            text = report.format_text()
            self.assertIn("microphone.devices", text)
            self.assertIn("RESULT:", text)
            names = {c.name for c in report.checks}
            self.assertIn("hotkey.label", names)
            self.assertIn("selftest.mode", names)

    def test_tail_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "log.txt"
            path.write_text("a\nb\nc\nd\n", encoding="utf-8")
            self.assertEqual(tail_text_file(path, max_lines=2), "c\nd")

    def test_parse_cli_args(self):
        d, s, c = parse_cli_args(["doctor"])
        self.assertTrue(d and c and not s)
        d, s, c = parse_cli_args(["--selftest"])
        self.assertTrue(d and s and c)
        d, s, c = parse_cli_args([])
        self.assertFalse(c)

    def test_run_doctor_with_injected_probes(self):
        stream = io.StringIO()
        code = run_doctor(
            selftest=True,
            stream=stream,
            list_devices=lambda: [
                {"index": 1, "name": "Headset", "api": "WASAPI", "label": "h"}
            ],
            choose_default=lambda devices: 1,
            probe_gpu=lambda: (
                SimpleNamespace(index=0, name="Test GPU", free_vram_mb=8000),
            ),
        )
        out = stream.getvalue()
        self.assertIn("GlitchScribe", out)
        self.assertIn("microphone", out.casefold())
        self.assertIn(code, (0, 1))


class DoctorPhase1BTests(unittest.TestCase):
    def test_runtime_reader_marker_is_idempotent_and_fail_closed(self):
        secret = "RUNTIME_MARKER_TRANSCRIPT_SECRET_SENTINEL"
        cases = (
            ({"timestamp": "malformed", "ts": 995.0}, False),
            ({"timestamp": 995.0, "ts": "malformed"}, False),
            ({"timestamp": 10**400, "ts": 995.0}, False),
            ({"timestamp": 995.0, "ts": float("inf")}, False),
            ({"timestamp": 995.0, "ts": 996.0}, False),
            ({"timestamp": 995.0, "ts": "1970-01-01T00:16:35Z"}, True),
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "runtime-events.jsonl"
            path.write_text(
                "".join(
                    json.dumps(
                        {
                            "event": "engine_ready",
                            **aliases,
                            "transcript": secret,
                        }
                    )
                    + "\n"
                    for aliases, _expected_valid in cases
                ),
                encoding="utf-8",
            )
            events = read_runtime_events(path, max_lines=20, max_line_bytes=4096)

        self.assertEqual(len(events), len(cases))
        self.assertNotIn(secret, json.dumps(events, sort_keys=True))
        for event, (_aliases, expected_valid) in zip(events, cases):
            twice = sanitize_runtime_event(event)
            self.assertEqual(twice.get("_timestamp_invalid"), event.get("_timestamp_invalid"))
            check, _outcome = reduce_runtime_events(
                [event],
                now=1000.0,
                freshness_seconds=30.0,
            )
            self.assertEqual(check.ok, expected_valid)
            if expected_valid:
                self.assertNotIn("_timestamp_invalid", event)
            else:
                self.assertIs(event.get("_timestamp_invalid"), True)
                self.assertFalse(check.ok)
                self.assertTrue(check.critical)

        for untrusted_marker in (1, "true", False, {"value": True}):
            sanitized = sanitize_runtime_event(
                {
                    "event": "engine_ready",
                    "timestamp": 995.0,
                    "_timestamp_invalid": untrusted_marker,
                }
            )
            self.assertNotIn("_timestamp_invalid", sanitized)

    def test_module_entrypoint_routes_only_command_position_bare_aliases(self):
        import drew_local_voice.__main__ as entrypoint

        app_calls = []
        fake_app = SimpleNamespace(main=lambda argv: app_calls.append(list(argv)) or 23)
        ordinary_cases = (["--model", "doctor"], ["--theme", "selftest"])
        with patch.dict(sys.modules, {"local_voice": fake_app}):
            for argv in ordinary_cases:
                with self.subTest(argv=argv):
                    self.assertFalse(entrypoint._doctor_requested(argv))
                    self.assertEqual(entrypoint.main(argv), 23)
        self.assertEqual(app_calls, [list(case) for case in ordinary_cases])
        self.assertEqual(parse_cli_args(["--model", "doctor"]), (False, False, False))
        self.assertEqual(parse_cli_args(["--theme", "selftest"]), (False, False, False))
        self.assertEqual(parse_cli_args(["--model", "tiny", "--doctor"]), (True, False, True))
        self.assertTrue(entrypoint._doctor_requested(["doctor"]))
        self.assertTrue(entrypoint._doctor_requested(["selftest"]))
        self.assertTrue(entrypoint._doctor_requested(["--model", "tiny", "--doctor"]))
        self.assertTrue(entrypoint._doctor_requested(["--selftest"]))

    def test_doctor_cli_aliases_formats_help_and_argument_errors(self):
        cases = (
            (["doctor"], False, "text"),
            (["doctor", "--selftest", "--format", "json"], True, "json"),
            (["selftest"], True, "text"),
            (["--doctor", "--format", "json"], False, "json"),
            (["--selftest"], True, "text"),
        )
        for argv, expected_selftest, expected_format in cases:
            calls = []
            with self.subTest(argv=argv):
                code = doctor_cli_main(
                    argv,
                    runner=lambda **kwargs: calls.append(kwargs) or 7,
                )
                self.assertEqual(code, 7)
                self.assertEqual(
                    calls,
                    [{"selftest": expected_selftest, "output_format": expected_format}],
                )

        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(doctor_cli_main(["doctor", "--help"]), 0)
        self.assertIn("--format", stdout.getvalue())

        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(doctor_cli_main(["doctor", "--format", "yaml"]), 2)
        self.assertIn("invalid choice", stderr.getvalue())

    def test_runtime_reader_preserves_exact_tail_boundary_and_drops_partial_line(self):
        max_lines = 2
        max_line_bytes = 128
        read_limit = max_lines * (max_line_bytes + 1)
        event_line = (
            json.dumps({"event": "engine_ready", "timestamp": 995.0}).encode("utf-8")
            + b"\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            boundary = root / "boundary.jsonl"
            boundary_tail = event_line + (b"\n" * (read_limit - len(event_line)))
            boundary.write_bytes(b"prefix\n" + boundary_tail)
            self.assertEqual(
                read_runtime_events(
                    boundary,
                    max_lines=max_lines,
                    max_line_bytes=max_line_bytes,
                ),
                [{"event": "engine_ready", "timestamp": 995.0}],
            )

            partial = root / "partial.jsonl"
            partial_head = b"partial-without-newline"
            partial_tail = b"fragment\n" + event_line
            partial_tail += b"\n" * (read_limit - len(partial_tail))
            partial.write_bytes(partial_head + partial_tail)
            self.assertEqual(
                read_runtime_events(
                    partial,
                    max_lines=max_lines,
                    max_line_bytes=max_line_bytes,
                ),
                [{"event": "engine_ready", "timestamp": 995.0}],
            )

    def test_runtime_reader_skips_deeply_nested_json_and_keeps_valid_event(self):
        nested = ("[" * 1100) + "0" + ("]" * 1100)
        valid = json.dumps({"event": "engine_ready", "timestamp": 995.0})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested.jsonl"
            path.write_text(nested + "\n" + valid + "\n", encoding="utf-8")
            events = read_runtime_events(path, max_lines=10, max_line_bytes=4096)
        self.assertEqual(events, [{"event": "engine_ready", "timestamp": 995.0}])

    def test_input_inventory_normalization_and_default_resolution(self):
        raw_devices = [
            {
                "name": "Speaker",
                "hostapi": 0,
                "max_input_channels": 0,
                "default_samplerate": 48000.0,
            },
            {
                "name": "Primary Mic",
                "hostapi": 0,
                "max_input_channels": 2,
                "default_samplerate": 48000.0,
            },
            {
                "name": "Fallback Mic",
                "hostapi": 1,
                "max_input_channels": 1,
                "default_samplerate": 44100.0,
            },
        ]
        devices = enumerate_input_devices(
            query_devices=lambda: raw_devices,
            query_hostapis=lambda: [{"name": "Windows WASAPI"}, {"name": "MME"}],
        )
        self.assertEqual(
            devices,
            [
                {
                    "index": 1,
                    "name": "Primary Mic",
                    "host_api": "Windows WASAPI",
                    "api": "Windows WASAPI",
                    "max_input_channels": 2,
                    "channels": 2,
                    "default_sample_rate": 48000.0,
                    "sample_rate": 48000.0,
                    "rate": 48000,
                    "label": "[1] Primary Mic — Windows WASAPI",
                },
                {
                    "index": 2,
                    "name": "Fallback Mic",
                    "host_api": "MME",
                    "api": "MME",
                    "max_input_channels": 1,
                    "channels": 1,
                    "default_sample_rate": 44100.0,
                    "sample_rate": 44100.0,
                    "rate": 44100,
                    "label": "[2] Fallback Mic — MME",
                },
            ],
        )
        self.assertEqual(choose_default_input_device(devices, (1, 9)), 1)
        self.assertEqual(choose_default_input_device(devices, (-1, 9)), 1)
        self.assertIsNone(choose_default_input_device([], 1))
        self.assertEqual(choose_default_input_device(devices, True), 1)

    def test_gpu_inventory_uses_exact_read_only_command_and_fails_closed(self):
        calls = []

        def runner(command, **kwargs):
            calls.append((command, kwargs))
            return SimpleNamespace(returncode=0, stdout="0, RTX 2070 SUPER, 6144\n")

        devices = probe_gpu_inventory(runner=runner)
        self.assertEqual(len(devices), 1)
        self.assertEqual(
            (devices[0].index, devices[0].name, devices[0].free_vram_mb),
            (0, "RTX 2070 SUPER", 6144),
        )
        self.assertEqual(
            calls[0][0],
            [
                "nvidia-smi",
                "--query-gpu=index,name,memory.free",
                "--format=csv,noheader,nounits",
            ],
        )
        self.assertNotIn("shell", calls[0][1])
        self.assertEqual(
            probe_gpu_inventory(
                runner=lambda *args, **kwargs: SimpleNamespace(returncode=1, stdout="secret")
            ),
            (),
        )
        self.assertEqual(
            probe_gpu_inventory(
                runner=lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="malformed")
            ),
            (),
        )

        def raising_runner(*args, **kwargs):
            raise OSError("sensitive path")

        self.assertEqual(probe_gpu_inventory(runner=raising_runner), ())

    def test_runtime_jsonl_reader_and_report_are_bounded_and_private(self):
        secret = "TRANSCRIPT_PROMPT_CLIPBOARD_API_SECRET_SENTINEL"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            events_path = root / "runtime-events.jsonl"
            lines = ["not-json", "[]"]
            lines.extend(json.dumps({"event": "pipeline_completed", "timestamp": 900.0}) for _ in range(220))
            lines.extend(
                [
                    json.dumps(
                        {
                            "event": "engine_ready",
                            "timestamp": 1000.0,
                            "transcript": secret,
                            "prompt": secret,
                            "clipboard": secret,
                            "api_key": secret,
                        }
                    ),
                    json.dumps(
                        {
                            "event": "pipeline_failed",
                            "timestamp": 1005.0,
                            "status": "failed",
                            "failure_category": "insertion",
                            "error_class": "InsertionError",
                            "text": secret,
                        }
                    ),
                ]
            )
            events_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

            events = read_runtime_events(events_path, max_lines=200, max_line_bytes=4096)
            self.assertLessEqual(len(events), 200)
            self.assertNotIn(secret, json.dumps(events, sort_keys=True))

            report = build_doctor_report(
                config_path=root / "missing-config.json",
                config_data=None,
                devices=[{"index": 0, "name": "Mic", "api": "WASAPI"}],
                default_device_index=0,
                model_name="tiny.en",
                hotkey="Ctrl + Alt + Space",
                cuda_devices=(),
                runtime_events_path=events_path,
                runtime_now=1010.0,
                faster_whisper_importable=True,
                selftest=False,
            )
        names = {check.name for check in report.checks}
        self.assertIn("runtime.engine_ready", names)
        self.assertIn("runtime.pipeline", names)
        self.assertNotIn(secret, report.format_text())
        self.assertNotIn(secret, report.format_json())

    def test_broken_faster_whisper_import_becomes_bounded_failed_check(self):
        secret = "BROKEN_OPTIONAL_IMPORT_SECRET_SENTINEL"
        original_import = __import__

        def guarded_import(name, *args, **kwargs):
            if name == "faster_whisper":
                raise OSError(secret)
            return original_import(name, *args, **kwargs)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stream = io.StringIO()
            with patch("builtins.__import__", side_effect=guarded_import):
                code = run_doctor(
                    output_format="json",
                    stream=stream,
                    config_path=root / "config.json",
                    runtime_events_path=root / "events.jsonl",
                    list_devices=lambda: [
                        {
                            "index": 0,
                            "name": "Mic",
                            "api": "WASAPI",
                            "channels": 1,
                        }
                    ],
                    choose_default=lambda devices: 0,
                    probe_gpu=lambda: (),
                )
        payload = json.loads(stream.getvalue())
        checks = {check["name"]: check for check in payload["checks"]}
        self.assertEqual(code, 1)
        self.assertFalse(checks["model.faster_whisper"]["ok"])
        self.assertNotIn(secret, stream.getvalue())

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            text_stream = io.StringIO()
            with patch("builtins.__import__", side_effect=guarded_import):
                text_code = run_doctor(
                    output_format="text",
                    stream=text_stream,
                    config_path=root / "config.json",
                    runtime_events_path=root / "events.jsonl",
                    list_devices=lambda: [
                        {"index": 0, "name": "Mic", "api": "WASAPI", "channels": 1}
                    ],
                    choose_default=lambda devices: 0,
                    probe_gpu=lambda: (),
                )
        self.assertEqual(text_code, 1)
        self.assertNotIn(secret, text_stream.getvalue())

    def test_existing_unusable_runtime_logs_fail_critical_engine_check(self):
        secret = "UNUSABLE_RUNTIME_SECRET_SENTINEL"
        nested = ("[" * 1100) + "0" + ("]" * 1100)
        cases = {
            "malformed": secret,
            "nonobject": json.dumps([secret]),
            "oversized": secret + ("X" * 9000),
            "recursive": nested,
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, content in cases.items():
                with self.subTest(name=name):
                    events_path = root / f"{name}.jsonl"
                    events_path.write_text(content + "\n", encoding="utf-8")
                    report = build_doctor_report(
                        config_path=root / "missing-config.json",
                        config_data=None,
                        devices=[{"index": 0, "name": "Mic", "api": "WASAPI"}],
                        default_device_index=0,
                        model_name="tiny.en",
                        hotkey="Ctrl + Alt + Space",
                        cuda_devices=(),
                        runtime_events_path=events_path,
                        runtime_now=1000.0,
                        faster_whisper_importable=True,
                        selftest=False,
                    )
                    engine = next(
                        check
                        for check in report.checks
                        if check.name == "runtime.engine_ready"
                    )
                    self.assertFalse(engine.ok)
                    self.assertTrue(engine.critical)
                    self.assertEqual(engine.detail, "unusable runtime event log")
                    self.assertEqual(report.exit_code(), 1)
                    self.assertNotIn(secret, report.format_text())
                    self.assertNotIn(secret, report.format_json())

                    run_stream = io.StringIO()
                    run_code = run_doctor(
                        output_format="json",
                        stream=run_stream,
                        config_path=root / "missing-config.json",
                        runtime_events_path=events_path,
                        runtime_now=1000.0,
                        list_devices=lambda: [
                            {"index": 0, "name": "Mic", "api": "WASAPI", "channels": 1}
                        ],
                        choose_default=lambda devices: 0,
                        probe_gpu=lambda: (),
                        faster_whisper_importable=True,
                    )
                    run_payload = json.loads(run_stream.getvalue())
                    run_engine = next(
                        check
                        for check in run_payload["checks"]
                        if check["name"] == "runtime.engine_ready"
                    )
                    self.assertEqual(run_code, 1)
                    self.assertFalse(run_engine["ok"])
                    self.assertTrue(run_engine["critical"])
                    self.assertNotIn(secret, run_stream.getvalue())

    def test_run_doctor_text_and_json_are_consistent_and_injected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            common = {
                "config_path": root / "config.json",
                "runtime_events_path": root / "runtime-events.jsonl",
                "list_devices": lambda: [
                    {"index": 0, "name": "Mic", "api": "WASAPI", "channels": 1}
                ],
                "choose_default": lambda devices: 0,
                "probe_gpu": lambda: (),
                "faster_whisper_importable": True,
            }
            text_stream = io.StringIO()
            text_code = run_doctor(stream=text_stream, output_format="text", **common)
            json_stream = io.StringIO()
            json_code = run_doctor(stream=json_stream, output_format="json", **common)

        self.assertIn("GlitchScribe doctor", text_stream.getvalue())
        payload = json.loads(json_stream.getvalue())
        self.assertEqual(json_stream.getvalue().count("\n"), 1)
        self.assertEqual(payload["schema_version"], 1)
        self.assertNotIn("GlitchScribe doctor", json_stream.getvalue())
        self.assertEqual(text_code, json_code)
        self.assertEqual(json_code, payload["exit_code"])

    def test_module_doctor_help_and_invalid_args_do_not_import_runtime_modules(self):
        root = Path(__file__).resolve().parents[1]
        forbidden = {
            "local_voice",
            "tkinter",
            "sounddevice",
            "faster_whisper",
            "pyperclip",
            "requests",
            "httpx",
        }
        with tempfile.TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            (temp_root / "local_voice.py").write_text(
                "raise RuntimeError('POISON_LOCAL_VOICE_IMPORTED')\n",
                encoding="utf-8",
            )
            (temp_root / "sitecustomize.py").write_text(
                "import atexit, json, os, sys\n"
                "from pathlib import Path\n"
                "def _snapshot():\n"
                "    Path(os.environ['DOCTOR_MODULE_SNAPSHOT']).write_text(json.dumps(sorted(sys.modules)), encoding='utf-8')\n"
                "atexit.register(_snapshot)\n",
                encoding="utf-8",
            )
            for index, (args, expected_code) in enumerate(
                ((["doctor", "--help"], 0), (["doctor", "--format", "yaml"], 2))
            ):
                snapshot = temp_root / f"modules-{index}.json"
                env = dict(os.environ)
                env["PYTHONPATH"] = os.pathsep.join((str(temp_root), str(root)))
                env["DOCTOR_MODULE_SNAPSHOT"] = str(snapshot)
                result = subprocess.run(
                    [sys.executable, "-m", "drew_local_voice", *args],
                    cwd=temp_root,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, expected_code, result.stderr)
                self.assertNotIn("POISON_LOCAL_VOICE_IMPORTED", result.stderr)
                loaded = set(json.loads(snapshot.read_text(encoding="utf-8")))
                self.assertFalse(
                    any(
                        name == item or name.startswith(item + ".")
                        for name in loaded
                        for item in forbidden
                    ),
                    sorted(loaded & forbidden),
                )


if __name__ == "__main__":
    unittest.main()
