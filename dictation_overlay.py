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


def caret_overlay_position(
    caret_x: int,
    caret_y: int,
    work_left: int,
    work_top: int,
    work_right: int,
    work_bottom: int,
    overlay_width: int,
    overlay_height: int,
    *,
    gap: int = 16,
) -> tuple[int, int]:
    """Place a preview near a caret without covering the current text line."""
    x = int(caret_x) - 40
    y = int(caret_y) - int(overlay_height) - int(gap)
    if y < int(work_top) + 8:
        y = int(caret_y) + int(gap)
    return clamp_overlay_position(
        x,
        y,
        work_left,
        work_top,
        work_right,
        work_bottom,
        overlay_width,
        overlay_height,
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


def clamp_overlay_size(
    width: int,
    height: int,
    *,
    minimum_width: int = 260,
    minimum_height: int = 56,
    maximum_width: int = 720,
    maximum_height: int = 240,
) -> tuple[int, int]:
    return (
        min(max(int(width), int(minimum_width)), int(maximum_width)),
        min(max(int(height), int(minimum_height)), int(maximum_height)),
    )


def resized_overlay_size(
    origin_width: int,
    origin_height: int,
    pointer_start_x: int,
    pointer_start_y: int,
    pointer_current_x: int,
    pointer_current_y: int,
) -> tuple[int, int]:
    return clamp_overlay_size(
        int(origin_width) + int(pointer_current_x) - int(pointer_start_x),
        int(origin_height) + int(pointer_current_y) - int(pointer_start_y),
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
    OPACITY = 0.97

    def __init__(
        self,
        root: tk.Tk,
        on_toggle: Callable[[], None],
        on_settings: Optional[Callable[[], None]] = None,
        *,
        position: Optional[tuple[int, int]] = None,
        on_position_changed: Optional[Callable[[int, int], None]] = None,
        size: Optional[tuple[int, int]] = None,
        on_size_changed: Optional[Callable[[int, int], None]] = None,
    ):
        self.root = root
        self.on_toggle = on_toggle
        self.on_settings = on_settings
        self.position = position
        self.on_position_changed = on_position_changed
        self.width, self.height = clamp_overlay_size(*(size or (self.WIDTH, self.HEIGHT)))
        self.on_size_changed = on_size_changed
        self._drag_origin: Optional[tuple[int, int, int, int]] = None
        self._resize_origin: Optional[tuple[int, int, int, int]] = None
        self._recording = False
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.configure(bg="#080b14")
        self.window.attributes("-topmost", True)
        try:
            self.window.attributes("-alpha", self.OPACITY)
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

        self.bottom = tk.Frame(self.shell, bg="#111827")
        self.bottom.pack(fill="x", pady=(8, 0), side="bottom")
        self.meter = tk.Canvas(
            self.bottom,
            height=4,
            bg="#1e293b",
            highlightthickness=0,
            bd=0,
        )
        self.meter.pack(side="left", fill="x", expand=True)
        self._meter_fill = self.meter.create_rectangle(
            0, 0, 0, 4, fill="#22d3ee", outline=""
        )
        self.resize_grip = tk.Label(
            self.bottom,
            text="◢",
            bg="#111827",
            fg="#64748b",
            font=("Segoe UI Symbol", 8),
            cursor="size_nw_se",
            padx=1,
            pady=0,
        )
        self.resize_grip.pack(side="right", padx=(6, 0))
        self.resize_grip.bind("<ButtonPress-1>", self._resize_start)
        self.resize_grip.bind("<B1-Motion>", self._resize_motion)
        self.resize_grip.bind("<ButtonRelease-1>", self._resize_end)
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
        self.window.geometry(f"{self.width}x{self.height}+{x}+{y}")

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
            self.width,
            self.height,
        )
        self.position = (x, y)
        self.window.geometry(f"{self.width}x{self.height}+{x}+{y}")
        self._drag_origin = None
        if self.on_position_changed is not None:
            self.on_position_changed(x, y)

    def _resize_start(self, event) -> None:
        self._resize_origin = (
            self.width,
            self.height,
            int(event.x_root),
            int(event.y_root),
        )

    def _resize_motion(self, event) -> None:
        if self._resize_origin is None:
            return
        width, height = resized_overlay_size(
            *self._resize_origin,
            int(event.x_root),
            int(event.y_root),
        )
        self.width, self.height = width, height
        x, y = int(self.window.winfo_x()), int(self.window.winfo_y())
        self.window.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")
        if os.name == "nt":
            show_window_no_activate(self._native_hwnd(), x, y, width, height)

    def _resize_end(self, event) -> None:
        if self._resize_origin is None:
            return
        self._resize_motion(event)
        self._resize_origin = None
        if self.on_size_changed is not None:
            self.on_size_changed(self.width, self.height)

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
        work_area = self._work_area_for_target(target_window)
        if work_area is not None:
            return overlay_position_in_work_area(
                *work_area,
                self.width,
                self.height,
            )
        return overlay_position(
            self.window.winfo_screenwidth(),
            self.window.winfo_screenheight(),
            self.width,
            self.height,
        )

    def _work_area_for_target(
        self, target_window: int
    ) -> Optional[tuple[int, int, int, int]]:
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
                return (
                    work.left,
                    work.top,
                    work.right,
                    work.bottom,
                )
        return None

    def _show_at_saved_or_default(
        self,
        target_window: int = 0,
    ) -> None:
        x, y = self._position_for_target(target_window)
        geometry_x = x if x >= 0 else 0
        geometry_y = y if y >= 0 else 0
        self.window.geometry(
            f"{self.width}x{self.height}+{geometry_x}+{geometry_y}"
        )
        self._apply_no_activate_style()
        if os.name == "nt":
            show_window_no_activate(
                self._native_hwnd(), x, y, self.width, self.height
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

    def show(
        self,
        target_window: int = 0,
        *,
        caret: Optional[tuple[int, int]] = None,
        caret_gap: int = 16,
    ) -> None:
        self._recording = True
        self.state_var.set("LISTENING")
        self.text_var.set("Speak now…")
        self.status_dot.configure(fg="#fb7185")
        self.action_control.configure(text="■", fg="#fb7185")
        self.set_meter(0)
        # Caret-adjacent recognition belongs to StreamingBubble. The main
        # control remains at its persisted position for the entire session.
        self._show_at_saved_or_default(target_window)

    def update_partial(
        self,
        text: str,
        state: str = "LISTENING • LIVE",
        *,
        target_window: int = 0,
        caret: Optional[tuple[int, int]] = None,
        caret_gap: int = 16,
    ) -> None:
        self.state_var.set(state)
        self.text_var.set("Listening…")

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


class StreamingBubble:
    """Transient, no-activate speech preview anchored once per recording."""

    WIDTH = 420
    HEIGHT = 68
    OPACITY = 0.82
    TRANSPARENT_KEY = "#010203"

    def __init__(
        self,
        root: tk.Tk,
        *,
        width: int = WIDTH,
        opacity: float = OPACITY,
    ) -> None:
        self.root = root
        self.width = min(max(int(width), 280), 900)
        self.height = self.HEIGHT
        self.opacity = min(max(float(opacity), 0.35), 0.98)
        self.position: Optional[tuple[int, int]] = None
        self._visible = False

        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.configure(bg=self.TRANSPARENT_KEY)
        self.window.attributes("-topmost", True)
        try:
            self.window.attributes("-alpha", self.opacity)
            if os.name == "nt":
                self.window.wm_attributes("-transparentcolor", self.TRANSPARENT_KEY)
        except tk.TclError:
            pass

        self.canvas = tk.Canvas(
            self.window,
            width=self.width,
            height=self.height,
            bg=self.TRANSPARENT_KEY,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self._shape = self.canvas.create_polygon(
            self._rounded_points(self.width, self.height, 20),
            smooth=True,
            splinesteps=18,
            fill="#172033",
            outline="#7c3aed",
            width=1,
        )
        self._state_text = self.canvas.create_text(
            18,
            17,
            anchor="w",
            text="LISTENING",
            fill="#67e8f9",
            font=("Segoe UI Semibold", 8),
        )
        self._preview_text = self.canvas.create_text(
            18,
            43,
            anchor="w",
            text="",
            width=max(80, self.width - 36),
            fill="#f8fafc",
            font=("Segoe UI", 10),
        )
        self.window.update_idletasks()
        self._apply_no_activate_style()

    @staticmethod
    def _rounded_points(width: int, height: int, radius: int) -> tuple[int, ...]:
        return (
            radius, 0, width - radius, 0, width, 0, width, radius,
            width, height - radius, width, height, width - radius, height,
            radius, height, 0, height, 0, height - radius, 0, radius, 0, 0,
        )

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

    def _work_area_for_target(self, target_window: int) -> tuple[int, int, int, int]:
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
                return work.left, work.top, work.right, work.bottom
        return 0, 0, self.window.winfo_screenwidth(), self.window.winfo_screenheight()

    def begin(
        self,
        target_window: int,
        *,
        caret: Optional[tuple[int, int]] = None,
        caret_gap: int = 16,
        fallback_position: Optional[tuple[int, int]] = None,
    ) -> None:
        work_area = self._work_area_for_target(target_window)
        if caret is not None:
            self.position = caret_overlay_position(
                *caret,
                *work_area,
                self.width,
                self.height,
                gap=caret_gap,
            )
        elif fallback_position is not None:
            self.position = clamp_overlay_position(
                fallback_position[0],
                fallback_position[1] - self.height - 12,
                *work_area,
                self.width,
                self.height,
            )
        else:
            self.position = overlay_position_in_work_area(
                *work_area, self.width, self.height
            )
        self.canvas.itemconfigure(self._state_text, text="LISTENING")
        self.canvas.itemconfigure(self._preview_text, text="")
        self._visible = False
        self.window.withdraw()

    def configure(self, *, width: int, opacity: float) -> None:
        self.width = min(max(int(width), 280), 900)
        self.opacity = min(max(float(opacity), 0.35), 0.98)
        self.canvas.configure(width=self.width, height=self.height)
        self.canvas.coords(
            self._shape,
            *self._rounded_points(self.width, self.height, 20),
        )
        self.canvas.itemconfigure(
            self._preview_text,
            width=max(80, self.width - 36),
        )
        try:
            self.window.attributes("-alpha", self.opacity)
        except tk.TclError:
            pass

    def update(self, text: str, state: str = "LISTENING") -> None:
        if not text.strip() or self.position is None:
            return
        self.canvas.itemconfigure(self._state_text, text=state)
        self.canvas.itemconfigure(
            self._preview_text,
            text=compact_overlay_text(text, max_chars=120),
        )
        if not self._visible:
            x, y = self.position
            geometry_x = x if x >= 0 else 0
            geometry_y = y if y >= 0 else 0
            self.window.geometry(
                f"{self.width}x{self.height}+{geometry_x}+{geometry_y}"
            )
            self._apply_no_activate_style()
            if os.name == "nt":
                show_window_no_activate(
                    self._native_hwnd(), x, y, self.width, self.height
                )
            else:
                self.window.deiconify()
            self._visible = True

    def finalizing(self) -> None:
        if self._visible:
            self.canvas.itemconfigure(self._state_text, text="FINALIZING")

    def hide(self) -> None:
        self._visible = False
        self.position = None
        self.window.withdraw()

    def destroy(self) -> None:
        try:
            self.window.destroy()
        except tk.TclError:
            pass
