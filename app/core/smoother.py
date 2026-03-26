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

        Visibility-aware: low-visibility landmarks get heavier smoothing,
        very low visibility landmarks hold their previous value.

        Args:
            landmarks: mediapipe NormalizedLandmarkList or similar
            timestamp: current time in seconds
        Returns:
            The same landmarks object with smoothed coordinates.
        """
        if landmarks is None:
            return None

        for i, lm in enumerate(landmarks.landmark):
            vis = getattr(lm, "visibility", 1.0)

            # Very low visibility — hold previous filtered value
            if vis < 0.1:
                for axis_idx, attr in enumerate(("x", "y", "z")):
                    key = (i, axis_idx)
                    filt = self._filters.get(key)
                    if filt is not None and filt._x_prev is not None:
                        setattr(lm, attr, filt._x_prev)
                continue

            for axis_idx, attr in enumerate(("x", "y", "z")):
                key = (i, axis_idx)
                if key not in self._filters:
                    # Low visibility — use higher min_cutoff for heavier smoothing
                    cutoff = self._min_cutoff * 3.0 if vis < 0.3 else self._min_cutoff
                    self._filters[key] = OneEuroFilter(
                        min_cutoff=cutoff, beta=self._beta
                    )
                else:
                    # Adjust existing filter cutoff based on visibility
                    if vis < 0.3:
                        self._filters[key].min_cutoff = self._min_cutoff * 3.0
                    else:
                        self._filters[key].min_cutoff = self._min_cutoff

                val = getattr(lm, attr)
                smoothed = self._filters[key](val, timestamp)
                setattr(lm, attr, smoothed)

        return landmarks

    def reset(self):
        self._filters.clear()
