# Pie / radial menus & GlitchScribe Action Wheel (2026-08-04)

**Audience:** wheel UI agent, STT orchestration  
**Scope:** MIT/Apache (and ISC) pie/radial UX patterns to reimplement in `drew_local_voice/ai/action_wheel.py` (tkinter).  
**Policy:** Prefer MIT/Apache/ISC behavioral reimplementation. Do **not** copy GPL/LGPL bulk source (classic Don Hopkins `piemenu.py` is LGPL — study UX only).  
**Related:** `docs/glitchscribe/research/2026-08-04-oss-dictation-landscape.md` (P0 Action Wheel scaffold), TypeWhisper workflows (GPL ideas only).

---

## Why pie menus for GlitchScribe

Dictation products need **fast, muscle-memory transforms** on selection or last transcript (upgrade Cursor prompt, shorten, bullets, grammar, insert last). A radial menu at the caret/cursor beats nested lists when:

- Actions are **4–8** high-frequency items (Fitts: large angular targets).
- Selection is by **direction** (hold-drag-release or click-slice), not pixel hunting on tiny buttons.
- Popup must stay **local-only**, Preview-gated for mutations, and not wreck Electron/Cursor focus longer than necessary.

Current scaffold (`action_wheel.py`) places **rectangular labels on a ring** and uses click-on-label — good MVP. Next step is **true slice hit-testing** + JSON-configurable actions + Cursor-first action pack.

---

## OSS inspiration map (study → reimplement)

