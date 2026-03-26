import os
import time
import customtkinter as ctk

from app.ui.theme import (
    BG_DARK, BG_DARKEST, BG_SECONDARY, BG_TERTIARY, BG_ELEVATED,
    ACCENT, ACCENT_DIM,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_DIM,
    BORDER, BORDER_LIGHT,
    SUCCESS, DANGER, WARNING,
    FONT_FAMILY, FONT_TITLE_SIZE, FONT_HEADING_SIZE, FONT_SUBHEADING_SIZE,
    FONT_BODY_SIZE, FONT_SMALL_SIZE, FONT_TINY_SIZE,
    PADDING, PADDING_SMALL, CORNER_RADIUS,
    APP_NAME, APP_SUBTITLE, APP_VERSION,
    WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT, VIDEO_FPS,
)
from app.ui.video_panel import VideoPanel
from app.ui.control_panel import ControlPanel
from app.core.capture import WebcamCapture
from app.core.tracker import PoseTracker
from app.core.smoother import LandmarkSmoother
from app.core.recorder import MotionRecorder, RecorderState
from app.export.bvh_exporter import BVHExporter


class MainWindow(ctk.CTk):
    """ZENIQ main application window."""

    def __init__(self):
        super().__init__()

        # ── Window config ────────────────────────────────────────
        self.title(f"{APP_NAME} {APP_SUBTITLE}")
        self.minsize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)
        self.geometry("1280x780")
        self.configure(fg_color=BG_DARK)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        # ── Core components ──────────────────────────────────────
        self._capture = WebcamCapture()
        self._tracker = PoseTracker()
        self._smoother = LandmarkSmoother()
        self._pose_smoother = LandmarkSmoother()
        self._hand_l_smoother = LandmarkSmoother()
        self._hand_r_smoother = LandmarkSmoother()
        self._recorder = MotionRecorder()
        self._exporter = BVHExporter()

        self._camera_active = False
        self._smoothing_enabled = True
        self._fps_counter = _FPSCounter()

        # ── Build UI ─────────────────────────────────────────────
        self._build_titlebar()
        self._build_main_area()
        self._build_status_bar()

        # ── Detect cameras ───────────────────────────────────────
        self._detect_cameras()

        # ── Window close handler ─────────────────────────────────
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # ── Start update loop ────────────────────────────────────
        self._update_loop()

    def _build_titlebar(self):
        """Slim application title bar."""
        bar = ctk.CTkFrame(self, fg_color=BG_DARKEST, height=36, corner_radius=0)
        bar.pack(fill="x")
        bar.pack_propagate(False)

        # App identity - left side
        identity = ctk.CTkFrame(bar, fg_color="transparent")
        identity.pack(side="left", padx=PADDING)

        ctk.CTkLabel(
            identity,
            text=APP_NAME,
            font=(FONT_FAMILY, FONT_TITLE_SIZE, "bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        ctk.CTkLabel(
            identity,
            text=f"  {APP_SUBTITLE}",
            font=(FONT_FAMILY, FONT_SMALL_SIZE),
            text_color=TEXT_DIM,
        ).pack(side="left", padx=(2, 0))

        # Version - right side
        ctk.CTkLabel(
            bar,
            text=f"v{APP_VERSION}",
            font=(FONT_FAMILY, FONT_TINY_SIZE),
            text_color=TEXT_DIM,
        ).pack(side="right", padx=PADDING)

        # Separator
        ctk.CTkFrame(self, fg_color=BORDER, height=1, corner_radius=0).pack(fill="x")

    def _build_main_area(self):
        main = ctk.CTkFrame(self, fg_color=BG_DARK, corner_radius=0)
        main.pack(fill="both", expand=True)

        # Video panel (left, expandable)
        self._video_panel = VideoPanel(main)
        self._video_panel.pack(side="left", fill="both", expand=True)

        # Thin separator
        ctk.CTkFrame(main, fg_color=BORDER, width=1, corner_radius=0).pack(side="left", fill="y")

        # Control panel (right, fixed width)
        callbacks = {
            "on_camera_change": self._on_camera_change,
            "on_camera_toggle": self._on_camera_toggle,
            "on_rec": self._on_rec,
            "on_stop": self._on_stop,
            "on_tracking_changed": self._on_tracking_changed,
            "on_confidence_changed": self._on_confidence_changed,
            "on_export": self._on_export,
        }
        self._control_panel = ControlPanel(main, callbacks=callbacks)
        self._control_panel.pack(side="right", fill="y")

    def _build_status_bar(self):
        # Top border
        ctk.CTkFrame(self, fg_color=BORDER, height=1, corner_radius=0).pack(fill="x", side="bottom")

        bar = ctk.CTkFrame(self, fg_color=BG_DARKEST, height=24, corner_radius=0)
        bar.pack(fill="x", side="bottom")
        bar.pack_propagate(False)

        self._status_label = ctk.CTkLabel(
            bar,
            text="Ready",
            font=(FONT_FAMILY, FONT_TINY_SIZE),
            text_color=TEXT_SECONDARY,
        )
        self._status_label.pack(side="left", padx=PADDING)

        self._tracking_label = ctk.CTkLabel(
            bar,
            text="",
            font=(FONT_FAMILY, FONT_TINY_SIZE),
            text_color=TEXT_DIM,
        )
        self._tracking_label.pack(side="right", padx=PADDING)

        self._fps_label = ctk.CTkLabel(
            bar,
            text="",
            font=(FONT_FAMILY, FONT_TINY_SIZE),
            text_color=TEXT_DIM,
        )
        self._fps_label.pack(side="right", padx=(0, PADDING))

    # ── Camera detection ─────────────────────────────────────────

    def _detect_cameras(self):
        cameras = WebcamCapture.list_cameras()
        self._control_panel.set_camera_list(cameras if cameras else [0])

    # ── Main update loop ─────────────────────────────────────────

    def _update_loop(self):
        if self._camera_active:
            frame = self._capture.read()
            if frame is not None:
                timestamp = time.time()
                result = self._tracker.process(frame, timestamp)

                # Smoothing
                if self._smoothing_enabled:
                    if result.pose_landmarks:
                        self._pose_smoother.smooth(result.pose_landmarks, timestamp)
                    if result.left_hand_landmarks:
                        self._hand_l_smoother.smooth(result.left_hand_landmarks, timestamp)
                    if result.right_hand_landmarks:
                        self._hand_r_smoother.smooth(result.right_hand_landmarks, timestamp)

                # Draw skeleton
                frame = self._tracker.draw(frame, result)

                # Recording
                is_recording = self._recorder.state == RecorderState.RECORDING
                if is_recording:
                    self._recorder.add_frame(result)
                    self._control_panel.update_recording_stats(
                        self._recorder.elapsed_time,
                        self._recorder.frame_count,
                    )

                # FPS
                self._fps_counter.tick()
                fps = self._fps_counter.fps
                self._fps_label.configure(text=f"{fps:.0f} fps")

                # Update viewport info
                self._video_panel.set_viewport_info(fps, is_recording)
                self._video_panel.update_frame(frame)

                # Tracking status in status bar
                parts = []
                if result.pose_landmarks:
                    parts.append("Body")
                if result.left_hand_landmarks or result.right_hand_landmarks:
                    parts.append("Hands")
                if result.face_landmarks:
                    parts.append("Face")

                if parts:
                    self._tracking_label.configure(
                        text=" + ".join(parts),
                        text_color=SUCCESS,
                    )
                else:
                    self._tracking_label.configure(
                        text="No subject",
                        text_color=TEXT_DIM,
                    )
            else:
                pass

        interval = max(1, int(1000 / VIDEO_FPS))
        self.after(interval, self._update_loop)

    # ── Callbacks ────────────────────────────────────────────────

    def _on_camera_change(self, index: int):
        if self._camera_active:
            self._capture.set_camera(index)

    def _on_camera_toggle(self):
        if self._camera_active:
            self._capture.stop()
            self._camera_active = False
            self._control_panel.set_camera_active(False)
            self._status_label.configure(text="Camera stopped", text_color=TEXT_SECONDARY)
            self._tracking_label.configure(text="", text_color=TEXT_DIM)
            self._fps_label.configure(text="")
            self._video_panel.show_placeholder()
        else:
            try:
                idx_str = self._control_panel.camera_var.get()
                idx = int(idx_str.replace("Camera ", "").replace("No camera found", "0"))
                self._capture = WebcamCapture(camera_index=idx)
                self._capture.start()
                self._camera_active = True
                self._control_panel.set_camera_active(True)
                self._status_label.configure(text="Camera active", text_color=SUCCESS)
                self._pose_smoother.reset()
                self._hand_l_smoother.reset()
                self._hand_r_smoother.reset()
            except RuntimeError as e:
                self._status_label.configure(text=str(e), text_color=DANGER)

    def _on_rec(self):
        if not self._camera_active:
            self._status_label.configure(text="Start camera first", text_color=WARNING)
            return
        self._recorder.start()
        self._control_panel.set_recording(True)
        self._control_panel.set_export_enabled(False)
        self._status_label.configure(text="Recording", text_color=DANGER)

    def _on_stop(self):
        self._recorder.stop()
        self._control_panel.set_recording(False)
        self._control_panel.set_export_enabled(self._recorder.has_data())
        fc = self._recorder.frame_count
        self._status_label.configure(text=f"Captured {fc} frames", text_color=TEXT_PRIMARY)

    def _on_tracking_changed(self, body: bool, hands: bool, face: bool, smooth: bool):
        self._tracker.show_body = body
        self._tracker.show_hands = hands
        self._tracker.show_face = face
        self._smoothing_enabled = smooth
        if not smooth:
            self._pose_smoother.reset()
            self._hand_l_smoother.reset()
            self._hand_r_smoother.reset()

    def _on_confidence_changed(self, value: float):
        self._tracker.update_confidence(value, value)

    def _on_export(self, filepath: str):
        frames = self._recorder.get_frames()
        if not frames:
            self._control_panel.set_export_status("No data to export", success=False)
            return

        self._status_label.configure(text="Exporting...", text_color=WARNING)
        self.update_idletasks()

        success = self._exporter.export(frames, filepath)
        if success:
            filename = os.path.basename(filepath)
            self._control_panel.set_export_status(f"Saved: {filename}", success=True)
            self._status_label.configure(text=f"Exported {filename}", text_color=SUCCESS)
        else:
            self._control_panel.set_export_status("Export failed", success=False)
            self._status_label.configure(text="Export failed", text_color=DANGER)

    def _on_close(self):
        self._camera_active = False
        self._capture.stop()
        self._tracker.close()
        self.destroy()


# ── Helpers ──────────────────────────────────────────────────────

class _FPSCounter:
    """Simple FPS counter using a rolling window."""

    def __init__(self, window: int = 30):
        self._times: list[float] = []
        self._window = window

    def tick(self):
        self._times.append(time.time())
        if len(self._times) > self._window:
            self._times.pop(0)

    @property
    def fps(self) -> float:
        if len(self._times) < 2:
            return 0.0
        elapsed = self._times[-1] - self._times[0]
        if elapsed <= 0:
            return 0.0
        return (len(self._times) - 1) / elapsed
