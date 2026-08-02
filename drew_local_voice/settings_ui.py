from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable

from .settings import SettingKind, SettingSpec, SettingsRegistry
from .theme import ThemePalette, apply_ttk_theme, build_palette


SECTION_ORDER = (
    "General",
    "Interface",
    "Performance Lab",
    "Recognition",
    "Streaming",
    "Typing",
    "Endpointing",
    "Finalization",
    "Audio",
    "Commands",
    "Privacy",
    "Plugins",
    "Compatibility",
)


def wheel_scroll_units(delta: int) -> int:
    """Translate Windows wheel/trackpad deltas into responsive vertical units."""
    if not delta:
        return 0
    direction = -1 if delta > 0 else 1
    return direction * max(1, round(abs(delta) / 120))


class SchemaSettingsDialog:
    """Scrollable, schema-generated settings editor.

    Extensions add SettingSpec objects to SettingsRegistry; this dialog renders
    them automatically without plugin-specific UI code.
    """

    def __init__(
        self,
        parent: tk.Misc,
        registry: SettingsRegistry,
        values: dict[str, Any],
        on_save: Callable[[dict[str, Any]], None],
        *,
        title: str = "Drew Local Voice — Advanced Settings",
        palette: ThemePalette | None = None,
        palette_provider: Callable[[], ThemePalette] | None = None,
    ) -> None:
        self.parent = parent
        self.registry = registry
        self.values = dict(values)
        self.on_save = on_save
        self.palette = palette or build_palette("dark", "violet")
        self.palette_provider = palette_provider
        self.variables: dict[str, tk.Variable] = {}
        self.canvases: dict[str, tk.Canvas] = {}
        self.window = tk.Toplevel(parent)
        self.window.title(title)
        self.window.geometry("920x720")
        self.window.minsize(760, 560)
        self.window.configure(bg=self.palette.window)
        self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        apply_ttk_theme(self.window, self.palette)
        self._build()

    def _build(self) -> None:
        heading = ttk.Frame(
            self.window,
            style="SettingsHeader.TFrame",
            padding=(20, 16, 20, 12),
        )
        heading.pack(fill="x")
        ttk.Label(
            heading,
            text="ADVANCED SETTINGS",
            style="Title.TLabel",
            font=("Segoe UI Semibold", 17),
        ).pack(anchor="w")
        ttk.Label(
            heading,
            text=(
                f"{len(self.registry.to_schema())} local options  •  "
                "Mouse wheel, trackpad, scrollbar, or Page Up / Page Down"
            ),
            style="Sub.TLabel",
        ).pack(anchor="w", pady=(3, 0))

        self.notebook = ttk.Notebook(self.window)
        self.notebook.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        specs_by_section: dict[str, list[SettingSpec]] = {}
        for row in self.registry.to_schema():
            spec = self.registry.get(row["key"])
            specs_by_section.setdefault(spec.section, []).append(spec)

        section_rank = {section: index for index, section in enumerate(SECTION_ORDER)}
        ordered_sections = sorted(
            specs_by_section.items(),
            key=lambda item: (section_rank.get(item[0], len(section_rank)), item[0]),
        )
        for section, specs in ordered_sections:
            page = ttk.Frame(self.notebook, style="SettingsPage.TFrame")
            canvas = tk.Canvas(
                page,
                bg=self.palette.surface,
                highlightthickness=0,
                borderwidth=0,
                takefocus=True,
            )
            scrollbar = ttk.Scrollbar(
                page,
                orient="vertical",
                command=canvas.yview,
            )
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            frame = ttk.Frame(canvas, style="SettingsPage.TFrame", padding=(12, 10))
            frame.bind(
                "<Configure>",
                lambda _event, current=canvas: current.configure(
                    scrollregion=current.bbox("all")
                ),
            )
            window_id = canvas.create_window((0, 0), window=frame, anchor="nw")
            canvas.bind(
                "<Configure>",
                lambda event, current=canvas, item=window_id: current.itemconfigure(
                    item, width=event.width
                ),
            )
            canvas.configure(yscrollcommand=scrollbar.set)
            self.notebook.add(page, text=section)
            self.canvases[str(page)] = canvas
            for index, spec in enumerate(specs):
                self._add_setting(frame, spec, index)

        self.window.bind("<MouseWheel>", self._on_mousewheel)
        self.window.bind("<Button-4>", lambda event: self._on_button_scroll(event, -1))
        self.window.bind("<Button-5>", lambda event: self._on_button_scroll(event, 1))
        self.window.bind("<Prior>", lambda event: self._scroll_pages(event, -1))
        self.window.bind("<Next>", lambda event: self._scroll_pages(event, 1))
        self.window.bind("<Control-Home>", lambda event: self._scroll_edge(event, 0.0))
        self.window.bind("<Control-End>", lambda event: self._scroll_edge(event, 1.0))

        buttons = ttk.Frame(
            self.window,
            style="SettingsHeader.TFrame",
            padding=(18, 0, 18, 16),
        )
        buttons.pack(fill="x")
        ttk.Button(
            buttons,
            text="RESET ALL TO DEFAULTS",
            style="Secondary.TButton",
            command=self.reset_defaults,
        ).pack(side="left")
        ttk.Button(
            buttons,
            text="CLOSE",
            style="Secondary.TButton",
            command=self.close,
        ).pack(
            side="right", padx=(8, 0)
        )
        ttk.Button(
            buttons,
            text="SAVE SETTINGS",
            style="Primary.TButton",
            command=self.save,
        ).pack(side="right")

    def _current_canvas(self) -> tk.Canvas | None:
        selected = self.notebook.select()
        return self.canvases.get(selected)

    def _on_mousewheel(self, event: tk.Event) -> str | None:
        canvas = self._current_canvas()
        units = wheel_scroll_units(int(getattr(event, "delta", 0)))
        if canvas is None or not units:
            return None
        canvas.yview_scroll(units, "units")
        return "break"

    def _on_button_scroll(self, _event: tk.Event, units: int) -> str | None:
        canvas = self._current_canvas()
        if canvas is None:
            return None
        canvas.yview_scroll(units, "units")
        return "break"

    def _scroll_pages(self, _event: tk.Event, pages: int) -> str | None:
        canvas = self._current_canvas()
        if canvas is None:
            return None
        canvas.yview_scroll(pages, "pages")
        return "break"

    def _scroll_edge(self, _event: tk.Event, fraction: float) -> str | None:
        canvas = self._current_canvas()
        if canvas is None:
            return None
        canvas.yview_moveto(fraction)
        return "break"

    def _add_setting(self, parent: ttk.Frame, spec: SettingSpec, row: int) -> None:
        container = ttk.Frame(
            parent,
            style="SettingCard.TFrame",
            padding=(14, 11),
        )
        container.grid(row=row, column=0, sticky="ew", pady=4)
        parent.columnconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)
        value = self.values.get(spec.key, spec.default)
        label = spec.label + ("  •  ADVANCED" if spec.advanced else "")
        ttk.Label(container, text=label, style="SettingTitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        if spec.description:
            ttk.Label(
                container,
                text=spec.description,
                wraplength=520,
                style="SettingDescription.TLabel",
            ).grid(row=1, column=0, sticky="w", pady=(2, 0))
        guidance = spec.guidance
        if spec.kind is SettingKind.NUMBER and (
            spec.minimum is not None or spec.maximum is not None
        ):
            guidance = f"{guidance}  Range: {spec.minimum:g}–{spec.maximum:g}."
        ttk.Label(
            container,
            text=f"Recommended: {guidance}",
            wraplength=540,
            style="SettingGuidance.TLabel",
        ).grid(row=2, column=0, sticky="w", pady=(3, 0))

        if spec.kind is SettingKind.BOOLEAN:
            variable: tk.Variable = tk.BooleanVar(value=bool(value))
            control = ttk.Checkbutton(
                container,
                variable=variable,
                style="Setting.TCheckbutton",
            )
        elif spec.kind is SettingKind.CHOICE:
            variable = tk.StringVar(value=str(value))
            control = ttk.Combobox(
                container,
                textvariable=variable,
                values=[str(choice) for choice in spec.choices],
                state="readonly",
                width=30,
            )
        else:
            if spec.kind is SettingKind.STRING_LIST and not isinstance(value, str):
                value = ", ".join(str(item) for item in value)
            variable = tk.StringVar(value=str(value))
            control = ttk.Entry(container, textvariable=variable, width=38)
        control.grid(row=0, column=1, rowspan=3, sticky="e", padx=(18, 0))
        self.variables[spec.key] = variable

    def _raw_value(self, spec: SettingSpec) -> Any:
        value = self.variables[spec.key].get()
        if spec.kind is SettingKind.NUMBER:
            text = str(value).strip()
            if not text:
                raise ValueError(f"{spec.label} cannot be empty")
            return float(text)
        return value

    def save(self) -> None:
        updated: dict[str, Any] = {}
        try:
            for row in self.registry.to_schema():
                spec = self.registry.get(row["key"])
                updated[spec.key] = self.registry.validate(
                    spec.key,
                    self._raw_value(spec),
                )
        except (KeyError, TypeError, ValueError) as exc:
            messagebox.showerror("Invalid setting", str(exc), parent=self.window)
            return
        try:
            self.on_save(updated)
        except (KeyError, TypeError, ValueError) as exc:
            messagebox.showerror("Settings not saved", str(exc), parent=self.window)
            return
        for key, value in updated.items():
            spec = self.registry.get(key)
            if spec.kind is SettingKind.STRING_LIST and not isinstance(value, str):
                value = ", ".join(str(item) for item in value)
            self.variables[key].set(value)
        self.values = dict(updated)
        if self.palette_provider is not None:
            self.apply_palette(self.palette_provider())
        messagebox.showinfo("Settings saved", "Advanced settings were saved locally.", parent=self.window)

    def reset_defaults(self) -> None:
        if not messagebox.askyesno(
            "Reset advanced settings",
            "Reset every advanced setting to its default value?",
            parent=self.window,
        ):
            return
        for row in self.registry.to_schema():
            spec = self.registry.get(row["key"])
            value = spec.default
            if spec.kind is SettingKind.STRING_LIST and not isinstance(value, str):
                value = ", ".join(str(item) for item in value)
            self.variables[spec.key].set(value)

    def apply_palette(self, palette: ThemePalette) -> None:
        self.palette = palette
        apply_ttk_theme(self.window, palette)
        self.window.configure(bg=palette.window)
        for canvas in self.canvases.values():
            canvas.configure(bg=palette.surface)

    def show(self) -> None:
        self.window.deiconify()
        self.window.lift()
        self.window.focus_force()

    def close(self) -> None:
        self.window.destroy()
