"""Playback timeline bar with transport controls, speed, and loop."""

import customtkinter as ctk
from app.ui.theme import (
    BG_DARKEST, BG_SECONDARY, BG_TERTIARY, BG_ELEVATED, BG_HIGHLIGHT,
    ACCENT, ACCENT_DIM, ACCENT_MUTED,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_DIM,
    BORDER,
    FONT_FAMILY, FONT_SMALL_SIZE, FONT_TINY_SIZE,
    PADDING, PADDING_SMALL, CORNER_RADIUS,
    TIMELINE_HEIGHT,
)

# Speed presets (like Blender playback speed)
_SPEED_OPTIONS = ["0.25x", "0.5x", "1x", "2x"]
_SPEED_VALUES = {"0.25x": 0.25, "0.5x": 0.5, "1x": 1.0, "2x": 2.0}


class Timeline(ctk.CTkFrame):
    """Playback timeline with transport controls, frame stepping, speed, and loop."""

    def __init__(self, master, callbacks: dict, **kwargs):
        super().__init__(
            master, fg_color=BG_SECONDARY,
            height=TIMELINE_HEIGHT, corner_radius=0, **kwargs,
        )
        self.pack_propagate(False)

        self._callbacks = callbacks
        self._total_frames = 0
        self._fps = 30.0
        self._playing = False
        self._speed = 1.0
        self._loop = True

        # Top separator
        ctk.CTkFrame(self, fg_color=BORDER, height=1, corner_radius=0).pack(fill="x")

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=PADDING, pady=2)

        # ── Left: transport buttons ───────────────────────────────
        transport = ctk.CTkFrame(content, fg_color="transparent")
        transport.pack(side="left")

        btn_cfg = dict(
            font=(FONT_FAMILY, FONT_SMALL_SIZE),
            fg_color=BG_TERTIARY, hover_color=BG_ELEVATED,
            text_color=TEXT_PRIMARY, height=28, corner_radius=CORNER_RADIUS,
        )

        # Step back (like Blender left arrow)
        ctk.CTkButton(
            transport, text="\u25C4", width=28, command=self._on_step_back,
            **btn_cfg,
        ).pack(side="left", padx=(0, 2))

        # Play / Pause
        self._play_btn = ctk.CTkButton(
            transport, text="\u25B6", width=36, command=self._on_play_pause,
            **btn_cfg,
        )
        self._play_btn.pack(side="left", padx=(0, 2))

        # Stop
        ctk.CTkButton(
            transport, text="\u25A0", width=36, command=self._on_stop,
            **btn_cfg,
        ).pack(side="left", padx=(0, 2))

        # Step forward
        ctk.CTkButton(
            transport, text="\u25BA", width=28, command=self._on_step_fwd,
            **btn_cfg,
        ).pack(side="left", padx=(0, 4))

        # Loop toggle (like Blender loop playback)
        self._loop_btn = ctk.CTkButton(
            transport, text="\u21BB", width=28,
            font=(FONT_FAMILY, FONT_SMALL_SIZE),
            fg_color=ACCENT_DIM, hover_color=ACCENT,
            text_color="#FFFFFF", height=28,
            corner_radius=CORNER_RADIUS,
            command=self._on_loop_toggle,
        )
        self._loop_btn.pack(side="left", padx=(0, PADDING))

        # ── Center: scrubber slider ───────────────────────────────
        self.frame_var = ctk.IntVar(value=0)
        self._slider = ctk.CTkSlider(
            content,
            from_=0, to=1, variable=self.frame_var,
            fg_color=BG_ELEVATED, progress_color=ACCENT_MUTED,
            button_color=TEXT_SECONDARY, button_hover_color=TEXT_PRIMARY,
            height=14, command=self._on_seek,
        )
        self._slider.pack(side="left", fill="x", expand=True, padx=(0, PADDING))

        # ── Right: speed + info ───────────────────────────────────
        right = ctk.CTkFrame(content, fg_color="transparent")
        right.pack(side="right")

        # Speed selector (like Blender playback speed)
        self._speed_var = ctk.StringVar(value="1x")
        self._speed_menu = ctk.CTkOptionMenu(
            right,
            variable=self._speed_var,
            values=_SPEED_OPTIONS,
            command=self._on_speed_changed,
            fg_color=BG_TERTIARY,
            button_color=BG_ELEVATED,
            button_hover_color=BG_HIGHLIGHT,
            dropdown_fg_color=BG_TERTIARY,
            dropdown_hover_color=BG_ELEVATED,
            text_color=TEXT_PRIMARY,
            font=(FONT_FAMILY, FONT_TINY_SIZE),
            width=55, height=22,
            corner_radius=CORNER_RADIUS,
        )
        self._speed_menu.pack(side="left", padx=(0, 8))

        # Time / frame labels
        info = ctk.CTkFrame(right, fg_color="transparent")
        info.pack(side="left")

        self._time_label = ctk.CTkLabel(
            info, text="00:00 / 00:00",
            font=(FONT_FAMILY, FONT_TINY_SIZE), text_color=TEXT_SECONDARY,
        )
        self._time_label.pack(side="top")

        self._frame_label = ctk.CTkLabel(
            info, text="0 / 0",
            font=(FONT_FAMILY, FONT_TINY_SIZE), text_color=TEXT_DIM,
        )
        self._frame_label.pack(side="top")

    # ── Properties ────────────────────────────────────────────────

    @property
    def speed(self) -> float:
        return self._speed

    @property
    def loop(self) -> bool:
        return self._loop

    # ── Configuration ─────────────────────────────────────────────

    def configure_range(self, total_frames: int, fps: float):
        self._total_frames = max(1, total_frames)
        self._fps = fps if fps > 0 else 30.0
        self._slider.configure(to=max(1, total_frames - 1))
        self.frame_var.set(0)
        self._update_labels(0)

    def set_frame(self, index: int):
        self.frame_var.set(index)
        self._update_labels(index)

    def set_playing(self, playing: bool):
        self._playing = playing
        self._play_btn.configure(text="\u2016" if playing else "\u25B6")

    # ── Internal ──────────────────────────────────────────────────

    def _update_labels(self, frame_idx: int):
        fps = self._fps
        current_sec = frame_idx / fps if fps > 0 else 0
        total_sec = self._total_frames / fps if fps > 0 else 0
        cm, cs = int(current_sec // 60), int(current_sec % 60)
        tm, ts = int(total_sec // 60), int(total_sec % 60)
        self._time_label.configure(text=f"{cm:02d}:{cs:02d} / {tm:02d}:{ts:02d}")
        self._frame_label.configure(text=f"{frame_idx} / {self._total_frames}")

    def _on_play_pause(self):
        if self._playing:
            self._playing = False
            self._play_btn.configure(text="\u25B6")
            cb = self._callbacks.get("on_pause")
            if cb:
                cb()
        else:
            self._playing = True
            self._play_btn.configure(text="\u2016")
            cb = self._callbacks.get("on_play")
            if cb:
                cb()

    def _on_stop(self):
        self._playing = False
        self._play_btn.configure(text="\u25B6")
        self.frame_var.set(0)
        self._update_labels(0)
        cb = self._callbacks.get("on_timeline_stop")
        if cb:
            cb()

    def _on_seek(self, value):
        idx = int(float(value))
        self._update_labels(idx)
        cb = self._callbacks.get("on_seek")
        if cb:
            cb(idx)

    def _on_step_back(self):
        # Pause if playing
        if self._playing:
            self._playing = False
            self._play_btn.configure(text="\u25B6")
            cb = self._callbacks.get("on_pause")
            if cb:
                cb()
        cb = self._callbacks.get("on_step_back")
        if cb:
            cb()

    def _on_step_fwd(self):
        if self._playing:
            self._playing = False
            self._play_btn.configure(text="\u25B6")
            cb = self._callbacks.get("on_pause")
            if cb:
                cb()
        cb = self._callbacks.get("on_step_forward")
        if cb:
            cb()

    def _on_loop_toggle(self):
        self._loop = not self._loop
        if self._loop:
            self._loop_btn.configure(fg_color=ACCENT_DIM, text_color="#FFFFFF")
        else:
            self._loop_btn.configure(fg_color=BG_TERTIARY, text_color=TEXT_DIM)

    def _on_speed_changed(self, choice: str):
        self._speed = _SPEED_VALUES.get(choice, 1.0)