| Project | License | Stack | Pie? | Steal (behavior) | Don't |
|--------|---------|-------|------|------------------|-------|
| [NakamuraIA/frosted-radial-menu](https://github.com/NakamuraIA/frosted-radial-menu) | MIT | Tauri 2 + React + Rust | Yes | Frosted/glass look; recursive submenus opening **in slice direction**; JSON config under user dir; global hotkey + tray; visual knobs (radius, scale, glow); center HUD optional | WebView2 shell as GS default; hardware stats in hub |
| [Rayzorblade23/MightyPie-Revamped](https://github.com/Rayzorblade23/MightyPie-Revamped) | MIT | Tauri + Svelte/TS + Rust/Go bits | Yes | **Whole-slice hit area** (not only icon); 8 buttons/page; multi-menu + pages; drag-to-select feel; Esc/RMB dismiss; pause mode so single-letter hotkeys don't eat typing; app-specific menus; JSON config save/load; center = cancel/quick | Full window-switcher product scope; admin-for-elevated-targets complexity day one |
| [agmmnn/ray-menu](https://github.com/agmmnn/ray-menu) | MIT | TS web component + `ray-menu/core` math | Yes | **Select by angle, not distance** ("infinite selection"); inner dead zone; `start-angle` / `sweep-angle`; slice vs bubble variants; edge auto-flip; keyboard (arrows/numbers/Esc); pure math package as reference API | Shipping a browser runtime inside GS |
| [michaelbull/react-wheel-menu](https://github.com/michaelbull/react-wheel-menu) | **ISC** | React | Yes | Explicit **segment `from`/`to` angles**; label orientation (in/out); spoke separators; multi-unit angles (deg/rad/turn/%) | React dependency |
| [psychobolt/react-pie-menu](https://github.com/psychobolt/react-pie-menu) | MIT | React + styled-components | Yes | Equal central angle = 360/n; center dead zone; start offset north | CSS skew-slice tricks in tk |
| [victorqribeiro/radialMenu](https://github.com/victorqribeiro/radialMenu) | MIT | Vanilla JS canvas | Yes | inner/outer radius thickness; rotation offset; buttonGap; fixed vs cursor-anchored | FontAwesome-as-default assumption |
| [KoviRobi/Pye-Menu](https://github.com/KoviRobi/Pye-Menu) | MIT | Python + GTK3 | Yes | Small Python radial reference (not tk) | GTK on Windows product path |
| [ahaoboy/rcm-tauri](https://github.com/ahaoboy/rcm-tauri) | check README | Tauri + React + shell ext | **No** — **list** Explorer context menu | JSON/JS action scripts; match predicates; tray config editor; dark tokens | Pie geometry; shell-extension install |
| TypeWhisper Win workflows | GPL-3 | .NET | Workflow UI | Product IA: named transforms, dictionary packs | GPL body |
| Don Hopkins pie menus / Sugar | LGPL | pygtk | Yes | Historical ergonomics (marking menus) | LGPL code |
| Blender pie menus | GPL | C/Python | Yes | Industry muscle memory: 8-way, hold-release | GPL |
| Talon PieMenu (`eemmtt/piemenu`) | check | Talon/Python | Yes | Hold vs toggle; slices extend to screen edge; dead zone cancel | Talon runtime |

**Highest-value trio for GS wheel agent:** MightyPie (Windows product UX) + ray-menu core math (angle selection) + frosted-radial (JSON + polish knobs). react-wheel-menu for segment API vocabulary.

---

## Concrete UX patterns to reimplement

### 1. Angle hit-test (mandatory upgrade)

Do **not** require the pointer to land on a small `Label`. Hit-test:

1. Cursor relative to hub center `(cx, cy)`.
2. `r = hypot(dx, dy)`.
3. If `r < inner_radius` → **dead zone** (cancel / no action).
4. Else compute angle (see math section) → map to slice index `0..n-1`.
5. Optionally ignore outer bound (`r` unbounded) like Blender/Talon/ray-menu "infinite selection" so coarse flicks still work.

Highlight the active slice on `Motion`; commit on **button-up** (marking menu) or **click** (toggle mode).

### 2. Item count ergonomics

| n | Degrees/slice | Recommendation |
|---|---------------|----------------|
| 4 | 90° | Excellent for novice; cardinal directions |
| 5–6 | 72–60° | Sweet spot for GS defaults (current scaffold = 5) |
| 8 | 45° | Power users / MightyPie page size; keep labels short |
| 9+ | ≤40° | Split into **pages** or **submenu** (frosted / MightyPie), don't cram |

**GS default:** 5–6 primary; overflow → "More…" slice opening secondary ring in same angular direction (frosted pattern).

### 3. Drag-to-select vs click

| Mode | Interaction | Use when |
|------|-------------|----------|
| **Marking / hold-release** | Hotkey or RMB down opens; move; release commits | Fast power users; matches Blender |
| **Click-toggle** | Hotkey opens; LMB on slice or second hotkey commits; Esc/RMB cancels | Safer near dictation; current scaffold closer to this |
| **Hybrid** | Hold > T_ms → marking; tap → stays open until click/Esc | TypeWhisper-like hybrid muscle memory |

**GS recommendation:** ship **click-toggle first** (already scaffolded), add **hold-release** as config `activation: "toggle" | "hold" | "hybrid"`. Dead zone on release = cancel (MightyPie center behavior).

### 4. Edge clamp

When showing at cursor `(sx, sy)`:

- Preferred: center wheel on point (scaffold `show_at`).
- Clamp window so full diameter stays on-screen with margin (scaffold already: `max(8, min(left, sw - W - 8))`).
- **ray-menu edge flip:** if clamped, optionally bias hub so active screen side keeps more slices visible — implement later if labels clip.
- Multi-monitor: use monitor work area under cursor (Win32 `MonitorFromPoint` + work rect), not only primary `winfo_screenwidth`.

### 5. Right-click vs hotkey

| Trigger | Pros | Cons / notes |
|---------|------|----------------|
| Global hotkey | Doesn't fight app context menus; StreamDeck/AHK friendly | Needs pause-when-typing (MightyPie pause) if single letter |
| Cursor-near hotkey | Same | Capture caret/cursor point at press |
| RMB chord / mouse button | OpenSuperWhisper-style | Conflicts with app context menus — app allowlist |
| Tray | Discoverability | Slow |

**GS:** primary = **configurable hotkey**; secondary = optional mouse button; **never** replace Explorer shell menu (that's rcm-tauri territory). Esc + RMB on wheel = dismiss (scaffold already).

### 6. Focus / activation (dictation-critical)

- Prefer **WS_EX_NOACTIVATE** / never long `focus_force` if it steals Cursor caret (Handy overlay lesson from dictation landscape).
- Mutations always go through **Preview Card** (`mutates_selection=True`).
- Dismiss on focus-out with short delay so button click still registers (scaffold ~120 ms).

### 7. Visual customizability (config, not code forks)

Expose in JSON (and later Control Lab):

- `outer_radius`, `inner_radius`, `window_size`
- `start_angle_deg` (default **-90** = first item at top, matching scaffold)
- `clockwise` (scaffold yes)
- `theme` tokens: surface, accent, border, alpha
- optional frosted: alpha 0.92–0.97 (scaffold 0.97)
- `variant`: `fan_labels` (current) | `slices` | `bubbles` (ray-menu)

---

## JSON config schema (actions)

Store under `%LOCALAPPDATA%\DrewLocalVoice\` e.g. `action_wheel.json` (merge with `config.json` or sidecar).

```json
{
  "$schema_comment": "GlitchScribe Action Wheel — local only",
  "version": 1,
  "activation": {
    "mode": "toggle",
    "hotkey": "ctrl+shift+a",
    "mouse_button": null,
    "pause_when_typing": true
  },
  "geometry": {
    "window_px": 320,
    "outer_radius": 118,
    "inner_radius": 36,
    "label_radius": 96,
    "start_angle_deg": -90,
    "clockwise": true,
    "edge_margin_px": 8,
    "infinite_select": true
  },
  "ui": {
    "variant": "fan_labels",
    "alpha": 0.97,
    "show_hint": true,
    "dismiss_on_focus_out_ms": 120
  },
  "pages": [
    {
      "id": "default",
      "title": "Local AI",
      "actions": [
        {
          "id": "upgrade_prompt",
          "label": "Upgrade prompt",
          "description": "Strengthen selection into a clearer coding prompt.",
          "kind": "transform",
          "instruction": "Upgrade the selected text into a stronger, more specific prompt for a local coding assistant. Preserve intent. Return only the improved prompt.",
          "requires_selection": true,
          "mutates_selection": true,
          "preview": true,
          "apps": ["*"]
        },
        {
          "id": "cursor_plan",
          "label": "Cursor plan",
          "description": "Turn notes into a Cursor agent plan with files + acceptance checks.",
          "kind": "transform",
          "instruction": "Rewrite as a Cursor/agent implementation plan: Goal, Files to touch, Steps, Acceptance criteria, Risks. Return only the plan.",
          "requires_selection": true,
          "mutates_selection": true,
          "preview": true,
          "apps": ["cursor.exe", "Code.exe"]
        },
        {
          "id": "insert_last_transcript",
          "label": "Insert last",
          "description": "Insert last GlitchScribe transcript (no AI).",
          "kind": "insert_last_transcript",
          "instruction": "",
          "requires_selection": false,
          "mutates_selection": false,
          "preview": false,
          "apps": ["*"]
        }
      ]
    }
  ]
}
```

**Action `kind` enum (suggested):**

- `transform` — local LLM + instruction → Preview if `preview`
- `insert_last_transcript` — no AI
- `snippet` — static/template text
- `workflow` — named GS workflow id
- `submenu` / `page` — jump page (MightyPie)
- `stub` — offline `stub_wheel_result` only

Validate unknown ids; fall back to `DEFAULT_WHEEL_ACTIONS` in code.

---

## Cursor / coding workflow action list (recommended pack)

Prioritize for `cursor.exe` / VS Code-class targets (filter via `apps`):

| id | Label | Intent |
|----|-------|--------|
| `upgrade_prompt` | Upgrade prompt | Stronger agent prompt (exists) |
| `cursor_plan` | Cursor plan | Goal / files / steps / acceptance |
| `cursor_bugfix` | Bugfix brief | Repro, expected/actual, suspects, fix plan |
| `cursor_tests` | Add tests | Test plan + cases from selection |
| `cursor_pr` | PR description | Summary, test plan, risk |
| `make_shorter` | Shorter | Tighten (exists) |
| `bullets` | Bullets | List (exists) |
| `fix_grammar` | Fix grammar | Polish (exists) |
| `explain_code` | Explain | Plain-language explanation (preview insert or replace) |
| `commit_msg` | Commit message | Conventional commit from diff/selection |
| `safe_refactor` | Refactor hints | Local-only suggestions, no auto-apply |
| `insert_last_transcript` | Insert last | No AI (exists) |

**Rules:** all mutators → Preview Card; no cloud; instructions must say "return only …"; Hermes-safe (no long VRAM hold just for wheel open).

---

## Python / tkinter slice math (for wheel agent)

Coordinate system match scaffold:

- Canvas: **x right, y down**.
- Item *i* of *n*: start at top, clockwise:

```python
import math

def slice_center_angle_rad(index: int, count: int, start: float = -math.pi / 2, clockwise: bool = True) -> float:
    step = (2 * math.pi) / max(1, count)
    return start + (step * index if clockwise else -step * index)

def place_on_ring(cx: int, cy: int, radius: float, index: int, count: int) -> tuple[int, int]:
    a = slice_center_angle_rad(index, count)
    return cx + int(radius * math.cos(a)), cy + int(radius * math.sin(a))
```

### Angle from pointer (canvas coords)

```python
def pointer_angle_rad(cx: float, cy: float, x: float, y: float) -> float:
    # atan2(y, x) with y-down matches canvas; 0 = east, + = clockwise from east in y-down? 
    # Standard math atan2(y, x): with y positive down, angles increase clockwise from +x.
    return math.atan2(y - cy, x - cx)

def norm_two_pi(a: float) -> float:
    two = 2 * math.pi
    a %= two
    if a < 0:
        a += two
    return a
```

### Map angle → slice index

Scaffold centers: index 0 at `start = -π/2`, width `2π/n`, clockwise.

```python
def angle_to_index(angle: float, count: int, start: float = -math.pi / 2, clockwise: bool = True) -> int:
    n = max(1, count)
    step = (2 * math.pi) / n
    # Relative angle from start, in the menu's sweep direction
    rel = norm_two_pi(angle - start) if clockwise else norm_two_pi(start - angle)
    # Center-aligned slices: shift by half step so boundaries sit between labels
    idx = int((rel + step / 2) // step) % n
    return idx
```

### Dead zone + infinite select

```python
def hit_test(
    cx: float, cy: float, x: float, y: float, *,
    count: int,
    inner_radius: float,
    outer_radius: float | None = None,  # None = infinite
    start: float = -math.pi / 2,
) -> int | None:
    dx, dy = x - cx, y - cy
    r = math.hypot(dx, dy)
    if r < inner_radius:
        return None  # cancel / hub
    if outer_radius is not None and r > outer_radius:
        return None  # optional hard outer
    return angle_to_index(math.atan2(dy, dx), count, start=start)
```

### Drawing true slices on `tk.Canvas` (optional)

Approximate wedge with polygon (fan of points on arc):

```python
def wedge_points(cx, cy, r_in, r_out, a0, a1, steps=12):
    pts = []
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * (i / steps)
        pts.extend([cx + r_out * math.cos(t), cy + r_out * math.sin(t)])
    for i in range(steps, -1, -1):
        t = a0 + (a1 - a0) * (i / steps)
        pts.extend([cx + r_in * math.cos(t), cy + r_in * math.sin(t)])
    return pts

# slice i boundaries (clockwise from start):
# a_left = start + i * step - step/2
# a_right = a_left + step
```

Bind `canvas.tag_bind(wedge_id, "<Enter>" / "<ButtonRelease-1>")` **and** global motion hit-test so thin gaps don't drop highlight.

### Transparent / click-through notes (Windows)

- Full transparent shaped window is fragile in tk; prefer opaque/light-alpha rounded rect (scaffold) over color-key holes unless QA'd.
- `overrideredirect(True)` + `-topmost` already used; pair with no-activate style when wiring to `local_voice.py`.
- Unit-test pure functions (`angle_to_index`, `hit_test`) without showing UI — keep E2E out of CI per orchestration rules.

### Alignment with current constants

| Constant | Scaffold value | Math role |
|----------|----------------|-----------|
| `WIDTH`/`HEIGHT` | 320 | Window; hub at 160,160 |
| `HUB_RADIUS` | 36 | ≈ `inner_radius` dead zone |
| Ring oval | ±118 | visual outer |
| Label radius | 96 | icon/label placement |
| Actions | 5 | step = 72° |

---

## Mapping to GlitchScribe files

| Concern | Path |
|---------|------|
| Wheel UI | `drew_local_voice/ai/action_wheel.py` |
| Stubs / offline | `stub_wheel_result` |
| Preview gate | `ai/preview.py` |
| Theme | `theme.py` |
| Config load | `%LOCALAPPDATA%\DrewLocalVoice\config.json` (+ proposed `action_wheel.json`) |
| Hotkey | `shortcut_hook.py` / sessions |
| Tests | `tests/test_action_wheel.py` — add pure math tests |
| Workflows | `workflows.py` for named kinds |

---

## Implementation sequence (wheel agent)

1. Extract pure `wheel_geometry.py` (or functions in module) + unit tests for `angle_to_index` / `hit_test`.
2. Motion highlight by index; commit on release/click; hub cancel.
3. Load actions from JSON with fallback to `DEFAULT_WHEEL_ACTIONS`.
4. Cursor action pack + app filter.
5. Hold vs toggle activation flag.
6. Optional canvas wedges; keep fan labels as `variant`.
7. Wire Preview for all `mutates_selection`.
8. Multi-monitor work-area clamp.

---

## License recap

- **Reimplement freely (typical):** frosted-radial-menu, MightyPie-Revamped, ray-menu, react-pie-menu, victor radialMenu, Pye-Menu (MIT); react-wheel-menu (ISC).
- **Ideas only:** TypeWhisper, Blender, Don Hopkins LGPL pie, Talon scripts unless license verified.
- **Not a pie menu:** rcm-tauri — list context menus; useful for action scripting patterns only.

---

## Sources (sampled 2026-08-04)

- https://github.com/NakamuraIA/frosted-radial-menu  
- https://github.com/Rayzorblade23/MightyPie-Revamped  
- https://github.com/agmmnn/ray-menu  
- https://github.com/michaelbull/react-wheel-menu  
- https://github.com/psychobolt/react-pie-menu  
- https://github.com/victorqribeiro/radialMenu  
- https://github.com/ahaoboy/rcm-tauri  
- https://github.com/KoviRobi/Pye-Menu  
- Internal: `drew_local_voice/ai/action_wheel.py`, `tests/test_action_wheel.py`  
- Internal: `docs/glitchscribe/research/2026-08-04-oss-dictation-landscape.md`

---

*Research for GlitchScribe STT orchestration — pie/Action Wheel. Co-Authored-By: Oz <oz-agent@warp.dev>*
