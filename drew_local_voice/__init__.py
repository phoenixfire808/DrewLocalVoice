"""Public package for Drew Local Voice."""

from .api import (
    CommandDefinition,
    CommandRegistry,
    DictationProfile,
    ExtensionRegistry,
    PluginManager,
    PerformancePreset,
    PerformancePresetRegistry,
    ProfileRegistry,
    SettingKind,
    SettingSpec,
    SettingsRegistry,
)

__all__ = [
    "CommandDefinition",
    "CommandRegistry",
    "DictationProfile",
    "ExtensionRegistry",
    "PluginManager",
    "PerformancePreset",
    "PerformancePresetRegistry",
    "ProfileRegistry",
    "SettingKind",
    "SettingSpec",
    "SettingsRegistry",
]

__version__ = "0.2.0"
