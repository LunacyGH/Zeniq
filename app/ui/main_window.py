import time
import threading
import customtkinter as ctk
from tkinter import messagebox
from app.ui.theme import (
    BG_DARK, BG_DARKEST,
    ACCENT,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_DIM,
    BORDER,
    SUCCESS, DANGER, WARNING,
    FONT_FAMILY, FONT_TITLE_SIZE, FONT_SMALL_SIZE, FONT_TINY_SIZE,
    PADDING,
    APP_NAME, APP_SUBTITLE, APP_VERSION,
    WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT, VIDEO_FPS,
)
from app.ui.video_panel import VideoPanel
from app.ui.editor_panel import EditorPanel
from app.ui.control_panel import ControlPanel
from app.ui.progress_dialog import ProgressDialog
from app.core.capture import WebcamCapture, VideoFileReader
from app.core.tracker import PoseTracker
from app.core.smoother import LandmarkSmoother
from app.core.recorder import MotionRecorder, RecorderState
from app.core.postprocessor import PostProcessor
from app.core.session import SessionManager
from app.core.history import HistoryManager
from app.export.bvh_exporter import BVHExporter
from app.export.csv_exporter import CSVExporter
from app.core.logger import setup_logging, get_logger

# Initialize logging
setup_logging()
_log = get_logger("main")

# ── Mode ──────────────────────────────────────────────────────────

_MODE_CAPTURE = "capture"
_MODE_EDITOR = "editor"


