from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable

from .settings import SettingKind, SettingSpec, SettingsRegistry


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
    ) -> None:
        self.parent = parent
        self.registry = registry
        self.values = dict(values)
        self.on_save = on_save
        self.variables: dict[str, tk.Variable] = {}
        self.window = tk.Toplevel(parent)
        self.window.title(title)
        self.window.geometry("920x720")
        self.window.minsize(760, 560)
        self.window.configure(bg="#080b14")
        self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self._build()

    def _build(self) -> None:
        heading = ttk.Frame(self.window, padding=(18, 14))
        heading.pack(fill="x")
        ttk.Label(
            heading,
            text="ADVANCED SETTINGS",
            font=("Segoe UI Semibold", 16),
        ).pack(side="left")
        ttk.Label(
            heading,
            text=f"{len(self.registry.to_schema())} editable options • generated from the public settings schema",
        ).pack(side="right")

        notebook = ttk.Notebook(self.window)
        notebook.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        specs_by_section: dict[str, list[SettingSpec]] = {}
        for row in self.registry.to_schema():
            spec = self.registry.get(row["key"])
            specs_by_section.setdefault(spec.section, []).append(spec)

        for section, specs in specs_by_section.items():
            canvas = tk.Canvas(
                notebook,
                bg="#111827",
                highlightthickness=0,
                borderwidth=0,
            )
            scrollbar = ttk.Scrollbar(canvas, orient="vertical", command=canvas.yview)
            frame = ttk.Frame(canvas, padding=16)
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
            notebook.add(canvas, text=section)
            scrollbar.pack(side="right", fill="y")
            for index, spec in enumerate(specs):
                self._add_setting(frame, spec, index)

        buttons = ttk.Frame(self.window, padding=(16, 0, 16, 14))
        buttons.pack(fill="x")
        ttk.Button(buttons, text="RESET ALL TO DEFAULTS", command=self.reset_defaults).pack(
            side="left"
        )
        ttk.Button(buttons, text="CLOSE", command=self.close).pack(
            side="right", padx=(8, 0)
        )
        ttk.Button(buttons, text="SAVE SETTINGS", command=self.save).pack(side="right")

    def _add_setting(self, parent: ttk.Frame, spec: SettingSpec, row: int) -> None:
        container = ttk.Frame(parent, padding=(0, 7))
        container.grid(row=row, column=0, sticky="ew")
        parent.columnconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)
        value = self.values.get(spec.key, spec.default)
        label = spec.label + ("  •  ADVANCED" if spec.advanced else "")
        ttk.Label(container, text=label, font=("Segoe UI Semibold", 10)).grid(
            row=0, column=0, sticky="w"
        )
        if spec.description:
            ttk.Label(
                container,
                text=spec.description,
                wraplength=520,
                foreground="#94a3b8",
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
            foreground="#67e8f9",
        ).grid(row=2, column=0, sticky="w", pady=(3, 0))

        if spec.kind is SettingKind.BOOLEAN:
            variable: tk.Variable = tk.BooleanVar(value=bool(value))
            control = ttk.Checkbutton(container, variable=variable)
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

    def show(self) -> None:
        self.window.deiconify()
        self.window.lift()
        self.window.focus_force()

    def close(self) -> None:
        self.window.destroy()
