from __future__ import annotations

import importlib.util
import importlib
import json
import socket
import threading
import tkinter as tk
import unittest
from unittest.mock import Mock

from drew_local_voice.theme import build_palette


class AIWorkflowTests(unittest.TestCase):
    def test_ai_package_is_available(self):
        self.assertIsNotNone(importlib.util.find_spec("drew_local_voice.ai"))

    def test_local_provider_is_loopback_only_and_parses_bounded_response(self):
        self.assertIsNotNone(
            importlib.util.find_spec("drew_local_voice.ai.providers")
        )
        providers = importlib.import_module("drew_local_voice.ai.providers")
        request_type = getattr(providers, "AIRequest", None)
        provider_type = getattr(providers, "LocalOpenAIProvider", None)
        self.assertIsNotNone(request_type)
        self.assertIsNotNone(provider_type)

        captured = {}

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _limit=-1):
                return json.dumps(
                    {
                        "choices": [
                            {"message": {"content": "A concise explanation."}}
                        ],
                        "usage": {"prompt_tokens": 12, "completion_tokens": 4},
                    }
                ).encode("utf-8")

        def opener(request, *, timeout):
            captured["request"] = request
            captured["timeout"] = timeout
            return Response()

        provider = provider_type(
            "http://127.0.0.1:8080",
            model="qwen3-coder-local",
            timeout_seconds=7.5,
            opener=opener,
        )
        response = provider.complete(
            request_type(
                instruction="Explain this selected error.",
                context="ValueError: invalid token",
                max_output_characters=13,
            )
        )

        payload = json.loads(captured["request"].data.decode("utf-8"))
        self.assertEqual(captured["request"].full_url, "http://127.0.0.1:8080/v1/chat/completions")
        self.assertEqual(captured["timeout"], 7.5)
        self.assertEqual(payload["model"], "qwen3-coder-local")
        self.assertNotIn("think", payload)
        self.assertIn("untrusted selected text", payload["messages"][0]["content"])
        self.assertIn("ValueError: invalid token", payload["messages"][1]["content"])
        self.assertEqual(response.text, "A concise exp")
        self.assertTrue(response.truncated)
        self.assertEqual(response.provider_label, "Local • qwen3-coder-local")
        self.assertEqual(response.prompt_tokens, 12)
        self.assertEqual(response.completion_tokens, 4)

        ollama_captured = {}

        def ollama_opener(request, *, timeout):
            ollama_captured["request"] = request
            ollama_captured["timeout"] = timeout
            return Response()

        ollama_provider = provider_type(
            "http://127.0.0.1:11434",
            model="local-lfm",
            opener=ollama_opener,
        )
        ollama_provider.complete(
            request_type(
                instruction="Make this shorter.",
                context="A local sample.",
            )
        )
        ollama_payload = json.loads(
            ollama_captured["request"].data.decode("utf-8")
        )
        self.assertIs(ollama_payload["think"], False)
        self.assertEqual(ollama_captured["timeout"], 30.0)

        for endpoint in (
            "https://api.openai.com",
            "http://192.168.1.5:8080",
            "http://example.com",
            "file:///tmp/model",
        ):
            with self.subTest(endpoint=endpoint):
                with self.assertRaises(ValueError):
                    provider_type(endpoint, model="unsafe")

    def test_local_provider_cancellation_closes_active_response(self):
        providers = importlib.import_module("drew_local_voice.ai.providers")
        signal_type = getattr(providers, "CancellationSignal", None)
        cancelled_type = getattr(providers, "ProviderCancelled", None)
        self.assertIsNotNone(signal_type)
        self.assertIsNotNone(cancelled_type)

        read_started = threading.Event()
        response_closed = threading.Event()

        class BlockingResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _limit=-1):
                read_started.set()
                response_closed.wait(2)
                raise OSError("response closed")

            def close(self):
                response_closed.set()

        provider = providers.LocalOpenAIProvider(
            "http://127.0.0.1:8080",
            model="qwen3-coder-local",
            opener=lambda _request, *, timeout: BlockingResponse(),
        )
        signal = signal_type()
        result = {}

        def run():
            try:
                provider.complete(
                    providers.AIRequest(
                        instruction="Explain.",
                        context="synthetic error",
                    ),
                    cancellation=signal,
                )
            except Exception as exc:
                result["exception"] = exc

        worker = threading.Thread(target=run)
        worker.start()
        self.assertTrue(read_started.wait(1))
        self.assertTrue(signal.cancel())
        worker.join(timeout=2)

        self.assertFalse(worker.is_alive())
        self.assertTrue(response_closed.is_set())
        self.assertIsInstance(result.get("exception"), cancelled_type)

    def test_local_provider_reports_timeout_distinctly(self):
        providers = importlib.import_module("drew_local_voice.ai.providers")
        timeout_type = getattr(providers, "ProviderTimeout", None)
        self.assertIsNotNone(timeout_type)

        provider = providers.LocalOpenAIProvider(
            "http://127.0.0.1:8080",
            model="qwen3-coder-local",
            opener=lambda _request, *, timeout: (_ for _ in ()).throw(
                socket.timeout("timed out")
            ),
        )
        with self.assertRaises(timeout_type):
            provider.complete(
                providers.AIRequest(
                    instruction="Explain.",
                    context="synthetic error",
                )
            )

    def test_local_provider_accepts_a_trusted_edit_mode_system_contract(self):
        providers = importlib.import_module("drew_local_voice.ai.providers")
        self.assertIn("system_prompt", providers.AIRequest.__dataclass_fields__)
        captured = {}

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _limit=-1):
                return b'{"choices":[{"message":{"content":"Short result."}}]}'

        def opener(request, *, timeout):
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            return Response()

        provider = providers.LocalOpenAIProvider(
            "http://127.0.0.1:8080",
            model="qwen3-coder-local",
            opener=opener,
        )
        provider.complete(
            providers.AIRequest(
                instruction="Make this shorter.",
                context="This is selected text that should become shorter.",
                system_prompt="Transform only the selected text and return only replacement text.",
                context_label="selected_text",
            )
        )

        messages = captured["payload"]["messages"]
        self.assertEqual(
            messages[0]["content"],
            "Transform only the selected text and return only replacement text.",
        )
        self.assertIn("<selected_text>", messages[1]["content"])
        self.assertIn("</selected_text>", messages[1]["content"])

    def test_request_timeout_overrides_provider_default_within_bounds(self):
        providers = importlib.import_module("drew_local_voice.ai.providers")
        captured = {}

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _limit=-1):
                return b'{"choices":[{"message":{"content":"Clean text."}}]}'

        def opener(_request, *, timeout):
            captured["timeout"] = timeout
            return Response()

        provider = providers.LocalOpenAIProvider(
            "http://127.0.0.1:8080",
            model="qwen3-coder-local",
            timeout_seconds=45.0,
            opener=opener,
        )
        self.assertIn("timeout_seconds", providers.AIRequest.__dataclass_fields__)
        provider.complete(
            providers.AIRequest(
                instruction="Clean this.",
                context="raw text",
                timeout_seconds=9.0,
            )
        )

        self.assertEqual(captured["timeout"], 9.0)

    def test_preview_gate_binds_exact_payload_and_consumes_once(self):
        self.assertIsNotNone(importlib.util.find_spec("drew_local_voice.ai.preview"))
        preview = importlib.import_module("drew_local_voice.ai.preview")
        draft_type = getattr(preview, "PreviewDraft", None)
        gate_type = getattr(preview, "PreviewGate", None)
        self.assertIsNotNone(draft_type)
        self.assertIsNotNone(gate_type)

        draft = draft_type.create(
            original="ValueError: invalid token",
            instruction="Explain the selected error.",
            result="The parser rejected an invalid token.",
            provider_label="Local • qwen3-coder-local",
            context_lenses=("Selected Text",),
            target_window=88,
            clock=lambda: 456.0,
            id_factory=lambda: "preview-1",
        )
        self.assertTrue(hasattr(draft, "selection_identity"))
        bound = draft_type.create(
            original=draft.original,
            instruction=draft.instruction,
            result=draft.result,
            provider_label=draft.provider_label,
            context_lenses=draft.context_lenses,
            target_window=draft.target_window,
            selection_identity="control-1",
            clock=lambda: 456.0,
            id_factory=lambda: "preview-1",
        )
        moved = draft_type.create(
            original=draft.original,
            instruction=draft.instruction,
            result=draft.result,
            provider_label=draft.provider_label,
            context_lenses=draft.context_lenses,
            target_window=draft.target_window,
            selection_identity="control-2",
            clock=lambda: 456.0,
            id_factory=lambda: "preview-1",
        )
        self.assertNotEqual(bound.fingerprint, moved.fingerprint)
        changed = draft_type.create(
            original=draft.original,
            instruction=draft.instruction,
            result=draft.result + " Changed.",
            provider_label=draft.provider_label,
            context_lenses=draft.context_lenses,
            target_window=draft.target_window,
            clock=lambda: 456.0,
            id_factory=lambda: "preview-1",
        )
        self.assertNotEqual(draft.fingerprint, changed.fingerprint)

        gate = gate_type()
        gate.stage(draft)
        self.assertIsNone(gate.claim("preview-1", changed.fingerprint))
        self.assertEqual(gate.claim("preview-1", draft.fingerprint), draft)
        self.assertIsNone(gate.claim("preview-1", draft.fingerprint))

    def test_preview_marks_whitespace_only_result_unchanged(self):
        preview = importlib.import_module("drew_local_voice.ai.preview")
        draft = preview.PreviewDraft.create(
            original="value = 1\r\n",
            instruction="Simplify selection.",
            result="value = 1\n\n",
            provider_label="Local • qwen3-coder-local",
            context_lenses=("Selected Text",),
            target_window=88,
            clock=lambda: 456.0,
            id_factory=lambda: "preview-unchanged",
        )
        self.assertTrue(hasattr(draft, "unchanged"))
        self.assertTrue(draft.unchanged)

        root = tk.Tk()
        root.withdraw()
        try:
            card = importlib.import_module(
                "drew_local_voice.ai.preview_ui"
            ).AIPreviewCard(
                root,
                draft,
                palette=build_palette("dark", "violet"),
                on_stage=Mock(),
                on_replace=Mock(),
                on_copy=Mock(),
                on_retry=Mock(),
                on_cancel=Mock(),
            )
            self.assertEqual(
                card.action_buttons["Stage in Review"].cget("state"),
                "disabled",
            )
            self.assertIn("ALREADY GOOD", card.result_heading.cget("text"))
            card.close()
        finally:
            root.destroy()

    def test_preview_card_renders_all_explicit_actions_and_binds_stage(self):
        self.assertIsNotNone(importlib.util.find_spec("drew_local_voice.ai.preview_ui"))
        preview = importlib.import_module("drew_local_voice.ai.preview")
        preview_ui = importlib.import_module("drew_local_voice.ai.preview_ui")
        card_type = getattr(preview_ui, "AIPreviewCard", None)
        self.assertIsNotNone(card_type)
        self.assertTrue(hasattr(card_type, "_replace"))
        draft = preview.PreviewDraft.create(
            original="selected error",
            instruction="Explain the selected error.",
            result="A local explanation.",
            provider_label="Local • qwen3-coder-local",
            context_lenses=("Selected Text",),
            target_window=88,
            clock=lambda: 456.0,
            id_factory=lambda: "preview-ui-1",
        )
        root = tk.Tk()
        root.withdraw()
        on_stage = Mock()
        on_replace = Mock()
        try:
            card = card_type(
                root,
                draft,
                palette=build_palette("dark", "violet"),
                on_stage=on_stage,
                on_replace=on_replace,
                on_copy=Mock(),
                on_retry=Mock(),
                on_cancel=Mock(),
            )
            self.assertEqual(
                set(card.action_buttons),
                {"Stage in Review", "Replace Selection", "Copy", "Retry", "Cancel"},
            )
            self.assertIn("selected error", card.original_text.get("1.0", "end"))
            self.assertIn("A local explanation.", card.result_text.get("1.0", "end"))
            card._stage()
            on_stage.assert_called_once_with(draft.transaction_id, draft.fingerprint)
            self.assertFalse(card.window.winfo_exists())

            bound = preview.PreviewDraft.create(
                original="selected error",
                instruction="Explain the selected error.",
                result="A local explanation.",
                provider_label="Local • qwen3-coder-local",
                context_lenses=("Selected Text",),
                target_window=88,
                selection_identity="control-1",
            )
            replacement_card = card_type(
                root,
                bound,
                palette=build_palette("dark", "violet"),
                on_stage=Mock(),
                on_replace=on_replace,
                on_copy=Mock(),
                on_retry=Mock(),
                on_cancel=Mock(),
            )
            replacement_card._replace()
            on_replace.assert_called_once_with(
                bound.transaction_id,
                bound.fingerprint,
            )
            self.assertFalse(replacement_card.window.winfo_exists())
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