class MainWindow(ctk.CTk):
    """ZENIQ main application window."""

    def __init__(self):
        super().__init__()
        _log.info("Starting ZENIQ v%s", APP_VERSION)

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
        self._csv_exporter = CSVExporter()
        self._history = HistoryManager()

        self._camera_active = False
        self._smoothing_enabled = True
        self._fps_counter = _FPSCounter()
        self._session_dirty = False

        # ── Mode state ───────────────────────────────────────────
        self._mode = _MODE_CAPTURE
        self._playback_playing = False
        self._playback_frame_idx = 0
        self._playback_after_id = None

        # ── Build UI ─────────────────────────────────────────────
        self._build_titlebar()
        self._build_capture_screen()
        self._build_editor_screen()
        self._build_status_bar()

        # Start in capture mode (editor hidden)
        self._editor_panel.pack_forget()

        # ── Keyboard shortcuts ────────────────────────────────────
        self._bind_shortcuts()

        # ── Detect cameras ───────────────────────────────────────
        self._detect_cameras()

        # ── Window close handler ─────────────────────────────────
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # ── Start update loop ────────────────────────────────────
        self._update_loop()

    # ── Title bar ─────────────────────────────────────────────────

    def _build_titlebar(self):
        bar = ctk.CTkFrame(self, fg_color=BG_DARKEST, height=36, corner_radius=0)
        bar.pack(fill="x")
        bar.pack_propagate(False)

        identity = ctk.CTkFrame(bar, fg_color="transparent")
        identity.pack(side="left", padx=PADDING)

        ctk.CTkLabel(
            identity, text=APP_NAME,
            font=(FONT_FAMILY, FONT_TITLE_SIZE, "bold"), text_color=TEXT_PRIMARY,
        ).pack(side="left")

        ctk.CTkLabel(
            identity, text=f"  {APP_SUBTITLE}",
            font=(FONT_FAMILY, FONT_SMALL_SIZE), text_color=TEXT_DIM,
        ).pack(side="left", padx=(2, 0))

        ctk.CTkLabel(
            bar, text=f"v{APP_VERSION}",
            font=(FONT_FAMILY, FONT_TINY_SIZE), text_color=TEXT_DIM,
        ).pack(side="right", padx=PADDING)

        ctk.CTkFrame(self, fg_color=BORDER, height=1, corner_radius=0).pack(fill="x")

    # ── Capture screen (video + right panel) ──────────────────────

    def _build_capture_screen(self):
        self._capture_frame = ctk.CTkFrame(self, fg_color=BG_DARK, corner_radius=0)
        self._capture_frame.pack(fill="both", expand=True)

        self._video_panel = VideoPanel(self._capture_frame)
        self._video_panel.pack(side="left", fill="both", expand=True)

        ctk.CTkFrame(
            self._capture_frame, fg_color=BORDER, width=1, corner_radius=0
        ).pack(side="left", fill="y")

        callbacks = {
            "on_camera_change": self._on_camera_change,
            "on_camera_toggle": self._on_camera_toggle,
            "on_rec": self._on_rec,
            "on_stop": self._on_stop,
            "on_tracking_changed": self._on_tracking_changed,
            "on_confidence_changed": self._on_confidence_changed,
            "on_export": self._on_export,
            "on_load_video": self._on_load_video,
            "on_load_session": self._on_load_session,
        }
        self._control_panel = ControlPanel(self._capture_frame, callbacks=callbacks)
        self._control_panel.pack(side="right", fill="y")

    # ── Editor screen (toolbar + 3D + timeline) ──────────────────

    def _build_editor_screen(self):
        editor_callbacks = {
            "on_back": self._on_back_to_capture,
            "on_undo": self._on_undo,
            "on_redo": self._on_redo,
            "on_filter": self._on_filter,
            "on_fix_flips": self._on_fix_flips,
            "on_remove_outliers": self._on_remove_outliers,
            "on_clean_visibility": self._on_clean_visibility,
            "on_enforce_bones": self._on_enforce_bones,
            "on_save_session": self._on_save_session,
            "on_export": self._on_export,
            "on_export_csv": self._on_export_csv,
            "on_play": self._on_playback_play,
            "on_pause": self._on_playback_pause,
            "on_timeline_stop": self._on_playback_stop,
            "on_seek": self._on_playback_seek,
            "on_step_back": self._on_step_back,
            "on_step_forward": self._on_step_forward,
            "on_ghost_changed": self._on_ghost_changed,
            "on_lr_colors_changed": self._on_lr_colors_changed,
        }
        self._editor_panel = EditorPanel(self, callbacks=editor_callbacks)
        self._editor_panel.pack(fill="both", expand=True)

    # ── Status bar ────────────────────────────────────────────────

    def _build_status_bar(self):
        ctk.CTkFrame(self, fg_color=BORDER, height=1, corner_radius=0).pack(
            fill="x", side="bottom"
        )
        bar = ctk.CTkFrame(self, fg_color=BG_DARKEST, height=24, corner_radius=0)
        bar.pack(fill="x", side="bottom")
        bar.pack_propagate(False)

        self._status_label = ctk.CTkLabel(
            bar, text="Ready",
            font=(FONT_FAMILY, FONT_TINY_SIZE), text_color=TEXT_SECONDARY,
        )
        self._status_label.pack(side="left", padx=PADDING)

        self._tracking_label = ctk.CTkLabel(
            bar, text="",
            font=(FONT_FAMILY, FONT_TINY_SIZE), text_color=TEXT_DIM,
        )
        self._tracking_label.pack(side="right", padx=PADDING)

        self._fps_label = ctk.CTkLabel(
            bar, text="",
            font=(FONT_FAMILY, FONT_TINY_SIZE), text_color=TEXT_DIM,
        )
        self._fps_label.pack(side="right", padx=(0, PADDING))

    # ── Keyboard shortcuts ────────────────────────────────────────

    def _bind_shortcuts(self):
        self.bind("<space>", self._shortcut_play_pause)
        self.bind("<Left>", self._shortcut_step_back)
        self.bind("<Right>", self._shortcut_step_forward)
        self.bind("<Home>", self._shortcut_go_first)
        self.bind("<End>", self._shortcut_go_last)
        self.bind("<Control-z>", self._shortcut_undo)
        self.bind("<Control-y>", self._shortcut_redo)
        self.bind("<Control-s>", self._shortcut_save)
        self.bind("<Control-o>", self._shortcut_open)
        self.bind("<Escape>", self._shortcut_escape)
        self.bind("<g>", self._shortcut_ghost)

    def _shortcut_play_pause(self, event=None):
        if self._mode != _MODE_EDITOR:
            return
        if self._playback_playing:
            self._on_playback_pause()
            self._editor_panel.timeline.set_playing(False)
        else:
            self._on_playback_play()
            self._editor_panel.timeline.set_playing(True)

    def _shortcut_step_back(self, event=None):
        if self._mode == _MODE_EDITOR:
            self._on_step_back()

    def _shortcut_step_forward(self, event=None):
        if self._mode == _MODE_EDITOR:
            self._on_step_forward()

    def _shortcut_go_first(self, event=None):
        if self._mode == _MODE_EDITOR:
            self._on_playback_pause()
            self._playback_frame_idx = 0
            self._show_frame(0)

    def _shortcut_go_last(self, event=None):
        if self._mode == _MODE_EDITOR:
            self._on_playback_pause()
            total = self._recorder.total_frames
            if total > 0:
                self._playback_frame_idx = total - 1
                self._show_frame(total - 1)

    def _shortcut_undo(self, event=None):
        if self._mode == _MODE_EDITOR:
            self._on_undo()

    def _shortcut_redo(self, event=None):
        if self._mode == _MODE_EDITOR:
            self._on_redo()

    def _shortcut_save(self, event=None):
        if self._mode == _MODE_EDITOR:
            self._editor_panel._on_save()

    def _shortcut_open(self, event=None):
        self._control_panel._on_load_session()

    def _shortcut_escape(self, event=None):
        if self._mode == _MODE_EDITOR:
            self._switch_to_capture()

    def _shortcut_ghost(self, event=None):
        if self._mode == _MODE_EDITOR:
            self._editor_panel._on_toggle_ghost()

    # ── Mode switching ────────────────────────────────────────────

    def _switch_to_editor(self):
        if self._mode == _MODE_EDITOR:
            return
        self._mode = _MODE_EDITOR

        self._capture_frame.pack_forget()
        self._editor_panel.pack(fill="both", expand=True)

        total = self._recorder.total_frames
        fps = self._recorder.fps
        self._editor_panel.timeline.configure_range(total, fps)

        self._playback_frame_idx = 0
        self._show_frame(0)
        self._update_undo_redo_state()

        self._editor_panel.set_status(f"{total} frames recorded", success=True)
        self._status_label.configure(text=f"Editor - {total} frames", text_color=ACCENT)
        self._tracking_label.configure(text="Editor", text_color=ACCENT)
        self._fps_label.configure(text=f"{fps:.0f} fps (recorded)")

    def _switch_to_capture(self):
        if self._mode == _MODE_CAPTURE:
            return
        self._mode = _MODE_CAPTURE

        self._stop_playback()

        self._editor_panel.pack_forget()
        self._capture_frame.pack(fill="both", expand=True)

        self._status_label.configure(text="Capture mode", text_color=TEXT_SECONDARY)
        self._tracking_label.configure(text="", text_color=TEXT_DIM)
        self._fps_label.configure(text="")

        if not self._camera_active:
            self._video_panel.show_placeholder()

    # ── 3D frame display ──────────────────────────────────────────

    def _show_frame(self, index: int):
        frame_data = self._recorder.get_frame(index)
        if frame_data is None:
            return
        if frame_data.pose_world_landmarks:
            ghosts = None
            if self._editor_panel.ghost_enabled:
                ghosts = []
                for gi in range(1, 4):
                    gf = self._recorder.get_frame(index - gi)
                    if gf and gf.pose_world_landmarks:
                        ghosts.append((gf.pose_world_landmarks, gf.visibility))

            self._editor_panel.viewport.update_skeleton(
                frame_data.pose_world_landmarks,
                visibility=frame_data.visibility,
                ghosts=ghosts,
                lr_colors=self._editor_panel.lr_colors_enabled,
            )
            self._editor_panel.viewport.set_info(
                f"Frame {index + 1} / {self._recorder.total_frames}"
            )
        self._editor_panel.timeline.set_frame(index)

    # ── Playback ──────────────────────────────────────────────────

    def _on_playback_play(self):
        self._playback_playing = True
        self._playback_loop()

    def _on_playback_pause(self):
        self._playback_playing = False
        if self._playback_after_id is not None:
            self.after_cancel(self._playback_after_id)
            self._playback_after_id = None

    def _on_playback_stop(self):
        self._stop_playback()
        self._playback_frame_idx = 0
        self._show_frame(0)

    def _on_playback_seek(self, frame_idx: int):
        self._playback_frame_idx = frame_idx
        self._show_frame(frame_idx)

    def _on_step_back(self):
        self._on_playback_pause()
        if self._playback_frame_idx > 0:
            self._playback_frame_idx -= 1
        self._show_frame(self._playback_frame_idx)

    def _on_step_forward(self):
        self._on_playback_pause()
        total = self._recorder.total_frames
        if self._playback_frame_idx < total - 1:
            self._playback_frame_idx += 1
        self._show_frame(self._playback_frame_idx)

    def _on_ghost_changed(self, enabled: bool):
        self._show_frame(self._playback_frame_idx)

    def _on_lr_colors_changed(self, enabled: bool):
        self._show_frame(self._playback_frame_idx)

    def _stop_playback(self):
        self._playback_playing = False
        self._editor_panel.timeline.set_playing(False)
        if self._playback_after_id is not None:
            self.after_cancel(self._playback_after_id)
            self._playback_after_id = None

    def _playback_loop(self):
        if not self._playback_playing or self._mode != _MODE_EDITOR:
            return

        total = self._recorder.total_frames
        if total == 0:
            self._stop_playback()
            return

        self._show_frame(self._playback_frame_idx)

        self._playback_frame_idx += 1
        if self._playback_frame_idx >= total:
            if self._editor_panel.timeline.loop:
                self._playback_frame_idx = 0
            else:
                self._stop_playback()
                return

        fps = self._recorder.fps * self._editor_panel.timeline.speed
        interval = max(1, int(1000 / fps))
        self._playback_after_id = self.after(interval, self._playback_loop)

    # ── Camera ────────────────────────────────────────────────────

    def _detect_cameras(self):
        cameras = WebcamCapture.list_cameras()
        self._control_panel.set_camera_list(cameras if cameras else [0])

    # ── Main update loop ──────────────────────────────────────────

    def _update_loop(self):
        if self._camera_active and self._mode == _MODE_CAPTURE:
            frame = self._capture.read()
            if frame is not None:
                timestamp = time.time()
                result = self._tracker.process(frame, timestamp)

                if self._smoothing_enabled:
                    if result.pose_landmarks:
                        self._pose_smoother.smooth(result.pose_landmarks, timestamp)
                    if result.left_hand_landmarks:
                        self._hand_l_smoother.smooth(result.left_hand_landmarks, timestamp)
                    if result.right_hand_landmarks:
                        self._hand_r_smoother.smooth(result.right_hand_landmarks, timestamp)

                frame = self._tracker.draw(frame, result)

                is_recording = self._recorder.state == RecorderState.RECORDING
                if is_recording:
                    self._recorder.add_frame(result)
                    self._control_panel.update_recording_stats(
                        self._recorder.elapsed_time,
                        self._recorder.frame_count,
                    )

                self._fps_counter.tick()
                fps = self._fps_counter.fps
                self._fps_label.configure(text=f"{fps:.0f} fps")
                self._video_panel.set_viewport_info(fps, is_recording)
                self._video_panel.update_frame(frame)

                parts = []
                if result.pose_landmarks:
                    parts.append("Body")
                if result.left_hand_landmarks or result.right_hand_landmarks:
                    parts.append("Hands")
                if result.face_landmarks:
                    parts.append("Face")

                if parts:
                    self._tracking_label.configure(
                        text=" + ".join(parts), text_color=SUCCESS,
                    )
                else:
                    self._tracking_label.configure(
                        text="No subject", text_color=TEXT_DIM,
                    )

        interval = max(1, int(1000 / VIDEO_FPS))
        self.after(interval, self._update_loop)

    # ── Capture callbacks ─────────────────────────────────────────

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
            if self._mode == _MODE_EDITOR:
                self._switch_to_capture()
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
        if self._mode == _MODE_EDITOR:
            self._switch_to_capture()
        self._recorder.start()
        self._history.clear()
        self._session_dirty = False
        self._control_panel.set_recording(True)
        self._control_panel.set_export_enabled(False)
        self._status_label.configure(text="Recording", text_color=DANGER)

    def _on_stop(self):
        self._recorder.stop()
        self._control_panel.set_recording(False)
        self._control_panel.set_export_enabled(self._recorder.has_data())
        fc = self._recorder.frame_count
        self._status_label.configure(text=f"Captured {fc} frames", text_color=TEXT_PRIMARY)
        self._session_dirty = True

        if self._recorder.has_data():
            self._switch_to_editor()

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

    # ── Video file input ──────────────────────────────────────────

    def _on_load_video(self, filepath: str):
        _log.info("Loading video: %s", filepath)
        try:
            reader = VideoFileReader(filepath)
        except RuntimeError as e:
            self._status_label.configure(text=str(e), text_color=DANGER)
            return

        total = reader.total_frames
        if total == 0:
            self._status_label.configure(text="Empty video file", text_color=DANGER)
            reader.release()
            return

        # Stop camera if active
        if self._camera_active:
            self._capture.stop()
            self._camera_active = False
            self._control_panel.set_camera_active(False)

        if self._mode == _MODE_EDITOR:
            self._switch_to_capture()

        # Start recording
        self._recorder.start()
        self._history.clear()
        self._session_dirty = False

        filename = filepath.split("/")[-1].split("\\")[-1]

        # Process frames with progress dialog
        progress = ProgressDialog(self, title=f"Processing {filename}", total=total)

        def process_video():
            processed = 0
            fps = reader.fps
            while True:
                frame, idx = reader.read()
                if frame is None or progress.cancelled:
                    break

                timestamp = processed / fps if fps > 0 else processed / 30.0
                result = self._tracker.process(frame, timestamp)
                self._recorder.add_frame(result)
                processed += 1

                if processed % 5 == 0:
                    self.after(0, progress.update_progress, processed,
                              f"Processing frame {processed}/{total}")

            reader.release()
            self._recorder.stop()
            self.after(0, self._video_processing_done, progress, processed, filename)

        thread = threading.Thread(target=process_video, daemon=True)
        thread.start()

    def _video_processing_done(self, progress, processed, filename):
        progress.close()
        self._session_dirty = True
        self._control_panel.set_export_enabled(self._recorder.has_data())

        if self._recorder.has_data():
            self._status_label.configure(
                text=f"Processed {processed} frames from {filename}",
                text_color=SUCCESS,
            )
            self._switch_to_editor()
        else:
            self._status_label.configure(
                text="No frames processed", text_color=WARNING,
            )
        _log.info("Video processing complete: %d frames", processed)

    # ── Session save/load ─────────────────────────────────────────

    def _on_save_session(self, filepath: str):
        frames = self._recorder.get_frames()
        if not frames:
            self._editor_panel.set_status("No data to save", success=False)
            return

        self._editor_panel.set_status("Saving...", success=True)
        self._status_label.configure(text="Saving session...", text_color=WARNING)
        self.update_idletasks()

        success = SessionManager.save(frames, filepath, fps=self._recorder.fps)
        filename = filepath.split("/")[-1].split("\\")[-1]

        if success:
            self._session_dirty = False
            self._editor_panel.set_status(f"Saved: {filename}", success=True)
            self._status_label.configure(text=f"Session saved: {filename}", text_color=SUCCESS)
            _log.info("Session saved: %s (%d frames)", filepath, len(frames))
        else:
            self._editor_panel.set_status("Save failed", success=False)
            self._status_label.configure(text="Save failed", text_color=DANGER)

    def _on_load_session(self, filepath: str):
        _log.info("Loading session: %s", filepath)
        self._status_label.configure(text="Loading session...", text_color=WARNING)
        self.update_idletasks()

        frames, metadata = SessionManager.load(filepath)
        if frames is None:
            self._status_label.configure(text="Failed to load session", text_color=DANGER)
            return

        # Stop camera if active
        if self._camera_active:
            self._capture.stop()
            self._camera_active = False
            self._control_panel.set_camera_active(False)

        # Load into recorder
        self._recorder.load_session(frames, metadata)
        self._history.clear()
        self._session_dirty = False
        self._control_panel.set_export_enabled(True)

        filename = filepath.split("/")[-1].split("\\")[-1]
        self._status_label.configure(
            text=f"Loaded: {filename} ({len(frames)} frames)", text_color=SUCCESS,
        )
        _log.info("Session loaded: %d frames", len(frames))

        self._switch_to_editor()

    # ── Undo / Redo ───────────────────────────────────────────────

    def _on_undo(self):
        current = self._recorder.get_frames()
        restored = self._history.undo(current)
        if restored is not None:
            self._recorder.replace_frames(restored)
            self._show_frame(self._playback_frame_idx)
            self._editor_panel.set_status("Undone", success=True)
            self._status_label.configure(text="Undo", text_color=SUCCESS)
        self._update_undo_redo_state()

    def _on_redo(self):
        current = self._recorder.get_frames()
        restored = self._history.redo(current)
        if restored is not None:
            self._recorder.replace_frames(restored)
            self._show_frame(self._playback_frame_idx)
            self._editor_panel.set_status("Redone", success=True)
            self._status_label.configure(text="Redo", text_color=SUCCESS)
        self._update_undo_redo_state()

    def _update_undo_redo_state(self):
        self._editor_panel.update_undo_redo(
            self._history.can_undo, self._history.can_redo,
        )

    def _push_history(self):
        """Save current state to undo stack before modification."""
        self._history.push(self._recorder.get_frames())
        self._session_dirty = True

    # ── Export ─────────────────────────────────────────────────────

    def _on_export(self, filepath: str):
        frames = self._recorder.get_frames()
        if not frames:
            if self._mode == _MODE_EDITOR:
                self._editor_panel.set_status("No data to export", success=False)
            else:
                self._control_panel.set_export_status("No data to export", success=False)
            return

        self._status_label.configure(text="Exporting...", text_color=WARNING)
        self.update_idletasks()

        success = self._exporter.export(frames, filepath)
        filename = filepath.split("/")[-1].split("\\")[-1]

        if success:
            msg = f"Saved: {filename}"
            if self._mode == _MODE_EDITOR:
                self._editor_panel.set_status(msg, success=True)
            else:
                self._control_panel.set_export_status(msg, success=True)
            self._status_label.configure(text=f"Exported {filename}", text_color=SUCCESS)
            _log.info("BVH exported: %s", filepath)
        else:
            msg = "Export failed"
            if self._mode == _MODE_EDITOR:
                self._editor_panel.set_status(msg, success=False)
            else:
                self._control_panel.set_export_status(msg, success=False)
            self._status_label.configure(text=msg, text_color=DANGER)

    def _on_export_csv(self, filepath: str):
        frames = self._recorder.get_frames()
        if not frames:
            self._editor_panel.set_status("No data to export", success=False)
            return

        self._status_label.configure(text="Exporting CSV...", text_color=WARNING)
        self.update_idletasks()

        success = CSVExporter.export(frames, filepath)
        filename = filepath.split("/")[-1].split("\\")[-1]

        if success:
            self._editor_panel.set_status(f"Saved: {filename}", success=True)
            self._status_label.configure(text=f"Exported {filename}", text_color=SUCCESS)
            _log.info("CSV exported: %s", filepath)
        else:
            self._editor_panel.set_status("CSV export failed", success=False)
            self._status_label.configure(text="CSV export failed", text_color=DANGER)

    # ── Processing callbacks ──────────────────────────────────────

    def _on_filter(self, filter_type: str, window: int):
        frames = self._recorder.get_frames()
        if not frames:
            return

        self._push_history()

        if filter_type == "butterworth":
            self._editor_panel.set_status("Butterworth filter...", success=True)
            self._status_label.configure(text="Applying Butterworth filter...", text_color=WARNING)
            self.update_idletasks()
            cutoff = max(1.0, window * 0.8)
            processed = PostProcessor.butterworth_filter(frames, cutoff_freq=cutoff)
            self._recorder.replace_frames(processed)
            self._editor_panel.set_status(
                f"Butterworth ({len(processed)} frames, cutoff={cutoff:.1f}Hz)", success=True
            )
            self._status_label.configure(text="Butterworth filter applied", text_color=SUCCESS)
        else:
            self._editor_panel.set_status("Savitzky-Golay filter...", success=True)
            self._status_label.configure(text="Applying Savitzky-Golay filter...", text_color=WARNING)
            self.update_idletasks()
            processed = PostProcessor.filter_noise(frames, window=window)
            self._recorder.replace_frames(processed)
            self._editor_panel.set_status(
                f"Savitzky-Golay ({len(processed)} frames, w={window})", success=True
            )
            self._status_label.configure(text="Savitzky-Golay filter applied", text_color=SUCCESS)

        self._update_undo_redo_state()
        self._show_frame(self._playback_frame_idx)

    def _on_fix_flips(self):
        frames = self._recorder.get_frames()
        if not frames:
            return

        self._push_history()
        self._editor_panel.set_status("Fixing flips...", success=True)
        self._status_label.configure(text="Fixing limb flips...", text_color=WARNING)
        self.update_idletasks()

        processed = PostProcessor.fix_limb_flips(frames)
        self._recorder.replace_frames(processed)

        self._editor_panel.set_status("Limb flips corrected", success=True)
        self._status_label.configure(text="Limb flips corrected", text_color=SUCCESS)
        self._update_undo_redo_state()
        self._show_frame(self._playback_frame_idx)

    def _on_remove_outliers(self):
        frames = self._recorder.get_frames()
        if not frames:
            return

        self._push_history()
        self._editor_panel.set_status("Removing spikes...", success=True)
        self._status_label.configure(text="Removing velocity spikes...", text_color=WARNING)
        self.update_idletasks()

        processed = PostProcessor.remove_outliers(frames, threshold_std=3.0)
        self._recorder.replace_frames(processed)

        self._editor_panel.set_status("Spikes removed", success=True)
        self._status_label.configure(text="Velocity spikes removed", text_color=SUCCESS)
        self._update_undo_redo_state()
        self._show_frame(self._playback_frame_idx)

    def _on_clean_visibility(self):
        frames = self._recorder.get_frames()
        if not frames:
            return

        self._push_history()
        self._editor_panel.set_status("Cleaning...", success=True)
        self._status_label.configure(text="Cleaning low confidence...", text_color=WARNING)
        self.update_idletasks()

        processed = PostProcessor.filter_by_visibility(frames, threshold=0.5)
        self._recorder.replace_frames(processed)

        self._editor_panel.set_status("Low confidence cleaned", success=True)
        self._status_label.configure(text="Low confidence cleaned", text_color=SUCCESS)
        self._update_undo_redo_state()
        self._show_frame(self._playback_frame_idx)

    def _on_enforce_bones(self):
        frames = self._recorder.get_frames()
        if not frames:
            return

        self._push_history()
        self._editor_panel.set_status("Fixing proportions...", success=True)
        self._status_label.configure(text="Enforcing bone lengths...", text_color=WARNING)
        self.update_idletasks()

        processed = PostProcessor.enforce_bone_lengths(frames)
        self._recorder.replace_frames(processed)

        self._editor_panel.set_status("Proportions fixed", success=True)
        self._status_label.configure(text="Bone lengths fixed", text_color=SUCCESS)
        self._update_undo_redo_state()
        self._show_frame(self._playback_frame_idx)

    def _on_back_to_capture(self):
        self._switch_to_capture()

    # ── Cleanup ───────────────────────────────────────────────────

    def _on_close(self):
        if self._session_dirty and self._recorder.has_data():
            answer = messagebox.askyesnocancel(
                "Unsaved Session",
                "You have unsaved motion capture data. Save before closing?",
            )
            if answer is None:  # Cancel
                return
            if answer:  # Yes — save first
                self._editor_panel._on_save()

        _log.info("ZENIQ closing")
        self._stop_playback()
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
