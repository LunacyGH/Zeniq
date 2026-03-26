"""One-Euro Filter for motion smoothing.

Reference: Casiez et al., "1euro Filter: A Simple Speed-based Low-pass Filter
for Noisy Input in Interactive Systems", CHI 2012.
"""

import math
import time
import numpy as np


class OneEuroFilter:
    """Single-axis One-Euro low-pass filter."""

    def __init__(self, min_cutoff: float = 1.0, beta: float = 0.007,
                 d_cutoff: float = 1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self._x_prev = None
        self._dx_prev = 0.0
        self._t_prev = None

    @staticmethod
    def _smoothing_factor(t_e: float, cutoff: float) -> float:
        r = 2.0 * math.pi * cutoff * t_e
        return r / (r + 1.0)

    def __call__(self, x: float, t: float) -> float:
        if self._t_prev is None:
            self._x_prev = x
            self._dx_prev = 0.0
            self._t_prev = t
            return x

        t_e = t - self._t_prev
        if t_e <= 0:
            t_e = 1.0 / 30.0  # fallback ~30fps

        # Derivative
        a_d = self._smoothing_factor(t_e, self.d_cutoff)
        dx = (x - self._x_prev) / t_e
        dx_hat = a_d * dx + (1.0 - a_d) * self._dx_prev

        # Adaptive cutoff
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = self._smoothing_factor(t_e, cutoff)

        x_hat = a * x + (1.0 - a) * self._x_prev

        self._x_prev = x_hat
        self._dx_prev = dx_hat
        self._t_prev = t

        return x_hat

    def reset(self):
        self._x_prev = None
        self._dx_prev = 0.0
        self._t_prev = None


class LandmarkSmoother:
    """Manages One-Euro filters for all landmarks (x, y, z per landmark)."""

    def __init__(self, min_cutoff: float = 1.0, beta: float = 0.007):
        self._min_cutoff = min_cutoff
        self._beta = beta
        self._filters: dict[tuple[int, int], OneEuroFilter] = {}

    def smooth(self, landmarks, timestamp: float):
        """Smooth a MediaPipe landmark list in-place and return it.

        Args:
            landmarks: mediapipe NormalizedLandmarkList or list of landmarks
            timestamp: current time in seconds
        Returns:
            The same landmarks object with smoothed coordinates.
        """
        if landmarks is None:
            return None

        # Handle both old API (landmarks.landmark) and new Tasks API (landmarks is a list)
        if hasattr(landmarks, 'landmark'):
            landmark_list = landmarks.landmark
        else:
            landmark_list = landmarks

        for i, lm in enumerate(landmark_list):
            for axis_idx, attr in enumerate(("x", "y", "z")):
                key = (i, axis_idx)
                if key not in self._filters:
                    self._filters[key] = OneEuroFilter(
                        min_cutoff=self._min_cutoff, beta=self._beta
                    )
                val = getattr(lm, attr)
                smoothed = self._filters[key](val, timestamp)
                setattr(lm, attr, smoothed)

        return landmarks

    def reset(self):
        self._filters.clear()
