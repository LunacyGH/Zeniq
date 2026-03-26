"""MediaPipe Holistic tracker wrapper using Tasks API."""

import urllib.request
import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from pathlib import Path

from app.ui.theme import SKELETON_BODY, SKELETON_HANDS, SKELETON_FACE, LANDMARK_DOT
from app.core.drawing import draw_landmarks, POSE_CONNECTIONS, HAND_CONNECTIONS, FACEMESH_CONTOURS


MODEL_URL = "https://storage.googleapis.com/mediapipe-models/holistic_landmarker/holistic_landmarker/float16/latest/holistic_landmarker.task"


def ensure_model_exists() -> Path:
    """Download the holistic landmarker model if it doesn't exist.
    
    Returns:
        Path to the model file.
    """
    model_path = Path(__file__).parent.parent / "models" / "holistic_landmarker.task"
    if not model_path.exists():
        model_path.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(MODEL_URL, model_path)
    return model_path


class TrackingResult:
    """Container for a single frame's tracking data."""

    __slots__ = ("pose_landmarks", "pose_world_landmarks",
                 "left_hand_landmarks", "right_hand_landmarks",
                 "face_landmarks", "timestamp")

    def __init__(self):
        self.pose_landmarks = None
        self.pose_world_landmarks = None
        self.left_hand_landmarks = None
        self.right_hand_landmarks = None
        self.face_landmarks = None
        self.timestamp = 0.0


class PoseTracker:
    """Wraps MediaPipe Holistic Landmarker for full-body + hands + face tracking.

    This implementation uses the new MediaPipe Tasks API (mp.tasks.vision)
    instead of the deprecated mp.solutions API.
    """

    def __init__(self, min_detection_confidence: float = 0.5,
                 min_tracking_confidence: float = 0.5):
        """Initialize the holistic landmarker.

        Args:
            min_detection_confidence: Minimum confidence for initial detection
            min_tracking_confidence: Minimum confidence for tracking across frames
        """
        # Ensure model exists (download if needed)
        model_path = ensure_model_exists()

        # Create options for the landmarker
        base_options = python.BaseOptions(model_asset_path=str(model_path))
        options = vision.HolisticLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            min_pose_detection_confidence=min_detection_confidence,
            min_face_detection_confidence=min_detection_confidence,
        )

        self._landmarker = vision.HolisticLandmarker.create_from_options(options)
        self._min_detection_confidence = min_detection_confidence
        self._min_tracking_confidence = min_tracking_confidence

        self.show_body = True
        self.show_hands = True
        self.show_face = True

    def process(self, frame: np.ndarray, timestamp: float = 0.0) -> TrackingResult:
        """Run tracking on a BGR frame.

        Args:
            frame: BGR image as numpy array
            timestamp: Frame timestamp in seconds (required for VIDEO mode)

        Returns:
            TrackingResult with all detected landmarks
        """
        # Convert BGR to RGB
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Create MediaPipe Image
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        # Detect holistic landmarks (VIDEO mode requires timestamp in milliseconds)
        result = self._landmarker.detect_for_video(mp_image, int(timestamp * 1000))

        # Convert to TrackingResult
        tr = TrackingResult()
        tr.timestamp = timestamp

        # Map results - new API returns NormalizedLandmarkList directly
        if result.pose_landmarks:
            tr.pose_landmarks = result.pose_landmarks
        if result.pose_world_landmarks:
            tr.pose_world_landmarks = result.pose_world_landmarks
        if result.left_hand_landmarks:
            tr.left_hand_landmarks = result.left_hand_landmarks
        if result.right_hand_landmarks:
            tr.right_hand_landmarks = result.right_hand_landmarks
        if result.face_landmarks:
            tr.face_landmarks = result.face_landmarks

        return tr

    def draw(self, frame: np.ndarray, result: TrackingResult) -> np.ndarray:
        """Draw skeleton overlay on frame (in-place).

        Args:
            frame: BGR image to draw on
            result: TrackingResult from process()

        Returns:
            The modified frame (same as input, modified in-place)
        """
        if self.show_body and result.pose_landmarks:
            draw_landmarks(
                frame,
                result.pose_landmarks,
                POSE_CONNECTIONS,
                landmark_color=LANDMARK_DOT,
                connection_color=SKELETON_BODY,
                landmark_radius=2,
                connection_thickness=2
            )

        if self.show_hands:
            if result.left_hand_landmarks:
                draw_landmarks(
                    frame,
                    result.left_hand_landmarks,
                    HAND_CONNECTIONS,
                    landmark_color=LANDMARK_DOT,
                    connection_color=SKELETON_HANDS,
                    landmark_radius=1,
                    connection_thickness=1
                )
            if result.right_hand_landmarks:
                draw_landmarks(
                    frame,
                    result.right_hand_landmarks,
                    HAND_CONNECTIONS,
                    landmark_color=LANDMARK_DOT,
                    connection_color=SKELETON_HANDS,
                    landmark_radius=1,
                    connection_thickness=1
                )

        if self.show_face and result.face_landmarks:
            draw_landmarks(
                frame,
                result.face_landmarks,
                FACEMESH_CONTOURS,
                landmark_color=None,
                connection_color=SKELETON_FACE,
                landmark_radius=0,
                connection_thickness=1
            )

        return frame

    def update_confidence(self, detection: float, tracking: float):
        """Recreate landmarker with new confidence thresholds.

        Args:
            detection: New minimum detection confidence
            tracking: New minimum tracking confidence
        """
        self._landmarker.close()

        model_path = ensure_model_exists()
        base_options = python.BaseOptions(model_asset_path=str(model_path))
        options = vision.HolisticLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            min_holistic_detection_confidence=detection,
            min_tracking_confidence=tracking,
            min_pose_detection_confidence=detection,
            min_pose_presence_confidence=tracking,
            min_hand_landmarks_detection_confidence=detection,
            min_hand_presence_confidence=tracking,
            min_face_detection_confidence=detection,
            min_face_presence_confidence=tracking,
        )

        self._landmarker = vision.HolisticLandmarker.create_from_options(options)
        self._min_detection_confidence = detection
        self._min_tracking_confidence = tracking

    def close(self):
        """Release landmarker resources."""
        self._landmarker.close()
