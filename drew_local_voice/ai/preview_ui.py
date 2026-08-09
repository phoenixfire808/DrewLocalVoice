"""Trusted-code Tk Preview Card for local AI drafts."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from drew_local_voice.theme import ThemePalette, apply_windows_titlebar_theme

from .preview import PreviewDraft


class AIPreviewCard:
    def __init__(
        self,
        parent: tk.Misc,
        draft: PreviewDraft,
        *,
        palette: ThemePalette,
        on_stage: Callable[[str, str], None],
        on_replace: Callable[[str, str], None],
        on_copy: Callable[[str, str], None],
        on_retry: Callable[[str, str], None],
        on_cancel: Callable[[str], None],
    ) -> None:
        self.parent = parent
        self.draft = draft
        self.palette = palette
        self.on_stage = on_stage
        self.on_replace = on_replace
        self.on_copy = on_copy
        self.on_retry = on_retry
        self.on_cancel = on_cancel
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title("GlitchScribe — Local AI Preview")
        self.window.geometry("860x700")
        self.window.minsize(720, 560)
        self.window.configure(bg=palette.window)
        self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW", self._cancel)

        outer = tk.Frame(self.window, bg=palette.window, padx=22, pady=20)
        outer.pack(fill="both", expand=True)
        tk.Label(
            outer,
            text="AI PREVIEW CARD",
            bg=palette.window,
            fg=palette.text,
            font=("Segoe UI Semibold", 18),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            outer,
            text=(
                f"{draft.provider_label}  •  Context: {', '.join(draft.context_lenses)}  •  "
                f"Fingerprint: {draft.fingerprint[:12]}"
            ),
            bg=palette.window,
            fg=palette.accent_soft,
            font=("Segoe UI", 10),
            anchor="w",
        ).pack(fill="x", pady=(3, 14))
        tk.Label(
            outer,
            text=(
                "Nothing is applied automatically. Replace Selection is one-time "
                "and rechecks the exact private selection."
            ),
            bg=palette.surface_alt,
            fg=palette.text,
            padx=12,
            pady=9,
            anchor="w",
        ).pack(fill="x", pady=(0, 14))

        self._label(outer, "INSTRUCTION")
        instruction = tk.Label(
            outer,
            text=draft.instruction,
            bg=palette.surface,
            fg=palette.text,
            padx=12,
            pady=9,
            anchor="w",
            justify="left",
            wraplength=790,
        )
        instruction.pack(fill="x", pady=(4, 12))

        panes = tk.PanedWindow(
            outer,
            orient="vertical",
            sashwidth=6,
            bg=palette.border,
            bd=0,
        )
        panes.pack(fill="both", expand=True)
        original_frame, self.original_text, _original_heading = self._text_panel(
            panes,
            "ORIGINAL — PRIVATE SELECTED TEXT",
            draft.original,
        )
        result_title = (
            "LOCAL AI RESULT — ALREADY GOOD (NO CHANGE)"
            if draft.unchanged
            else "LOCAL AI RESULT — REVIEW BEFORE USE"
        )
        result_frame, self.result_text, self.result_heading = self._text_panel(
            panes,
            result_title,
            draft.result,
        )
        panes.add(original_frame, minsize=120)
        panes.add(result_frame, minsize=160)

        actions = tk.Frame(outer, bg=palette.window)
        actions.pack(fill="x", pady=(16, 0))
        self.action_buttons: dict[str, tk.Button] = {}
        for label, callback, accent in (
            ("Stage in Review", self._stage, True),
            ("Replace Selection", self._replace, False),
            ("Copy", self._copy, False),
            ("Retry", self._retry, False),
            ("Cancel", self._cancel, False),
        ):
            button = tk.Button(
                actions,
                text=label,
                command=callback,
                bg=palette.accent if accent else palette.surface_alt,
                fg=palette.on_accent if accent else palette.text,
                activebackground=palette.accent_hover if accent else palette.border,
                activeforeground=palette.on_accent if accent else palette.text,
                relief="flat",
                padx=14,
                pady=8,
                cursor="hand2",
            )
            if label == "Stage in Review" and draft.unchanged:
                button.configure(state="disabled", cursor="arrow")
            if label == "Replace Selection" and (
                draft.unchanged or not draft.selection_identity
            ):
                button.configure(state="disabled", cursor="arrow")
            button.pack(side="left", padx=(0, 9))
            self.action_buttons[label] = button

    def _label(self, parent: tk.Misc, text: str) -> None:
        tk.Label(
            parent,
            text=text,
            bg=self.palette.window,
            fg=self.palette.muted,
            font=("Segoe UI Semibold", 9),
            anchor="w",
        ).pack(fill="x")

    def _text_panel(
        self,
        parent: tk.Misc,
        title: str,
        content: str,
    ) -> tuple[tk.Frame, tk.Text, tk.Label]:
        frame = tk.Frame(parent, bg=self.palette.surface, padx=10, pady=9)
        heading = tk.Label(
            frame,
            text=title,
            bg=self.palette.surface,
            fg=self.palette.muted,
            font=("Segoe UI Semibold", 9),
            anchor="w",
        )
        heading.pack(fill="x", pady=(0, 5))
        text = tk.Text(
            frame,
            wrap="word",
            bg=self.palette.field,
            fg=self.palette.text,
            insertbackground=self.palette.accent,
            selectbackground=self.palette.accent,
            relief="flat",
            padx=10,
            pady=8,
        )
        text.insert("1.0", content)
        text.configure(state="disabled")
        text.pack(fill="both", expand=True)
        return frame, text, heading

    def show(self) -> None:
        self._center_on_parent()
        apply_windows_titlebar_theme(self.window, self.palette)
        self.window.deiconify()
        self.window.lift()
        self.window.focus_force()

    def _center_on_parent(self) -> None:
        """Place the review card on the same monitor as Control Lab."""
        try:
            self.window.update_idletasks()
            self.parent.update_idletasks()
            width = max(720, int(self.window.winfo_width()))
            height = max(560, int(self.window.winfo_height()))
            parent_width = max(1, int(self.parent.winfo_width()))
            parent_height = max(1, int(self.parent.winfo_height()))
            parent_x = int(self.parent.winfo_rootx())
            parent_y = int(self.parent.winfo_rooty())
            left = parent_x + (parent_width - width) // 2
            top = parent_y + (parent_height - height) // 2
            screen_x = int(self.window.winfo_vrootx())
            screen_y = int(self.window.winfo_vrooty())
            screen_width = int(self.window.winfo_vrootwidth())
            screen_height = int(self.window.winfo_vrootheight())
            left = max(screen_x + 12, min(left, screen_x + screen_width - width - 12))
            top = max(screen_y + 12, min(top, screen_y + screen_height - height - 12))
            self.window.geometry(f"{width}x{height}+{left}+{top}")
        except tk.TclError:
            pass

    def close(self) -> None:
        if self.window.winfo_exists():
            self.window.destroy()

    def _stage(self) -> None:
        self.on_stage(self.draft.transaction_id, self.draft.fingerprint)
        self.close()

    def _copy(self) -> None:
        self.on_copy(self.draft.transaction_id, self.draft.fingerprint)

    def _replace(self) -> None:
        self.on_replace(self.draft.transaction_id, self.draft.fingerprint)
        self.close()

    def _retry(self) -> None:
        self.on_retry(self.draft.transaction_id, self.draft.fingerprint)
        self.close()

    def _cancel(self) -> None:
        self.on_cancel(self.draft.transaction_id)
        self.close()
