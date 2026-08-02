from __future__ import annotations

import ctypes
import os
import tkinter as tk
from ctypes import wintypes
from typing import Callable, Optional


def overlay_position(
    screen_width: int,
    screen_height: int,
    width: int,
    height: int,
    margin: int = 48,
) -> tuple[int, int]:
    x = max(margin, screen_width - width - margin)
    y = max(margin, screen_height - height - margin)
    return x, y


def overlay_position_in_work_area(
    left: int,
    top: int,
    right: int,
    bottom: int,
    width: int,
    height: int,
    margin: int = 48,
) -> tuple[int, int]:
    x = max(left + margin, right - width - margin)
    y = max(top + margin, bottom - height - margin)
    return x, y


def clamp_overlay_position(
    x: int,
    y: int,
    left: int,
    top: int,
    right: int,
    bottom: int,
    width: int,
    height: int,
    margin: int = 8,
) -> tuple[int, int]:
    max_x = max(left + margin, right - width - margin)
    max_y = max(top + margin, bottom - height - margin)
    return (
        min(max(int(x), left + margin), max_x),
        min(max(int(y), top + margin), max_y),
    )


def dragged_overlay_position(
    origin_x: int,
    origin_y: int,
    pointer_start_x: int,
    pointer_start_y: int,
    pointer_current_x: int,
    pointer_current_y: int,
) -> tuple[int, int]:
    return (
        int(origin_x) + int(pointer_current_x) - int(pointer_start_x),
        int(origin_y) + int(pointer_current_y) - int(pointer_start_y),
    )


def compact_overlay_text(text: str, max_chars: int = 26) -> str:
    value = text.strip() or "Listening…"
    limit = max(1, int(max_chars))
    if len(value) <= limit:
        return value
    return "…" + value[-(limit - 1) :] if limit > 1 else "…"


def show_window_no_activate(
    hwnd: int,
    x: int,
    y: int,
    width: int,
    height: int,
    *,
    user32=None,
) -> bool:
    """Show a topmost indicator without taking focus from the dictation target."""
    user32 = user32 or ctypes.windll.user32
    SW_SHOWNOACTIVATE = 4
    SWP_NOACTIVATE = 0x0010
    SWP_SHOWWINDOW = 0x0040
    HWND_TOPMOST = -1
    user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
    return bool(
        user32.SetWindowPos(
            hwnd,
            HWND_TOPMOST,
            x,
            y,
            width,
            height,
            SWP_NOACTIVATE | SWP_SHOWWINDOW,
        )
    )


class _MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


