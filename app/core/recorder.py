"""Motion data recorder - stores tracking results per frame."""

import time
from enum import Enum, auto
from dataclasses import dataclass, field
import numpy as np


class RecorderState(Enum):
    IDLE = auto()
    RECORDING = auto()
    STOPPED = auto()


@dataclass
class FrameData:
    """Snapshot of landmarks for a single frame."""
    timestamp: float
    pose_world_landmarks: list | None = None  # list of (x,y,z) tuples
    pose_landmarks: list | None = None
    left_hand_landmarks: list | None = None
    right_hand_landmarks: list | None = None
    face_landmarks: list | None = None
    visibility: list | None = None  # list of float per pose landmark


class MotionRecorder:
    """Records motion capture data frame-by-frame."""

    def __init__(self):
        self._state = RecorderState.IDLE
        self._frames: list[FrameData] = []
        self._start_time: float = 0.0
        self._elapsed: float = 0.0

    @property
    def state(self) -> RecorderState:
        return self._state

    @property
    def frame_count(self) -> int:
        return len(self._frames)

    @property
    def total_frames(self) -> int:
        return len(self._frames)

    @property
    def elapsed_time(self) -> float:
        if self._state == RecorderState.RECORDING:
            return time.time() - self._start_time
        return self._elapsed

    @property
    def fps(self) -> float:
        if len(self._frames) < 2:
            return 30.0
        duration = self._frames[-1].timestamp - self._frames[0].timestamp
        if duration <= 0:
            return 30.0
        return (len(self._frames) - 1) / duration

    def start(self):
        self._frames.clear()
        self._start_time = time.time()
        self._elapsed = 0.0
        self._state = RecorderState.RECORDING

    def stop(self):
        if self._state == RecorderState.RECORDING:
            self._elapsed = time.time() - self._start_time
            self._state = RecorderState.STOPPED

    def add_frame(self, tracking_result):
        """Store a frame's tracking data. Only works while RECORDING."""
        if self._state != RecorderState.RECORDING:
            return

        fd = FrameData(timestamp=tracking_result.timestamp)

        # New Tasks API: landmarks are direct lists, not wrapped in .landmark
        if tracking_result.pose_world_landmarks:
            fd.pose_world_landmarks = [
                (lm.x, lm.y, lm.z)
                for lm in tracking_result.pose_world_landmarks
            ]

        if tracking_result.pose_landmarks:
            fd.pose_landmarks = [
                (lm.x, lm.y, lm.z)
                for lm in tracking_result.pose_landmarks
            ]
            fd.visibility = [
                lm.visibility
                for lm in tracking_result.pose_landmarks.landmark
            ]

        if tracking_result.left_hand_landmarks:
            fd.left_hand_landmarks = [
                (lm.x, lm.y, lm.z)
                for lm in tracking_result.left_hand_landmarks
            ]

        if tracking_result.right_hand_landmarks:
            fd.right_hand_landmarks = [
                (lm.x, lm.y, lm.z)
                for lm in tracking_result.right_hand_landmarks
            ]

        if tracking_result.face_landmarks:
            fd.face_landmarks = [
                (lm.x, lm.y, lm.z)
                for lm in tracking_result.face_landmarks
            ]

        self._frames.append(fd)

    def get_frames(self) -> list[FrameData]:
        return list(self._frames)

    def get_frame(self, index: int) -> FrameData | None:
        """Get a single frame by index for playback."""
        if 0 <= index < len(self._frames):
            return self._frames[index]
        return None

    def replace_frames(self, frames: list[FrameData]):
        """Replace recorded frames with post-processed data."""
        self._frames = list(frames)

    def clear(self):
        self._frames.clear()
        self._state = RecorderState.IDLE
        self._elapsed = 0.0

    def has_data(self) -> bool:
        return len(self._frames) > 0

    def load_session(self, frames: list, metadata: dict):
        """Load frames from a saved session."""
        self._frames = list(frames)
        self._state = RecorderState.STOPPED
        if metadata and "fps" in metadata:
            n = len(frames)
            fps = metadata["fps"]
            self._elapsed = n / fps if fps > 0 else 0.0
        else:
            self._elapsed = 0.0
