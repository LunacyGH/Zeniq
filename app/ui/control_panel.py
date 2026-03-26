import customtkinter as ctk
from tkinter import filedialog
from app.ui.theme import (
    BG_DARKEST, BG_SECONDARY, BG_TERTIARY, BG_ELEVATED, BG_HIGHLIGHT,
    ACCENT, ACCENT_HOVER, ACCENT_DIM, ACCENT_MUTED,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_DIM,
    BORDER, BORDER_LIGHT,
    SUCCESS, DANGER, DANGER_HOVER, WARNING,
    FONT_FAMILY, FONT_SMALL_SIZE, FONT_TINY_SIZE,
    SIDEBAR_WIDTH, PADDING, PADDING_SMALL, PADDING_TINY,
    CORNER_RADIUS, BUTTON_HEIGHT, SECTION_GAP,
)


class _SectionHeader(ctk.CTkFrame):
    """Flat section header with thin bottom border - like Blender properties."""

    def __init__(self, master, title: str, **kwargs):
        super().__init__(master, fg_color="transparent", height=28, **kwargs)
        self.pack_propagate(False)

        ctk.CTkLabel(
            self,
            text=title.upper(),
            font=(FONT_FAMILY, FONT_TINY_SIZE, "bold"),
            text_color=TEXT_SECONDARY,
            anchor="w",
        ).pack(side="left", padx=PADDING)


class _PropRow(ctk.CTkFrame):
    """A label:value row for property display."""

    def __init__(self, master, label: str, **kwargs):
        super().__init__(master, fg_color="transparent", height=26, **kwargs)
        self.pack_propagate(False)

        ctk.CTkLabel(
            self,
            text=label,
            font=(FONT_FAMILY, FONT_SMALL_SIZE),
            text_color=TEXT_SECONDARY,
            width=90,
            anchor="w",
        ).pack(side="left", padx=(PADDING, 0))

        self._value_frame = ctk.CTkFrame(self, fg_color="transparent")
        self._value_frame.pack(side="left", fill="x", expand=True, padx=(0, PADDING))

    @property
    def value_area(self):
        return self._value_frame


