"""Threaded webcam capture and video file reader using OpenCV."""

import sys
import threading
import logging
import cv2
import numpy as np

logger = logging.getLogger(__name__)


def get_video_backend():
    """Return the platform-specific video backend for OpenCV."""
    if sys.platform == 'win32':
        return cv2.CAP_DSHOW
    elif sys.platform == 'darwin':
        return cv2.CAP_AVFOUNDATION
    else:
        return cv2.CAP_V4L2


class WebcamCapture:
    """Captures frames from a webcam on a background thread."""

    def __init__(self, camera_index: int = 0, width: int = 640, height: int = 480):
        self._camera_index = camera_index
        self._width = width
        self._height = height
        self._cap = None
        self._frame = None
        self._lock = threading.Lock()
        self._running = False
        self._thread = None

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self):
        if self._running:
            return
        
        backend = get_video_backend()
        self._cap = cv2.VideoCapture(self._camera_index, backend)
        
        # Check if camera opened successfully
        if not self._cap.isOpened():
            logger.error(f"Camera {self._camera_index} failed to open")
            raise RuntimeError(f"Cannot open camera {self._camera_index}")
        
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        
        self._running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()

    def _capture_loop(self):
        while self._running:
            ret, frame = self._cap.read()
            if ret:
                if frame is not None and frame.size > 0:
                    with self._lock:
                        self._frame = frame

    def read(self):
        """Return the latest frame (BGR numpy array) or None."""
        with self._lock:
            if self._frame is not None:
                return self._frame.copy()
            else:
                return None

    def stop(self):
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        self._frame = None

    def set_camera(self, index: int):
        was_running = self._running
        if was_running:
            self.stop()
        self._camera_index = index
        if was_running:
            self.start()

    @staticmethod
    def list_cameras(max_check: int = 5) -> list[int]:
        """Probe for available camera indices."""
        available = []
        for i in range(max_check):
            cap = cv2.VideoCapture(i, get_video_backend())
            if cap.isOpened():
                available.append(i)
                cap.release()
        return available


class VideoFileReader:
    """Reads frames from a video file for offline processing."""

    def __init__(self, filepath: str):
        self._filepath = filepath
        self._cap = cv2.VideoCapture(filepath)
        if not self._cap.isOpened():
            raise RuntimeError(f"Cannot open video: {filepath}")

    @property
    def fps(self) -> float:
        return self._cap.get(cv2.CAP_PROP_FPS) or 30.0

    @property
    def total_frames(self) -> int:
        return int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT))

    @property
    def width(self) -> int:
        return int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))

    @property
    def height(self) -> int:
        return int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    def read(self):
        """Read next frame. Returns (frame, frame_index) or (None, -1) at end."""
        ret, frame = self._cap.read()
        if not ret:
            return None, -1
        idx = int(self._cap.get(cv2.CAP_PROP_POS_FRAMES)) - 1
        return frame, idx

    def release(self):
        if self._cap is not None:
            self._cap.release()
            self._cap = None