class DictationOverlay:
    WIDTH = 300
    HEIGHT = 64

    def __init__(
        self,
        root: tk.Tk,
        on_toggle: Callable[[], None],
        on_settings: Optional[Callable[[], None]] = None,
        *,
        position: Optional[tuple[int, int]] = None,
        on_position_changed: Optional[Callable[[int, int], None]] = None,
    ):
        self.root = root
        self.on_toggle = on_toggle
        self.on_settings = on_settings
        self.position = position
        self.on_position_changed = on_position_changed
        self._drag_origin: Optional[tuple[int, int, int, int]] = None
        self._recording = False
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.configure(bg="#080b14")
        self.window.attributes("-topmost", True)
        try:
            self.window.attributes("-alpha", 0.97)
        except tk.TclError:
            pass

        self.shell = tk.Frame(
            self.window,
            bg="#111827",
            highlightbackground="#7c3aed",
            highlightthickness=1,
            padx=10,
            pady=7,
            cursor="fleur",
        )
        self.shell.pack(fill="both", expand=True)

        self.top = tk.Frame(self.shell, bg="#111827", cursor="fleur")
        self.top.pack(fill="x")
        self.status_dot = tk.Label(
            self.top,
            text="●",
            bg="#111827",
            fg="#34d399",
            font=("Segoe UI", 10),
            cursor="fleur",
        )
        self.status_dot.pack(side="left", padx=(0, 6))
        self.state_var = tk.StringVar(value="READY")
        self.state_label = tk.Label(
            self.top,
            textvariable=self.state_var,
            bg="#111827",
            fg="#22d3ee",
            font=("Segoe UI Semibold", 9),
            cursor="fleur",
        )
        self.state_label.pack(side="left")

        self.hide_control = self._control_label("×", self.hide, "Hide indicator")
        self.hide_control.pack(side="right", padx=(5, 0))
        self.settings_control = self._control_label(
            "⚙", self._open_settings, "Open settings"
        )
        self.settings_control.pack(side="right", padx=(5, 0))
        self.action_control = self._control_label(
            "●", self._toggle, "Start or stop dictation"
        )
        self.action_control.pack(side="right", padx=(7, 0))

        self.text_var = tk.StringVar(value="Available")
        self.text_label = tk.Label(
            self.top,
            textvariable=self.text_var,
            bg="#111827",
            fg="#dbeafe",
            font=("Segoe UI", 9),
            anchor="e",
            cursor="fleur",
        )
        self.text_label.pack(side="right", fill="x", expand=True, padx=(8, 0))

        self.meter = tk.Canvas(
            self.shell,
            height=4,
            bg="#1e293b",
            highlightthickness=0,
            bd=0,
        )
        self.meter.pack(fill="x", pady=(8, 0))
        self._meter_fill = self.meter.create_rectangle(
            0, 0, 0, 4, fill="#22d3ee", outline=""
        )
        self.window.update_idletasks()
        self._apply_no_activate_style()
        for drag_handle in (
            self.shell,
            self.top,
            self.status_dot,
            self.state_label,
            self.text_label,
        ):
            drag_handle.bind("<ButtonPress-1>", self._drag_start)
            drag_handle.bind("<B1-Motion>", self._drag_motion)
            drag_handle.bind("<ButtonRelease-1>", self._drag_end)

    def _control_label(
        self, text: str, callback: Callable[[], None], accessible_name: str
    ) -> tk.Label:
        label = tk.Label(
            self.top,
            text=text,
            bg="#111827",
            fg="#cbd5e1",
            activebackground="#1e293b",
            activeforeground="#ffffff",
            font=("Segoe UI Symbol", 10),
            cursor="hand2",
            padx=2,
        )
        label.bind("<Button-1>", lambda _event: callback())
        label.bind("<Enter>", lambda _event: label.configure(bg="#1e293b"))
        label.bind("<Leave>", lambda _event: label.configure(bg="#111827"))
        label.accessible_name = accessible_name
        return label

    def _toggle(self) -> None:
        self.on_toggle()

    def _open_settings(self) -> None:
        if self.on_settings is not None:
            self.on_settings()

    def _drag_start(self, event) -> None:
        self._drag_origin = (
            int(self.window.winfo_x()),
            int(self.window.winfo_y()),
            int(event.x_root),
            int(event.y_root),
        )

    def _drag_motion(self, event) -> None:
        if self._drag_origin is None:
            return
        x, y = dragged_overlay_position(
            *self._drag_origin, int(event.x_root), int(event.y_root)
        )
        self.window.geometry(f"{self.WIDTH}x{self.HEIGHT}+{x}+{y}")

    def _drag_end(self, event) -> None:
        if self._drag_origin is None:
            return
        x, y = dragged_overlay_position(
            *self._drag_origin, int(event.x_root), int(event.y_root)
        )
        x, y = clamp_overlay_position(
            x,
            y,
            0,
            0,
            self.window.winfo_screenwidth(),
            self.window.winfo_screenheight(),
            self.WIDTH,
            self.HEIGHT,
        )
        self.position = (x, y)
        self.window.geometry(f"{self.WIDTH}x{self.HEIGHT}+{x}+{y}")
        self._drag_origin = None
        if self.on_position_changed is not None:
            self.on_position_changed(x, y)

    def _native_hwnd(self) -> int:
        hwnd = int(self.window.winfo_id())
        if os.name == "nt":
            parent = int(ctypes.windll.user32.GetParent(hwnd))
            if parent:
                hwnd = parent
        return hwnd

    def _apply_no_activate_style(self) -> None:
        if os.name != "nt":
            return
        GWL_EXSTYLE = -20
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_NOACTIVATE = 0x08000000
        hwnd = self._native_hwnd()
        style = int(ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE))
        ctypes.windll.user32.SetWindowLongW(
            hwnd,
            GWL_EXSTYLE,
            style | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
        )

    def _position_for_target(self, target_window: int) -> tuple[int, int]:
        if self.position is not None:
            return self.position
        if os.name == "nt" and target_window:
            MONITOR_DEFAULTTONEAREST = 0x00000002
            monitor = ctypes.windll.user32.MonitorFromWindow(
                target_window, MONITOR_DEFAULTTONEAREST
            )
            info = _MonitorInfo()
            info.cbSize = ctypes.sizeof(_MonitorInfo)
            if monitor and ctypes.windll.user32.GetMonitorInfoW(
                monitor, ctypes.byref(info)
            ):
                work = info.rcWork
                return overlay_position_in_work_area(
                    work.left,
                    work.top,
                    work.right,
                    work.bottom,
                    self.WIDTH,
                    self.HEIGHT,
                )
        return overlay_position(
            self.window.winfo_screenwidth(),
            self.window.winfo_screenheight(),
            self.WIDTH,
            self.HEIGHT,
        )

    def _show_at_saved_or_default(self, target_window: int = 0) -> None:
        x, y = self._position_for_target(target_window)
        geometry_x = x if x >= 0 else 0
        geometry_y = y if y >= 0 else 0
        self.window.geometry(
            f"{self.WIDTH}x{self.HEIGHT}+{geometry_x}+{geometry_y}"
        )
        self._apply_no_activate_style()
        if os.name == "nt":
            show_window_no_activate(
                self._native_hwnd(), x, y, self.WIDTH, self.HEIGHT
            )
        else:
            self.window.deiconify()

    def show_idle(self, hotkey: str = "Ctrl + Alt + Space") -> None:
        self._recording = False
        self.state_var.set("READY")
        self.text_var.set(hotkey)
        self.status_dot.configure(fg="#34d399")
        self.action_control.configure(text="●", fg="#34d399")
        self.set_meter(0)
        self._show_at_saved_or_default()

    def show(self, target_window: int = 0) -> None:
        self._recording = True
        self.state_var.set("LISTENING")
        self.text_var.set("Speak now…")
        self.status_dot.configure(fg="#fb7185")
        self.action_control.configure(text="■", fg="#fb7185")
        self.set_meter(0)
        self._show_at_saved_or_default(target_window)

    def update_partial(self, text: str, state: str = "LISTENING • LIVE") -> None:
        self.state_var.set(state)
        self.text_var.set(compact_overlay_text(text))

    def set_meter(self, percent: float) -> None:
        self.meter.update_idletasks()
        width = max(1, self.meter.winfo_width())
        fill = int(width * max(0.0, min(100.0, float(percent))) / 100.0)
        self.meter.coords(self._meter_fill, 0, 0, fill, 4)

    def finalizing(self) -> None:
        self.state_var.set("FINALIZING")
        self.action_control.configure(text="…", fg="#fbbf24")

    def error(self, message: str) -> None:
        self.state_var.set("PAUSED")
        self.text_var.set(compact_overlay_text(message))
        self.status_dot.configure(fg="#fbbf24")
        self.action_control.configure(text="●", fg="#fbbf24")

    def hide(self) -> None:
        self.window.withdraw()

    def destroy(self) -> None:
        try:
            self.window.destroy()
        except tk.TclError:
            pass