class ControlPanel(ctk.CTkFrame):
    """Right-side properties panel - professional flat design."""

    def __init__(self, master, callbacks: dict, **kwargs):
        super().__init__(
            master,
            width=SIDEBAR_WIDTH,
            fg_color=BG_SECONDARY,
            corner_radius=0,
            **kwargs,
        )
        self.pack_propagate(False)

        self._callbacks = callbacks

        # Panel header
        header = ctk.CTkFrame(self, fg_color=BG_SECONDARY, height=28, corner_radius=0)
        header.pack(fill="x")
        header.pack_propagate(False)
        ctk.CTkLabel(
            header,
            text="  PROPERTIES",
            font=(FONT_FAMILY, FONT_TINY_SIZE, "bold"),
            text_color=TEXT_SECONDARY,
        ).pack(side="left", padx=4)

        ctk.CTkFrame(self, fg_color=BORDER, height=1, corner_radius=0).pack(fill="x")

        # Scrollable content
        self._scroll = ctk.CTkScrollableFrame(
            self,
            fg_color=BG_SECONDARY,
            scrollbar_button_color=BG_ELEVATED,
            scrollbar_button_hover_color=BG_HIGHLIGHT,
        )
        self._scroll.pack(fill="both", expand=True)

        self._build_camera_section()
        self._build_recording_section()
        self._build_tracking_section()
        self._build_export_section()

    # ── Camera ───────────────────────────────────────────────────

    def _build_camera_section(self):
        _SectionHeader(self._scroll, "Camera").pack(fill="x")
        ctk.CTkFrame(self._scroll, fg_color=BORDER, height=1, corner_radius=0).pack(fill="x")

        container = ctk.CTkFrame(self._scroll, fg_color="transparent")
        container.pack(fill="x", pady=PADDING_SMALL)

        # Source row
        row = _PropRow(container, "Source")
        row.pack(fill="x")

        self.camera_var = ctk.StringVar(value="Camera 0")
        self.camera_dropdown = ctk.CTkOptionMenu(
            row.value_area,
            variable=self.camera_var,
            values=["Camera 0"],
            fg_color=BG_TERTIARY,
            button_color=BG_ELEVATED,
            button_hover_color=BG_HIGHLIGHT,
            dropdown_fg_color=BG_TERTIARY,
            dropdown_hover_color=BG_ELEVATED,
            text_color=TEXT_PRIMARY,
            font=(FONT_FAMILY, FONT_SMALL_SIZE),
            height=24,
            corner_radius=CORNER_RADIUS,
            command=self._on_camera_changed,
        )
        self.camera_dropdown.pack(fill="x")

        # Camera toggle
        btn_row = ctk.CTkFrame(container, fg_color="transparent")
        btn_row.pack(fill="x", padx=PADDING, pady=(PADDING_SMALL, PADDING_TINY))

        self.camera_btn = ctk.CTkButton(
            btn_row,
            text="Start Camera",
            font=(FONT_FAMILY, FONT_SMALL_SIZE),
            fg_color=BG_TERTIARY,
            hover_color=BG_ELEVATED,
            text_color=TEXT_PRIMARY,
            height=BUTTON_HEIGHT,
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=BORDER_LIGHT,
            command=self._on_camera_toggle,
        )
        self.camera_btn.pack(fill="x")

        # Load Video / Load Session buttons
        load_row = ctk.CTkFrame(container, fg_color="transparent")
        load_row.pack(fill="x", padx=PADDING, pady=(PADDING_SMALL, 0))

        ctk.CTkButton(
            load_row,
            text="Load Video",
            font=(FONT_FAMILY, FONT_SMALL_SIZE),
            fg_color=BG_TERTIARY,
            hover_color=BG_ELEVATED,
            text_color=TEXT_PRIMARY,
            height=BUTTON_HEIGHT,
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=BORDER_LIGHT,
            command=self._on_load_video,
        ).pack(side="left", fill="x", expand=True, padx=(0, 2))

        ctk.CTkButton(
            load_row,
            text="Load Session",
            font=(FONT_FAMILY, FONT_SMALL_SIZE),
            fg_color=BG_TERTIARY,
            hover_color=BG_ELEVATED,
            text_color=TEXT_PRIMARY,
            height=BUTTON_HEIGHT,
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=BORDER_LIGHT,
            command=self._on_load_session,
        ).pack(side="left", fill="x", expand=True, padx=(2, 0))

    # ── Recording ────────────────────────────────────────────────

    def _build_recording_section(self):
        _SectionHeader(self._scroll, "Recording").pack(fill="x", pady=(SECTION_GAP, 0))
        ctk.CTkFrame(self._scroll, fg_color=BORDER, height=1, corner_radius=0).pack(fill="x")

        container = ctk.CTkFrame(self._scroll, fg_color="transparent")
        container.pack(fill="x", pady=PADDING_SMALL)

        # Transport controls
        transport = ctk.CTkFrame(container, fg_color="transparent")
        transport.pack(fill="x", padx=PADDING)

        self.rec_btn = ctk.CTkButton(
            transport,
            text="REC",
            font=(FONT_FAMILY, FONT_SMALL_SIZE, "bold"),
            fg_color=DANGER,
            hover_color=DANGER_HOVER,
            text_color="#FFFFFF",
            height=BUTTON_HEIGHT,
            width=80,
            corner_radius=CORNER_RADIUS,
            command=self._on_rec,
        )
        self.rec_btn.pack(side="left", padx=(0, 4))

        self.stop_btn = ctk.CTkButton(
            transport,
            text="STOP",
            font=(FONT_FAMILY, FONT_SMALL_SIZE),
            fg_color=BG_TERTIARY,
            hover_color=BG_ELEVATED,
            text_color=TEXT_DIM,
            height=BUTTON_HEIGHT,
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=BORDER_LIGHT,
            state="disabled",
            command=self._on_stop,
        )
        self.stop_btn.pack(side="left", fill="x", expand=True)

        # Stats display
        stats = ctk.CTkFrame(container, fg_color=BG_TERTIARY, corner_radius=CORNER_RADIUS)
        stats.pack(fill="x", padx=PADDING, pady=(PADDING_SMALL, 0))

        stats_inner = ctk.CTkFrame(stats, fg_color="transparent")
        stats_inner.pack(fill="x", padx=PADDING_SMALL, pady=PADDING_SMALL)

        # Time row
        time_row = ctk.CTkFrame(stats_inner, fg_color="transparent")
        time_row.pack(fill="x")
        ctk.CTkLabel(
            time_row, text="Duration",
            font=(FONT_FAMILY, FONT_TINY_SIZE), text_color=TEXT_DIM, anchor="w",
        ).pack(side="left")
        self.time_label = ctk.CTkLabel(
            time_row, text="00:00:00",
            font=(FONT_FAMILY, FONT_SMALL_SIZE), text_color=TEXT_SECONDARY, anchor="e",
        )
        self.time_label.pack(side="right")

        # Frames row
        frame_row = ctk.CTkFrame(stats_inner, fg_color="transparent")
        frame_row.pack(fill="x", pady=(2, 0))
        ctk.CTkLabel(
            frame_row, text="Frames",
            font=(FONT_FAMILY, FONT_TINY_SIZE), text_color=TEXT_DIM, anchor="w",
        ).pack(side="left")
        self.frames_label = ctk.CTkLabel(
            frame_row, text="0",
            font=(FONT_FAMILY, FONT_SMALL_SIZE), text_color=TEXT_SECONDARY, anchor="e",
        )
        self.frames_label.pack(side="right")

    # ── Tracking ─────────────────────────────────────────────────

    def _build_tracking_section(self):
        _SectionHeader(self._scroll, "Tracking").pack(fill="x", pady=(SECTION_GAP, 0))
        ctk.CTkFrame(self._scroll, fg_color=BORDER, height=1, corner_radius=0).pack(fill="x")

        container = ctk.CTkFrame(self._scroll, fg_color="transparent")
        container.pack(fill="x", pady=PADDING_SMALL)

        self.body_var = ctk.BooleanVar(value=True)
        self.hands_var = ctk.BooleanVar(value=True)
        self.face_var = ctk.BooleanVar(value=True)
        self.smooth_var = ctk.BooleanVar(value=True)

        checks_data = [
            ("Body Pose", self.body_var),
            ("Hand Tracking", self.hands_var),
            ("Face Mesh", self.face_var),
            ("Smoothing Filter", self.smooth_var),
        ]

        for label, var in checks_data:
            row = ctk.CTkFrame(container, fg_color="transparent", height=26)
            row.pack(fill="x")
            row.pack_propagate(False)

            ctk.CTkSwitch(
                row,
                text=label,
                variable=var,
                font=(FONT_FAMILY, FONT_SMALL_SIZE),
                text_color=TEXT_PRIMARY,
                fg_color=BG_ELEVATED,
                progress_color=ACCENT_DIM,
                button_color=TEXT_PRIMARY,
                button_hover_color=ACCENT_HOVER,
                width=40,
                height=18,
                switch_width=36,
                switch_height=18,
                command=self._on_tracking_changed,
            ).pack(side="left", padx=PADDING)

        # Confidence
        conf_row = _PropRow(container, "Confidence")
        conf_row.pack(fill="x", pady=(PADDING_SMALL, 0))

        self.confidence_var = ctk.DoubleVar(value=0.5)

        slider_row = ctk.CTkFrame(conf_row.value_area, fg_color="transparent")
        slider_row.pack(fill="x")

        self.confidence_slider = ctk.CTkSlider(
            slider_row,
            from_=0.1, to=1.0,
            variable=self.confidence_var,
            fg_color=BG_ELEVATED,
            progress_color=ACCENT_MUTED,
            button_color=TEXT_SECONDARY,
            button_hover_color=TEXT_PRIMARY,
            height=14,
            command=self._on_confidence_changed,
        )
        self.confidence_slider.pack(side="left", fill="x", expand=True)

        self.confidence_label = ctk.CTkLabel(
            slider_row, text="0.50", width=36,
            font=(FONT_FAMILY, FONT_TINY_SIZE), text_color=TEXT_SECONDARY,
        )
        self.confidence_label.pack(side="right", padx=(4, 0))

    # ── Export ───────────────────────────────────────────────────

    def _build_export_section(self):
        _SectionHeader(self._scroll, "Export").pack(fill="x", pady=(SECTION_GAP, 0))
        ctk.CTkFrame(self._scroll, fg_color=BORDER, height=1, corner_radius=0).pack(fill="x")

        container = ctk.CTkFrame(self._scroll, fg_color="transparent")
        container.pack(fill="x", pady=PADDING_SMALL)

        # Format label
        fmt_row = _PropRow(container, "Format")
        fmt_row.pack(fill="x")
        ctk.CTkLabel(
            fmt_row.value_area, text="BVH (Biovision Hierarchy)",
            font=(FONT_FAMILY, FONT_SMALL_SIZE), text_color=TEXT_PRIMARY, anchor="w",
        ).pack(side="left")

        # Export button
        btn_container = ctk.CTkFrame(container, fg_color="transparent")
        btn_container.pack(fill="x", padx=PADDING, pady=(PADDING_SMALL, PADDING_TINY))

        self.export_btn = ctk.CTkButton(
            btn_container,
            text="Export BVH",
            font=(FONT_FAMILY, FONT_SMALL_SIZE),
            fg_color=ACCENT_DIM,
            hover_color=ACCENT,
            text_color="#FFFFFF",
            height=BUTTON_HEIGHT,
            corner_radius=CORNER_RADIUS,
            state="disabled",
            command=self._on_export,
        )
        self.export_btn.pack(fill="x")

        self.export_status = ctk.CTkLabel(
            container, text="No recording available",
            font=(FONT_FAMILY, FONT_TINY_SIZE),
            text_color=TEXT_DIM,
        )
        self.export_status.pack(anchor="w", padx=PADDING, pady=(2, 0))

    # ── Callbacks ────────────────────────────────────────────────

    def _on_camera_changed(self, choice: str):
        idx = int(choice.replace("Camera ", ""))
        if "on_camera_change" in self._callbacks:
            self._callbacks["on_camera_change"](idx)

    def _on_camera_toggle(self):
        if "on_camera_toggle" in self._callbacks:
            self._callbacks["on_camera_toggle"]()

    def _on_rec(self):
        if "on_rec" in self._callbacks:
            self._callbacks["on_rec"]()

    def _on_stop(self):
        if "on_stop" in self._callbacks:
            self._callbacks["on_stop"]()

    def _on_tracking_changed(self):
        if "on_tracking_changed" in self._callbacks:
            self._callbacks["on_tracking_changed"](
                self.body_var.get(),
                self.hands_var.get(),
                self.face_var.get(),
                self.smooth_var.get(),
            )

    def _on_confidence_changed(self, value):
        self.confidence_label.configure(text=f"{value:.2f}")
        if "on_confidence_changed" in self._callbacks:
            self._callbacks["on_confidence_changed"](value)

    def _on_export(self):
        filepath = filedialog.asksaveasfilename(
            defaultextension=".bvh",
            filetypes=[("BVH files", "*.bvh"), ("All files", "*.*")],
            title="Export Motion Capture as BVH",
            initialfile="zeniq_capture.bvh",
        )
        if filepath and "on_export" in self._callbacks:
            self._callbacks["on_export"](filepath)

    def _on_load_video(self):
        filepath = filedialog.askopenfilename(
            filetypes=[
                ("Video files", "*.mp4 *.avi *.mov *.mkv *.wmv"),
                ("All files", "*.*"),
            ],
            title="Load Video for Motion Capture",
        )
        if filepath and "on_load_video" in self._callbacks:
            self._callbacks["on_load_video"](filepath)

    def _on_load_session(self):
        filepath = filedialog.askopenfilename(
            filetypes=[
                ("ZENIQ session", "*.zeniq"),
                ("All files", "*.*"),
            ],
            title="Load ZENIQ Session",
        )
        if filepath and "on_load_session" in self._callbacks:
            self._callbacks["on_load_session"](filepath)

    # ── UI State Updates ─────────────────────────────────────────

    def set_camera_list(self, cameras: list[int]):
        values = [f"Camera {i}" for i in cameras]
        if not values:
            values = ["No camera found"]
        self.camera_dropdown.configure(values=values)
        self.camera_var.set(values[0])

    def set_camera_active(self, active: bool):
        if active:
            self.camera_btn.configure(
                text="Stop Camera",
                fg_color=BG_TERTIARY,
                hover_color=DANGER_HOVER,
                text_color=DANGER,
                border_color=DANGER,
            )
        else:
            self.camera_btn.configure(
                text="Start Camera",
                fg_color=BG_TERTIARY,
                hover_color=BG_ELEVATED,
                text_color=TEXT_PRIMARY,
                border_color=BORDER_LIGHT,
            )

    def set_recording(self, recording: bool):
        if recording:
            self.rec_btn.configure(state="disabled", fg_color=BG_ELEVATED)
            self.stop_btn.configure(
                state="normal",
                fg_color=DANGER,
                hover_color=DANGER_HOVER,
                text_color="#FFFFFF",
                border_color=DANGER,
            )
            self.export_btn.configure(state="disabled")
        else:
            self.rec_btn.configure(state="normal", fg_color=DANGER)
            self.stop_btn.configure(
                state="disabled",
                fg_color=BG_TERTIARY,
                text_color=TEXT_DIM,
                border_color=BORDER_LIGHT,
            )

    def set_export_enabled(self, enabled: bool):
        self.export_btn.configure(state="normal" if enabled else "disabled")

    def update_recording_stats(self, elapsed: float, frame_count: int):
        h = int(elapsed // 3600)
        m = int((elapsed % 3600) // 60)
        s = int(elapsed % 60)
        self.time_label.configure(text=f"{h:02d}:{m:02d}:{s:02d}")
        self.frames_label.configure(text=f"{frame_count}")

    def set_export_status(self, text: str, success: bool = True):
        color = SUCCESS if success else DANGER
        self.export_status.configure(text=text, text_color=color)
