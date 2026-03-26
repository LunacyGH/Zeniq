"""Modal progress dialog for long-running operations."""

import customtkinter as ctk
from app.ui.theme import (
    BG_DARK, BG_SECONDARY, BG_TERTIARY,
    ACCENT, ACCENT_MUTED,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_DIM,
    BORDER,
    FONT_FAMILY, FONT_SMALL_SIZE, FONT_TINY_SIZE,
    PADDING, CORNER_RADIUS,
)


class ProgressDialog(ctk.CTkToplevel):
    """Modal progress dialog shown during long operations."""

    def __init__(self, master, title="Processing...", total=100):
        super().__init__(master)
        self.title(title)
        self.geometry("360x130")
        self.resizable(False, False)
        self.configure(fg_color=BG_DARK)
        self.transient(master)
        self.grab_set()

        self._cancelled = False
        self._total = max(1, total)

        # Center on parent
        self.update_idletasks()
        pw = master.winfo_width()
        ph = master.winfo_height()
        px = master.winfo_x()
        py = master.winfo_y()
        x = px + (pw - 360) // 2
        y = py + (ph - 130) // 2
        self.geometry(f"+{x}+{y}")

        # Content
        frame = ctk.CTkFrame(self, fg_color=BG_SECONDARY, corner_radius=CORNER_RADIUS)
        frame.pack(fill="both", expand=True, padx=PADDING, pady=PADDING)

        self._label = ctk.CTkLabel(
            frame, text=title,
            font=(FONT_FAMILY, FONT_SMALL_SIZE), text_color=TEXT_PRIMARY,
        )
        self._label.pack(padx=PADDING, pady=(PADDING, 4))

        self._progress = ctk.CTkProgressBar(
            frame, width=300, height=14,
            fg_color=BG_TERTIARY, progress_color=ACCENT,
            corner_radius=4,
        )
        self._progress.pack(padx=PADDING)
        self._progress.set(0)

        bottom = ctk.CTkFrame(frame, fg_color="transparent")
        bottom.pack(fill="x", padx=PADDING, pady=(4, PADDING))

        self._pct_label = ctk.CTkLabel(
            bottom, text="0%",
            font=(FONT_FAMILY, FONT_TINY_SIZE), text_color=TEXT_SECONDARY,
        )
        self._pct_label.pack(side="left")

        ctk.CTkButton(
            bottom, text="Cancel", width=60, height=24,
            font=(FONT_FAMILY, FONT_TINY_SIZE),
            fg_color=BG_TERTIARY, hover_color=BG_DARK,
            text_color=TEXT_SECONDARY,
            corner_radius=CORNER_RADIUS,
            command=self._on_cancel,
        ).pack(side="right")

        self.protocol("WM_DELETE_WINDOW", self._on_cancel)

    def update_progress(self, current, text=None):
        """Update progress bar. Call from main thread."""
        pct = min(1.0, current / self._total)
        self._progress.set(pct)
        self._pct_label.configure(text=f"{int(pct * 100)}%")
        if text:
            self._label.configure(text=text)
        self.update_idletasks()

    @property
    def cancelled(self):
        return self._cancelled

    def _on_cancel(self):
        self._cancelled = True

    def close(self):
        self.grab_release()
        self.destroy()
