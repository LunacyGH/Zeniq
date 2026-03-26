"""MediaPipe Holistic tracker wrapper."""

import cv2
import numpy as np
import mediapipe as mp
from app.ui.theme import SKELETON_BODY, SKELETON_HANDS, SKELETON_FACE, LANDMARK_DOT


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
    """Wraps MediaPipe Holistic for full-body + hands + face tracking."""

    def __init__(self, min_detection_confidence: float = 0.7,
                 min_tracking_confidence: float = 0.6):
        self._mp_holistic = mp.solutions.holistic
        self._mp_drawing = mp.solutions.drawing_utils
        self._mp_drawing_styles = mp.solutions.drawing_styles

        self._holistic = self._mp_holistic.Holistic(
            static_image_mode=False,
            model_complexity=2,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )

        self.show_body = True
        self.show_hands = True
        self.show_face = True

    def process(self, frame: np.ndarray, timestamp: float = 0.0) -> TrackingResult:
        """Run tracking on a BGR frame. Returns TrackingResult."""
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = self._holistic.process(rgb)

        tr = TrackingResult()
        tr.timestamp = timestamp
        tr.pose_landmarks = results.pose_landmarks
        tr.pose_world_landmarks = results.pose_world_landmarks
        tr.left_hand_landmarks = results.left_hand_landmarks
        tr.right_hand_landmarks = results.right_hand_landmarks
        tr.face_landmarks = results.face_landmarks
        return tr

    def draw(self, frame: np.ndarray, result: TrackingResult) -> np.ndarray:
        """Draw skeleton overlay on frame (in-place). Returns the frame."""
        if self.show_body and result.pose_landmarks:
            self._mp_drawing.draw_landmarks(
                frame,
                result.pose_landmarks,
                self._mp_holistic.POSE_CONNECTIONS,
                landmark_drawing_spec=self._mp_drawing.DrawingSpec(
                    color=LANDMARK_DOT, thickness=2, circle_radius=2
                ),
                connection_drawing_spec=self._mp_drawing.DrawingSpec(
                    color=SKELETON_BODY, thickness=2
                ),
            )

        if self.show_hands:
            if result.left_hand_landmarks:
                self._mp_drawing.draw_landmarks(
                    frame,
                    result.left_hand_landmarks,
                    self._mp_holistic.HAND_CONNECTIONS,
                    landmark_drawing_spec=self._mp_drawing.DrawingSpec(
                        color=LANDMARK_DOT, thickness=1, circle_radius=1
                    ),
                    connection_drawing_spec=self._mp_drawing.DrawingSpec(
                        color=SKELETON_HANDS, thickness=1
                    ),
                )
            if result.right_hand_landmarks:
                self._mp_drawing.draw_landmarks(
                    frame,
                    result.right_hand_landmarks,
                    self._mp_holistic.HAND_CONNECTIONS,
                    landmark_drawing_spec=self._mp_drawing.DrawingSpec(
                        color=LANDMARK_DOT, thickness=1, circle_radius=1
                    ),
                    connection_drawing_spec=self._mp_drawing.DrawingSpec(
                        color=SKELETON_HANDS, thickness=1
                    ),
                )

        if self.show_face and result.face_landmarks:
            self._mp_drawing.draw_landmarks(
                frame,
                result.face_landmarks,
                self._mp_holistic.FACEMESH_CONTOURS,
                landmark_drawing_spec=None,
                connection_drawing_spec=self._mp_drawing.DrawingSpec(
                    color=SKELETON_FACE, thickness=1
                ),
            )

        return frame

    def update_confidence(self, detection: float, tracking: float):
        """Recreate holistic model with new confidence thresholds."""
        self._holistic.close()
        self._holistic = self._mp_holistic.Holistic(
            static_image_mode=False,
            model_complexity=2,
            min_detection_confidence=detection,
            min_tracking_confidence=tracking,
        )

    def close(self):
        self._holistic.close()
