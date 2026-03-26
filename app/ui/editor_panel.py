"""Full-screen editor panel — 3D viewport, toolbar, timeline for post-recording editing."""

import customtkinter as ctk
from tkinter import filedialog
from app.ui.theme import (
    BG_DARK, BG_SECONDARY, BG_TERTIARY, BG_ELEVATED, BG_HIGHLIGHT,
    ACCENT_HOVER, ACCENT_DIM, ACCENT_MUTED,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_DIM,
    BORDER, BORDER_LIGHT,
    SUCCESS, WARNING,
    FONT_FAMILY, FONT_SMALL_SIZE, FONT_TINY_SIZE,
    PADDING, CORNER_RADIUS,
)
from app.ui.viewport_3d import Viewport3D
from app.ui.timeline import Timeline


class EditorPanel(ctk.CTkFrame):
    """Full-screen editor with toolbar, 3D skeleton view, and timeline."""

    def __init__(self, master, callbacks: dict, **kwargs):
        super().__init__(master, fg_color=BG_DARK, corner_radius=0, **kwargs)
        self._callbacks = callbacks

        # ── State ────────────────────────────────────────────
        self._ghost_enabled = False
        self._lr_colors_enabled = False
        self._filter_type = "savgol"  # or "butterworth"

        # ── Toolbar ───────────────────────────────────────────
        self._build_toolbar()

        # ── 3D Viewport (center, fills space) ─────────────────
        self._viewport = Viewport3D(self)
        self._viewport.pack(fill="both", expand=True)

        # ── Timeline (bottom) ─────────────────────────────────
        timeline_cbs = {
            "on_play": lambda: self._call("on_play"),
            "on_pause": lambda: self._call("on_pause"),
            "on_timeline_stop": lambda: self._call("on_timeline_stop"),
            "on_seek": lambda idx: self._call("on_seek", idx),
            "on_step_back": lambda: self._call("on_step_back"),
            "on_step_forward": lambda: self._call("on_step_forward"),
        }
        self._timeline = Timeline(self, callbacks=timeline_cbs)
        self._timeline.pack(fill="x")

    def _call(self, name, *args):
        """Safely invoke a callback by name."""
        cb = self._callbacks.get(name)
        if cb:
            cb(*args)

    # ── Toolbar ───────────────────────────────────────────────

    def _build_toolbar(self):
        toolbar = ctk.CTkFrame(self, fg_color=BG_SECONDARY, height=44, corner_radius=0)
        toolbar.pack(fill="x")
        toolbar.pack_propagate(False)

        btn_cfg = dict(
            font=(FONT_FAMILY, FONT_SMALL_SIZE),
            fg_color=BG_TERTIARY,
            hover_color=BG_ELEVATED,
            text_color=TEXT_PRIMARY,
            height=28,
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=BORDER_LIGHT,
        )

        # -- Back button --
        ctk.CTkButton(
            toolbar, text="\u2190  Back", width=70,
            command=lambda: self._call("on_back"), **btn_cfg,
        ).pack(side="left", padx=(PADDING, 4))

        self._separator(toolbar)

        # -- Undo / Redo --
        self._undo_btn = ctk.CTkButton(
            toolbar, text="\u21B6", width=28,
            command=lambda: self._call("on_undo"),
            **{**btn_cfg, "text_color": TEXT_DIM},
        )
        self._undo_btn.pack(side="left", padx=(2, 1))

        self._redo_btn = ctk.CTkButton(
            toolbar, text="\u21B7", width=28,
            command=lambda: self._call("on_redo"),
            **{**btn_cfg, "text_color": TEXT_DIM},
        )
        self._redo_btn.pack(side="left", padx=(1, 2))

        self._separator(toolbar)

        # -- Filter type selector --
        self._filter_var = ctk.StringVar(value="Savitzky-Golay")
        self._filter_menu = ctk.CTkOptionMenu(
            toolbar,
            variable=self._filter_var,
            values=["Savitzky-Golay", "Butterworth"],
            command=self._on_filter_type_changed,
            fg_color=BG_TERTIARY,
            button_color=BG_ELEVATED,
            button_hover_color=BG_HIGHLIGHT,
            dropdown_fg_color=BG_TERTIARY,
            dropdown_hover_color=BG_ELEVATED,
            text_color=TEXT_PRIMARY,
            font=(FONT_FAMILY, FONT_TINY_SIZE),
            width=110, height=24,
            corner_radius=CORNER_RADIUS,
        )
        self._filter_menu.pack(side="left", padx=2)

        # -- Apply Filter --
        ctk.CTkButton(
            toolbar, text="Apply", width=55,
            command=self._on_filter, **btn_cfg,
        ).pack(side="left", padx=2)

        # -- Strength slider (inline) --
        strength_frame = ctk.CTkFrame(toolbar, fg_color="transparent")
        strength_frame.pack(side="left", padx=(2, 4))

        ctk.CTkLabel(
            strength_frame, text="W:",
            font=(FONT_FAMILY, FONT_TINY_SIZE), text_color=TEXT_DIM,
        ).pack(side="left")

        self._strength_var = ctk.IntVar(value=7)
        ctk.CTkSlider(
            strength_frame,
            from_=3, to=15,
            number_of_steps=6,
            variable=self._strength_var,
            fg_color=BG_ELEVATED,
            progress_color=ACCENT_MUTED,
            button_color=TEXT_SECONDARY,
            button_hover_color=TEXT_PRIMARY,
            height=14, width=70,
            command=self._on_strength_changed,
        ).pack(side="left")

        self._strength_label = ctk.CTkLabel(
            strength_frame, text="7", width=20,
            font=(FONT_FAMILY, FONT_TINY_SIZE), text_color=TEXT_SECONDARY,
        )
        self._strength_label.pack(side="left", padx=(2, 0))

        self._separator(toolbar)

        # -- Fix Flips --
        ctk.CTkButton(
            toolbar, text="Fix Flips", width=70,
            command=lambda: self._call("on_fix_flips"), **btn_cfg,
        ).pack(side="left", padx=2)

        # -- Remove Spikes --
        ctk.CTkButton(
            toolbar, text="Rm Spikes", width=75,
            command=lambda: self._call("on_remove_outliers"), **btn_cfg,
        ).pack(side="left", padx=2)

        # -- Clean Low Conf --
        ctk.CTkButton(
            toolbar, text="Clean", width=55,
            command=lambda: self._call("on_clean_visibility"), **btn_cfg,
        ).pack(side="left", padx=2)

        # -- Fix Proportions --
        ctk.CTkButton(
            toolbar, text="Fix Props", width=70,
            command=lambda: self._call("on_enforce_bones"), **btn_cfg,
        ).pack(side="left", padx=2)

        self._separator(toolbar)

        # -- Save Session --
        ctk.CTkButton(
            toolbar, text="Save", width=50,
            command=self._on_save, **btn_cfg,
        ).pack(side="left", padx=2)

        # -- Export dropdown --
        self._export_var = ctk.StringVar(value="Export BVH")
        self._export_menu = ctk.CTkOptionMenu(
            toolbar,
            variable=self._export_var,
            values=["Export BVH", "Export CSV"],
            command=self._on_export_selected,
            fg_color=ACCENT_DIM,
            button_color=ACCENT_HOVER,
            button_hover_color=ACCENT_HOVER,
            dropdown_fg_color=BG_TERTIARY,
            dropdown_hover_color=BG_ELEVATED,
            text_color="#FFFFFF",
            font=(FONT_FAMILY, FONT_SMALL_SIZE),
            width=110, height=28,
            corner_radius=CORNER_RADIUS,
        )
        self._export_menu.pack(side="left", padx=2)

        self._separator(toolbar)

        # -- Ghost toggle --
        self._ghost_btn = ctk.CTkButton(
            toolbar, text="Ghost", width=50,
            command=self._on_toggle_ghost,
            **{**btn_cfg, "text_color": TEXT_DIM},
        )
        self._ghost_btn.pack(side="left", padx=2)

        # -- L/R Color toggle --
        self._lr_btn = ctk.CTkButton(
            toolbar, text="L/R", width=40,
            command=self._on_toggle_lr_colors,
            **{**btn_cfg, "text_color": TEXT_DIM},
        )
        self._lr_btn.pack(side="left", padx=2)

        # -- Status (right-aligned) --
        self._status_label = ctk.CTkLabel(
            toolbar, text="Ready",
            font=(FONT_FAMILY, FONT_TINY_SIZE), text_color=TEXT_DIM,
        )
        self._status_label.pack(side="right", padx=PADDING)

        # Bottom border
        ctk.CTkFrame(self, fg_color=BORDER, height=1, corner_radius=0).pack(fill="x")

    @staticmethod
    def _separator(parent):
        ctk.CTkFrame(parent, fg_color=BORDER, width=1).pack(
            side="left", fill="y", padx=4, pady=8
        )

    # ── Internal callbacks ─────────────────────────────────────

    def _on_filter_type_changed(self, choice):
        self._filter_type = "butterworth" if "Butter" in choice else "savgol"

    def _on_filter(self):
        window = int(self._strength_var.get())
        if window % 2 == 0:
            window += 1
        self._call("on_filter", self._filter_type, window)

    def _on_strength_changed(self, value):
        v = int(float(value))
        if v % 2 == 0:
            v += 1
        self._strength_label.configure(text=str(v))

    def _on_save(self):
        filepath = filedialog.asksaveasfilename(
            defaultextension=".zeniq",
            filetypes=[("ZENIQ session", "*.zeniq"), ("All files", "*.*")],
            title="Save Session",
            initialfile="session.zeniq",
        )
        if filepath:
            self._call("on_save_session", filepath)

    def _on_export_selected(self, choice):
        if "CSV" in choice:
            filepath = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
                title="Export Motion Capture as CSV",
                initialfile="zeniq_capture.csv",
            )
            if filepath:
                self._call("on_export_csv", filepath)
        else:
            filepath = filedialog.asksaveasfilename(
                defaultextension=".bvh",
                filetypes=[("BVH files", "*.bvh"), ("All files", "*.*")],
                title="Export Motion Capture as BVH",
                initialfile="zeniq_capture.bvh",
            )
            if filepath:
                self._call("on_export", filepath)
        # Reset to default text
        self._export_var.set("Export BVH")

    def _on_toggle_ghost(self):
        self._ghost_enabled = not self._ghost_enabled
        if self._ghost_enabled:
            self._ghost_btn.configure(
                fg_color=ACCENT_DIM, text_color="#FFFFFF", border_color=ACCENT_DIM,
            )
        else:
            self._ghost_btn.configure(
                fg_color=BG_TERTIARY, text_color=TEXT_DIM, border_color=BORDER_LIGHT,
            )
        self._call("on_ghost_changed", self._ghost_enabled)

    def _on_toggle_lr_colors(self):
        self._lr_colors_enabled = not self._lr_colors_enabled
        if self._lr_colors_enabled:
            self._lr_btn.configure(
                fg_color=ACCENT_DIM, text_color="#FFFFFF", border_color=ACCENT_DIM,
            )
        else:
            self._lr_btn.configure(
                fg_color=BG_TERTIARY, text_color=TEXT_DIM, border_color=BORDER_LIGHT,
            )
        self._call("on_lr_colors_changed", self._lr_colors_enabled)

    # ── Public API ─────────────────────────────────────────────

    @property
    def ghost_enabled(self) -> bool:
        return self._ghost_enabled

    @property
    def lr_colors_enabled(self) -> bool:
        return self._lr_colors_enabled

    @property
    def viewport(self) -> Viewport3D:
        return self._viewport

    @property
    def timeline(self) -> Timeline:
        return self._timeline

    def set_status(self, text: str, success: bool = True):
        color = SUCCESS if success else TEXT_DIM
        self._status_label.configure(text=text, text_color=color)

    def update_undo_redo(self, can_undo: bool, can_redo: bool):
        """Update undo/redo button appearance based on history state."""
        self._undo_btn.configure(
            text_color=TEXT_PRIMARY if can_undo else TEXT_DIM,
        )
        self._redo_btn.configure(
            text_color=TEXT_PRIMARY if can_redo else TEXT_DIM,
        )
