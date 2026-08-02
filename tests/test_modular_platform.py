from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

from drew_local_voice.commands import CommandDefinition, CommandRegistry
from drew_local_voice.plugins import ExtensionRegistry, PluginManager
from drew_local_voice.profiles import DictationProfile, ProfileRegistry, built_in_profiles
from drew_local_voice.performance import (
    PerformancePresetRegistry,
    built_in_performance_presets,
)
from drew_local_voice.models import (
    configured_model_choices,
    estimated_model_vram_mb,
    validate_model_identifier,
)
from drew_local_voice.settings import (
    EffectRecipe,
    SettingKind,
    SettingSpec,
    SettingsRegistry,
    built_in_settings,
    built_in_effect_recipes,
)
from drew_local_voice.settings_ui import (
    SECTION_ORDER,
    SchemaSettingsDialog,
    wheel_scroll_units,
)
from drew_local_voice.theme import build_palette


class ModularPlatformTests(unittest.TestCase):
    def test_effect_recipes_stage_coordinated_settings_for_named_goals(self):
        settings = SettingsRegistry(built_in_settings())
        recipes = {recipe.key: recipe for recipe in built_in_effect_recipes()}

        self.assertIn("protect_every_final_word", recipes)
        self.assertIn("fast_bubble_preview", recipes)
        self.assertIn("terminal_safe_dictation", recipes)
        self.assertIn("bubble_near_cursor", recipes)
        for recipe in recipes.values():
            self.assertIsInstance(recipe, EffectRecipe)
            self.assertTrue(recipe.outcome)
            self.assertGreaterEqual(len(recipe.changes), 2)
            for key, value in recipe.changes:
                self.assertEqual(settings.validate(key, value), value)

    def test_interface_settings_are_immediately_reachable(self):
        self.assertEqual(SECTION_ORDER[:2], ("General", "Interface"))

    def test_mouse_wheel_and_trackpad_deltas_produce_vertical_scroll_units(self):
        self.assertEqual(wheel_scroll_units(120), -1)
        self.assertEqual(wheel_scroll_units(-120), 1)
        self.assertEqual(wheel_scroll_units(240), -2)
        self.assertEqual(wheel_scroll_units(1), -1)
        self.assertEqual(wheel_scroll_units(0), 0)

    def test_settings_dialog_routes_wheel_page_and_edge_navigation_to_selected_tab(self):
        dialog = SchemaSettingsDialog.__new__(SchemaSettingsDialog)
        canvas = Mock()
        dialog.notebook = SimpleNamespace(select=lambda: "selected-tab")
        dialog.canvases = {"selected-tab": canvas}

        self.assertEqual(
            dialog._on_mousewheel(SimpleNamespace(delta=-120)),
            "break",
        )
        dialog._on_button_scroll(SimpleNamespace(), -1)
        dialog._scroll_pages(SimpleNamespace(), 1)
        dialog._scroll_edge(SimpleNamespace(), 1.0)

        self.assertEqual(
            canvas.yview_scroll.call_args_list,
            [
                call(1, "units"),
                call(-1, "units"),
                call(1, "pages"),
            ],
        )
        canvas.yview_moveto.assert_called_once_with(1.0)

    def test_theme_palettes_support_dark_light_system_resolution_and_accents(self):
        dark = build_palette("dark", "violet")
        light = build_palette("light", "violet")
        system_dark = build_palette("system", "cyan", system_uses_light=False)
        cyan_dark = build_palette("dark", "cyan")

        self.assertNotEqual(dark.window, light.window)
        self.assertNotEqual(dark.text, light.text)
        self.assertEqual(system_dark.mode, "dark")
        self.assertEqual(system_dark.accent, cyan_dark.accent)
        self.assertNotEqual(dark.accent, cyan_dark.accent)
    def test_custom_model_catalog_accepts_ids_and_local_paths_without_duplicates(self):
        choices = configured_model_choices(
            "Systran/faster-whisper-large-v3, base.en, C:/models/my-ct2"
        )

        self.assertIn("Systran/faster-whisper-large-v3", choices)
        self.assertIn("C:/models/my-ct2", choices)
        self.assertEqual(choices.count("base.en"), 1)
        self.assertEqual(
            validate_model_identifier("  distil-whisper/distil-large-v3.5-ct2  "),
            "distil-whisper/distil-large-v3.5-ct2",
        )
        with self.assertRaises(ValueError):
            validate_model_identifier("bad\nmodel")

    def test_model_vram_estimate_is_conservative_for_unrecognized_large_models(self):
        self.assertGreaterEqual(
            estimated_model_vram_mb("org/custom-large-v3-ct2"),
            estimated_model_vram_mb("small.en"),
        )

    def test_built_in_schema_exposes_a_large_runtime_tuning_surface(self):
        settings = {spec.key: spec for spec in built_in_settings()}

        self.assertGreaterEqual(len(settings), 60)
        for key in (
            "performance.preset",
            "streaming.minimum_new_audio_seconds",
            "streaming.timestamp_tolerance_seconds",
            "endpoint.minimum_speech_seconds",
            "finalization.decoding_mode",
            "audio.callback_block_ms",
        ):
            self.assertIn(key, settings)

    def test_every_built_in_setting_has_explanation_and_practical_guidance(self):
        settings = built_in_settings()

        missing_descriptions = [spec.key for spec in settings if not spec.description.strip()]
        missing_guidance = [spec.key for spec in settings if not spec.guidance.strip()]

        self.assertEqual(missing_descriptions, [])
        self.assertEqual(missing_guidance, [])
        self.assertIn("final word", {
            spec.key: spec.guidance.casefold() for spec in settings
        }["endpoint.silence_seconds"])

    def test_settings_schema_includes_custom_models_and_caret_preview_controls(self):
        settings = {spec.key: spec for spec in built_in_settings()}

        self.assertIn("recognition.additional_models", settings)
        self.assertIn("ui.overlay_width", settings)
        self.assertIn("ui.overlay_height", settings)
        self.assertIn("ui.theme", settings)
        self.assertIn("ui.accent_color", settings)
        self.assertIn("ui.streaming_bubble", settings)
        self.assertIn("ui.bubble_width", settings)
        self.assertIn("ui.bubble_opacity", settings)
        self.assertIn("ui.preview_near_caret", settings)
        self.assertIn("ui.preview_offset_pixels", settings)
        self.assertIn("does not chase", settings["ui.preview_near_caret"].guidance)

    def test_performance_presets_expose_safe_and_experimental_latency_profiles(self):
        registry = PerformancePresetRegistry(built_in_performance_presets())

        reliable = registry.get("reliable_stream")
        turbo = registry.get("experimental_turbo")

        self.assertFalse(reliable.settings["finalization.allow_quiet_tail_reuse"])
        self.assertGreaterEqual(
            reliable.settings["endpoint.capture_tail_grace_seconds"],
            0.25,
        )
        self.assertTrue(turbo.experimental)
        self.assertTrue(turbo.settings["finalization.allow_quiet_tail_reuse"])
        self.assertLess(
            turbo.settings["streaming.interval_seconds"],
            reliable.settings["streaming.interval_seconds"],
        )

    def test_settings_registry_validates_and_serializes_public_schema(self):
        registry = SettingsRegistry()
        registry.register(
            SettingSpec(
                key="typing.smart_continuation",
                label="Smart continuation",
                section="Typing",
                kind=SettingKind.BOOLEAN,
                default=True,
            )
        )
        registry.register(
            SettingSpec(
                key="endpoint.silence_seconds",
                label="Silence timeout",
                section="Endpointing",
                kind=SettingKind.NUMBER,
                default=2.0,
                minimum=0.5,
                maximum=10.0,
            )
        )

        self.assertIs(registry.validate("typing.smart_continuation", False), False)
        self.assertEqual(registry.validate("endpoint.silence_seconds", 1.25), 1.25)
        with self.assertRaises(ValueError):
            registry.validate("endpoint.silence_seconds", 0.1)
        schema = registry.to_schema()
        self.assertEqual(schema[0]["key"], "typing.smart_continuation")
        self.assertEqual(schema[1]["minimum"], 0.5)

    def test_profile_registry_resolves_explicit_and_application_profiles(self):
        registry = ProfileRegistry(built_in_profiles())
        registry.register(
            DictationProfile(
                id="powershell",
                label="PowerShell",
                mode="terminal",
                executable_patterns=("pwsh.exe", "powershell.exe"),
                overrides={"typing.automatic_punctuation": False},
            )
        )

        self.assertEqual(registry.resolve(explicit_id="code").id, "code")
        self.assertEqual(registry.resolve(executable="pwsh.exe").id, "powershell")
        self.assertEqual(registry.resolve(executable="unknown.exe").id, "general")

    def test_command_registry_supports_literal_key_and_custom_actions(self):
        registry = CommandRegistry()
        registry.register_replacement("slash", "/", source="core")
        registry.register_command(
            CommandDefinition(
                phrase="press escape",
                action="key",
                value="escape",
                source="core",
            )
        )

        self.assertEqual(registry.replacements()["slash"], "/")
        self.assertEqual(registry.command_for("Press Escape.").value, "escape")
        self.assertIsNone(registry.command_for("please press escape later"))

    def test_local_plugin_registers_extensions_and_failure_is_isolated(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "good.py").write_text(
                "def register(registry):\n"
                "    registry.register_spoken_replacement('home path', '~/')\n"
                "    registry.register_profile(id='shell-x', label='Shell X', mode='terminal')\n",
                encoding="utf-8",
            )
            (root / "broken.py").write_text(
                "def register(registry):\n    raise RuntimeError('boom')\n",
                encoding="utf-8",
            )
            extensions = ExtensionRegistry()
            report = PluginManager(extensions).load_directory(root)

        self.assertEqual(extensions.commands.replacements()["home path"], "~/")
        self.assertEqual(extensions.profiles.get("shell-x").mode, "terminal")
        self.assertEqual(report.loaded, ("good",))
        self.assertEqual(report.failed[0].plugin, "broken")
        self.assertEqual(report.failed[0].error_type, "RuntimeError")


if __name__ == "__main__":
    unittest.main()
