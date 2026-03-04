import customtkinter as ctk
from PIL import Image, ImageTk, ImageDraw, ImageFont
import numpy as np
import cv2
import time
from app.ui.theme import (
    BG_DARK, BG_DARKEST, BG_SECONDARY, BG_TERTIARY,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_DIM,
    ACCENT, BORDER, DANGER,
    CORNER_RADIUS, FONT_FAMILY, FONT_BODY_SIZE, FONT_SMALL_SIZE, FONT_TINY_SIZE,
    PADDING, PADDING_SMALL,
)


class VideoPanel(ctk.CTkFrame):
    """Professional viewport for live video feed with HUD overlay."""

    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color=BG_DARKEST, corner_radius=0, **kwargs)

        self._photo = None
        self._recording = False
        self._rec_blink = True
        self._fps_text = ""
        self._res_text = ""

        # Viewport header bar
        self._header = ctk.CTkFrame(self, fg_color=BG_SECONDARY, height=28, corner_radius=0)
        self._header.pack(fill="x")
        self._header.pack_propagate(False)

        ctk.CTkLabel(
            self._header,
            text="  VIEWPORT",
            font=(FONT_FAMILY, FONT_TINY_SIZE, "bold"),
            text_color=TEXT_SECONDARY,
        ).pack(side="left", padx=4)

        self._viewport_info = ctk.CTkLabel(
            self._header,
            text="",
            font=(FONT_FAMILY, FONT_TINY_SIZE),
            text_color=TEXT_DIM,
        )
        self._viewport_info.pack(side="right", padx=8)

        # Thin separator
        ctk.CTkFrame(self, fg_color=BORDER, height=1, corner_radius=0).pack(fill="x")

        # Video canvas area
        self._canvas_frame = ctk.CTkFrame(self, fg_color=BG_DARKEST, corner_radius=0)
        self._canvas_frame.pack(fill="both", expand=True)

        self._label = ctk.CTkLabel(
            self._canvas_frame,
            text="",
            fg_color=BG_DARKEST,
            corner_radius=0,
        )
        self._label.pack(fill="both", expand=True)

        # Placeholder
        self._placeholder_frame = ctk.CTkFrame(self._label, fg_color="transparent")
        self._placeholder_frame.place(relx=0.5, rely=0.5, anchor="center")

        self._ph_icon = ctk.CTkLabel(
            self._placeholder_frame,
            text="",
            font=(FONT_FAMILY, 32),
            text_color=TEXT_DIM,
        )
        self._ph_icon.pack()

        self._ph_title = ctk.CTkLabel(
            self._placeholder_frame,
            text="No Camera Connected",
            font=(FONT_FAMILY, FONT_BODY_SIZE),
            text_color=TEXT_SECONDARY,
        )
        self._ph_title.pack(pady=(4, 2))

        self._ph_hint = ctk.CTkLabel(
            self._placeholder_frame,
            text="Select a camera and click Start to begin capture",
            font=(FONT_FAMILY, FONT_TINY_SIZE),
            text_color=TEXT_DIM,
        )
        self._ph_hint.pack()

        self._showing_placeholder = True

    def update_frame(self, frame: np.ndarray):
        """Update the displayed frame (BGR numpy array from OpenCV)."""
        if frame is None:
            if not self._showing_placeholder:
                self.show_placeholder()
            return

        if self._showing_placeholder:
            self._placeholder_frame.place_forget()
            self._showing_placeholder = False

        panel_w = self._label.winfo_width()
        panel_h = self._label.winfo_height()
        if panel_w < 10 or panel_h < 10:
            return

        h, w = frame.shape[:2]
        self._res_text = f"{w}x{h}"

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb)

        img_w, img_h = img.size
        scale = min(panel_w / img_w, panel_h / img_h)
        new_w = max(1, int(img_w * scale))
        new_h = max(1, int(img_h * scale))
        img = img.resize((new_w, new_h), Image.LANCZOS)

        self._photo = ImageTk.PhotoImage(img)
        self._label.configure(image=self._photo, text="")

    def set_viewport_info(self, fps: float, recording: bool):
        """Update the viewport header info."""
        parts = []
        if self._res_text:
            parts.append(self._res_text)
        if fps > 0:
            parts.append(f"{fps:.0f} FPS")
        if recording:
            parts.append("REC")

        self._viewport_info.configure(text="  |  ".join(parts))

    def show_placeholder(self):
        """Show the 'no camera' placeholder."""
        self._label.configure(image=None, text="")
        self._placeholder_frame.place(relx=0.5, rely=0.5, anchor="center")
        self._showing_placeholder = True
        self._viewport_info.configure(text="")
