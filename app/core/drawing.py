"""Custom drawing utilities for MediaPipe landmarks.

This module provides custom drawing functions to replace the deprecated
mp.solutions.drawing_utils from the old MediaPipe API.
"""

import cv2
import numpy as np
from typing import Optional, Sequence, Tuple, FrozenSet

# Connection definitions from MediaPipe holistic
POSE_CONNECTIONS: FrozenSet[Tuple[int, int]] = frozenset([
    # Nose to eyes
    (0, 1), (0, 4),
    # Eyes
    (1, 2), (2, 3), (4, 5), (5, 6),
    # Ears
    (0, 7), (7, 8), (8, 9), (9, 10),
    # Shoulders
    (11, 12),
    # Arms
    (11, 13), (13, 15), (15, 17), (15, 19), (15, 21), (17, 19),
    (12, 14), (14, 16), (16, 18), (16, 20), (16, 22), (18, 20),
    # Torso
    (11, 23), (12, 24), (23, 24),
    # Legs
    (23, 25), (25, 27), (27, 29), (29, 31), (27, 31),
    (24, 26), (26, 28), (28, 30), (30, 32), (28, 32)
])

HAND_CONNECTIONS: FrozenSet[Tuple[int, int]] = frozenset([
    # Thumb
    (0, 1), (1, 2), (2, 3), (3, 4),
    # Index finger
    (0, 5), (5, 6), (6, 7), (7, 8),
    # Middle finger
    (0, 9), (9, 10), (10, 11), (11, 12),
    # Ring finger
    (0, 13), (13, 14), (14, 15), (15, 16),
    # Pinky
    (0, 17), (17, 18), (18, 19), (19, 20),
    # Palm
    (5, 9), (9, 13), (13, 17)
])

# Face mesh contours (simplified - key facial features)
FACEMESH_CONTOURS: FrozenSet[Tuple[int, int]] = frozenset([
    # Face oval
    (10, 338), (338, 297), (297, 332), (332, 284), (284, 251), (251, 389),
    (389, 356), (356, 454), (454, 323), (323, 361), (361, 288), (288, 397),
    (397, 365), (365, 379), (379, 378), (378, 400), (400, 377), (377, 152),
    (152, 148), (148, 176), (176, 149), (149, 150), (150, 136), (136, 172),
    (172, 58), (58, 132), (132, 93), (93, 234), (234, 127), (127, 162),
    (162, 21), (21, 54), (54, 103), (103, 67), (67, 109), (109, 10),
    # Lips outer
    (61, 146), (146, 91), (91, 181), (181, 84), (84, 17), (17, 314),
    (314, 405), (405, 321), (321, 375), (375, 291), (291, 61),
    # Lips inner
    (78, 95), (95, 88), (88, 178), (178, 87), (87, 14), (14, 317),
    (317, 402), (402, 318), (318, 324), (324, 78),
    # Left eyebrow
    (70, 63), (63, 105), (105, 66), (66, 107),
    # Right eyebrow
    (300, 293), (293, 334), (334, 296), (296, 336),
    # Left eye
    (33, 7), (7, 163), (163, 144), (144, 145), (145, 153), (153, 154),
    (154, 155), (155, 133), (133, 173), (173, 157), (157, 158), (158, 159),
    (159, 160), (160, 161), (161, 246), (246, 33),
    # Right eye
    (362, 382), (382, 381), (381, 380), (380, 374), (374, 373), (373, 390),
    (390, 249), (249, 263), (263, 466), (466, 388), (388, 387), (387, 386),
    (386, 385), (385, 384), (384, 398), (398, 362),
    # Nose
    (168, 6), (6, 197), (197, 195), (195, 5), (5, 4),
])


def draw_landmarks(
    image: np.ndarray,
    landmarks: Sequence,
    connections: FrozenSet[Tuple[int, int]],
    landmark_color: Optional[Tuple[int, int, int]] = None,
    connection_color: Optional[Tuple[int, int, int]] = None,
    landmark_radius: int = 2,
    connection_thickness: int = 1
) -> np.ndarray:
    """Draw landmarks and connections on an image.
    
    Args:
        image: BGR image to draw on (modified in-place)
        landmarks: Sequence of landmark objects with x, y attributes
        connections: Set of (start_idx, end_idx) tuples defining connections
        landmark_color: BGR color for landmark dots (None to skip dots)
        connection_color: BGR color for connections (None to skip connections)
        landmark_radius: Radius of landmark dots in pixels
        connection_thickness: Thickness of connection lines in pixels
    
    Returns:
        The modified image (same as input, modified in-place)
    """
    if image is None or landmarks is None:
        return image
    
    h, w = image.shape[:2]
    
    # Draw connections first (so dots appear on top)
    if connection_color is not None and connections is not None:
        for start_idx, end_idx in connections:
            if start_idx < len(landmarks) and end_idx < len(landmarks):
                start_lm = landmarks[start_idx]
                end_lm = landmarks[end_idx]
                start_point = (int(start_lm.x * w), int(start_lm.y * h))
                end_point = (int(end_lm.x * w), int(end_lm.y * h))
                cv2.line(image, start_point, end_point, connection_color, connection_thickness)
    
    # Draw landmark dots
    if landmark_color is not None and landmark_radius > 0:
        for lm in landmarks:
            x, y = int(lm.x * w), int(lm.y * h)
            cv2.circle(image, (x, y), landmark_radius, landmark_color, -1)
    
    return image


def draw_pose_landmarks(
    image: np.ndarray,
    landmarks: Sequence,
    landmark_color: Tuple[int, int, int] = (0, 255, 0),
    connection_color: Tuple[int, int, int] = (0, 255, 0)
) -> np.ndarray:
    """Draw pose landmarks on an image.
    
    Args:
        image: BGR image to draw on
        landmarks: Pose landmarks sequence
        landmark_color: BGR color for landmark dots
        connection_color: BGR color for skeleton connections
    
    Returns:
        The modified image
    """
    return draw_landmarks(
        image, landmarks, POSE_CONNECTIONS,
        landmark_color=landmark_color,
        connection_color=connection_color,
        landmark_radius=2,
        connection_thickness=2
    )


def draw_hand_landmarks(
    image: np.ndarray,
    landmarks: Sequence,
    landmark_color: Tuple[int, int, int] = (0, 255, 0),
    connection_color: Tuple[int, int, int] = (0, 255, 0)
) -> np.ndarray:
    """Draw hand landmarks on an image.
    
    Args:
        image: BGR image to draw on
        landmarks: Hand landmarks sequence
        landmark_color: BGR color for landmark dots
        connection_color: BGR color for hand connections
    
    Returns:
        The modified image
    """
    return draw_landmarks(
        image, landmarks, HAND_CONNECTIONS,
        landmark_color=landmark_color,
        connection_color=connection_color,
        landmark_radius=1,
        connection_thickness=1
    )


def draw_face_landmarks(
    image: np.ndarray,
    landmarks: Sequence,
    connection_color: Tuple[int, int, int] = (0, 255, 0)
) -> np.ndarray:
    """Draw face mesh contours on an image.
    
    Args:
        image: BGR image to draw on
        landmarks: Face landmarks sequence
        connection_color: BGR color for face contours
    
    Returns:
        The modified image
    """
    return draw_landmarks(
        image, landmarks, FACEMESH_CONTOURS,
        landmark_color=None,  # No dots for face
        connection_color=connection_color,
        landmark_radius=0,
        connection_thickness=1
    )