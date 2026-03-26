"""Post-recording processing — noise filtering, limb flip correction, visibility cleanup.

Includes: Savitzky-Golay filter, Butterworth filter, velocity-based outlier removal,
cubic spline gap filling, limb flip correction, bone length constraints.
"""

import copy
import numpy as np
from scipy.signal import savgol_filter, butter, filtfilt
from scipy.interpolate import CubicSpline


# MediaPipe left/right landmark pairs (index_left, index_right)
_LR_PAIRS = [
    (11, 12),  # shoulders
    (13, 14),  # elbows
    (15, 16),  # wrists
    (17, 18),  # pinkies
    (19, 20),  # index fingers
    (21, 22),  # thumbs
    (23, 24),  # hips
    (25, 26),  # knees
    (27, 28),  # ankles
    (29, 30),  # heels
    (31, 32),  # foot index
]

# Bone connections for bone length constraints (parent_idx, child_idx)
_BONE_PAIRS = [
    (23, 25), (25, 27), (27, 31),  # left leg
    (24, 26), (26, 28), (28, 32),  # right leg
    (11, 13), (13, 15), (15, 19),  # left arm
    (12, 14), (14, 16), (16, 20),  # right arm
    (11, 12),  # shoulders
    (23, 24),  # hips
]


class PostProcessor:
    """Post-processing tools for recorded motion data."""

    @staticmethod
    def filter_noise(frames, window=7, polyorder=2):
        """Apply Savitzky-Golay smoothing filter across all frames.

        Non-causal filter — uses past and future frames for superior
        offline smoothing compared to the real-time One-Euro filter.
        """
        if len(frames) < window:
            window = max(3, len(frames) | 1)
        if polyorder >= window:
            polyorder = window - 1

        result = copy.deepcopy(frames)

        _smooth_landmark_sequence(
            result,
            lambda f: f.pose_world_landmarks,
            lambda f, v: setattr(f, "pose_world_landmarks", v),
            window, polyorder,
        )
        _smooth_landmark_sequence(
            result,
            lambda f: f.pose_landmarks,
            lambda f, v: setattr(f, "pose_landmarks", v),
            window, polyorder,
        )
        for attr in ("left_hand_landmarks", "right_hand_landmarks"):
            _smooth_landmark_sequence(
                result,
                lambda f, a=attr: getattr(f, a),
                lambda f, v, a=attr: setattr(f, a, v),
                window, polyorder,
            )

        return result

    @staticmethod
    def butterworth_filter(frames, cutoff_freq=6.0, order=4):
        """Apply zero-phase Butterworth low-pass filter (biomechanics standard).

        Args:
            frames: list of FrameData
            cutoff_freq: cutoff frequency in Hz
            order: filter order

        Returns:
            New list of FrameData with filtered landmarks.
        """
        result = copy.deepcopy(frames)

        fps = _estimate_fps(frames)
        if fps <= 0:
            fps = 30.0

        nyquist = fps / 2.0
        if cutoff_freq >= nyquist:
            cutoff_freq = nyquist * 0.9

        b, a = butter(order, cutoff_freq / nyquist, btype="low")

        _butterworth_landmark_sequence(
            result, b, a,
            lambda f: f.pose_world_landmarks,
            lambda f, v: setattr(f, "pose_world_landmarks", v),
        )
        _butterworth_landmark_sequence(
            result, b, a,
            lambda f: f.pose_landmarks,
            lambda f, v: setattr(f, "pose_landmarks", v),
        )
        for attr in ("left_hand_landmarks", "right_hand_landmarks"):
            _butterworth_landmark_sequence(
                result, b, a,
                lambda f, a=attr: getattr(f, a),
                lambda f, v, a=attr: setattr(f, a, v),
            )

        return result

    @staticmethod
    def remove_outliers(frames, threshold_std=3.0):
        """Remove velocity-based outliers and replace with interpolated values.

        Detects frames where joint velocity exceeds threshold * std_dev
        and replaces those positions with cubic spline interpolation.
        """
        result = copy.deepcopy(frames)

        for attr in ("pose_world_landmarks", "pose_landmarks"):
            _remove_outliers_for_attr(result, attr, threshold_std)

        return result

    @staticmethod
    def fix_limb_flips(frames):
        """Detect and correct left/right limb swaps."""
        result = copy.deepcopy(frames)

        for attr in ("pose_world_landmarks", "pose_landmarks"):
            _fix_flips_for_attr(result, attr)

        return result

    @staticmethod
    def filter_by_visibility(frames, threshold=0.5):
        """Replace low-visibility landmarks with cubic spline interpolated values."""
        result = copy.deepcopy(frames)

        for attr in ("pose_world_landmarks", "pose_landmarks"):
            _interpolate_low_visibility(result, attr, threshold)

        return result

    @staticmethod
    def enforce_bone_lengths(frames):
        """Enforce consistent bone lengths across all frames.

        Computes median bone lengths from the full recording, then adjusts
        joint positions per-frame to maintain those lengths while preserving angles.
        """
        result = copy.deepcopy(frames)

        for attr in ("pose_world_landmarks", "pose_landmarks"):
            _enforce_bone_lengths_for_attr(result, attr)

        return result


# ── Internal helpers ─────────────────────────────────────────────────


def _estimate_fps(frames):
    """Estimate FPS from frame timestamps."""
    valid_ts = [f.timestamp for f in frames if f.timestamp > 0]
    if len(valid_ts) < 2:
        return 30.0
    duration = valid_ts[-1] - valid_ts[0]
    if duration <= 0:
        return 30.0
    return (len(valid_ts) - 1) / duration


def _smooth_landmark_sequence(frames, getter, setter, window, polyorder):
    """Apply Savitzky-Golay filter to a landmark attribute across all frames."""
    valid_indices = []
    for i, f in enumerate(frames):
        data = getter(f)
        if data is not None and len(data) > 0:
            valid_indices.append(i)

    if len(valid_indices) < window:
        return

    first_data = getter(frames[valid_indices[0]])
    n_landmarks = len(first_data)

    arr = np.zeros((len(valid_indices), n_landmarks, 3))
    for vi, fi in enumerate(valid_indices):
        data = getter(frames[fi])
        for li in range(min(n_landmarks, len(data))):
            arr[vi, li, 0] = data[li][0]
            arr[vi, li, 1] = data[li][1]
            arr[vi, li, 2] = data[li][2]

    for li in range(n_landmarks):
        for ai in range(3):
            arr[:, li, ai] = savgol_filter(arr[:, li, ai], window, polyorder)

    for vi, fi in enumerate(valid_indices):
        new_data = [(arr[vi, li, 0], arr[vi, li, 1], arr[vi, li, 2])
                     for li in range(n_landmarks)]
        setter(frames[fi], new_data)


def _butterworth_landmark_sequence(frames, b, a, getter, setter):
    """Apply Butterworth filter to a landmark attribute across all frames."""
    valid_indices = []
    for i, f in enumerate(frames):
        data = getter(f)
        if data is not None and len(data) > 0:
            valid_indices.append(i)

    if len(valid_indices) < 12:
        return

    first_data = getter(frames[valid_indices[0]])
    n_landmarks = len(first_data)

    arr = np.zeros((len(valid_indices), n_landmarks, 3))
    for vi, fi in enumerate(valid_indices):
        data = getter(frames[fi])
        for li in range(min(n_landmarks, len(data))):
            arr[vi, li, 0] = data[li][0]
            arr[vi, li, 1] = data[li][1]
            arr[vi, li, 2] = data[li][2]

    padlen = min(3 * max(len(a), len(b)), len(valid_indices) - 1)
    for li in range(n_landmarks):
        for ai in range(3):
            arr[:, li, ai] = filtfilt(b, a, arr[:, li, ai], padlen=padlen)

    for vi, fi in enumerate(valid_indices):
        new_data = [(arr[vi, li, 0], arr[vi, li, 1], arr[vi, li, 2])
                     for li in range(n_landmarks)]
        setter(frames[fi], new_data)


def _remove_outliers_for_attr(frames, attr, threshold_std):
    """Detect and replace velocity outliers using cubic spline interpolation."""
    valid = [(i, getattr(frames[i], attr)) for i in range(len(frames))
             if getattr(frames[i], attr) is not None]

    if len(valid) < 4:
        return

    n_landmarks = len(valid[0][1])

    for li in range(n_landmarks):
        positions = np.array([[v[1][li][ax] for ax in range(3)] for v in valid])
        velocities = np.diff(positions, axis=0)
        speeds = np.linalg.norm(velocities, axis=1)

        if len(speeds) < 2:
            continue

        mean_speed = np.mean(speeds)
        std_speed = np.std(speeds)

        if std_speed < 1e-8:
            continue

        outlier_mask = np.zeros(len(valid), dtype=bool)
        for si in range(len(speeds)):
            if speeds[si] > mean_speed + threshold_std * std_speed:
                outlier_mask[si + 1] = True

        good_indices = [i for i in range(len(valid)) if not outlier_mask[i]]
        bad_indices = [i for i in range(len(valid)) if outlier_mask[i]]

        if not bad_indices or len(good_indices) < 4:
            continue

        for ax in range(3):
            good_vals = np.array([positions[gi, ax] for gi in good_indices])
            good_x = np.array(good_indices, dtype=float)

            cs = CubicSpline(good_x, good_vals, extrapolate=True)
            for bi in bad_indices:
                positions[bi, ax] = cs(bi)

        for vi_idx in bad_indices:
            idx = valid[vi_idx][0]
            data = list(getattr(frames[idx], attr))
            data[li] = (float(positions[vi_idx, 0]),
                        float(positions[vi_idx, 1]),
                        float(positions[vi_idx, 2]))
            setattr(frames[idx], attr, data)
            valid[vi_idx] = (idx, data)


def _fix_flips_for_attr(frames, attr):
    """Fix left/right flips on one attribute."""
    valid = [(i, getattr(frames[i], attr)) for i in range(len(frames))
             if getattr(frames[i], attr) is not None]

    if len(valid) < 2:
        return

    for vi in range(1, len(valid)):
        idx, cur = valid[vi]
        _, prev = valid[vi - 1]

        if len(cur) < 33 or len(prev) < 33:
            continue

        cost_normal = 0.0
        cost_swapped = 0.0

        for li, ri in _LR_PAIRS:
            cost_normal += _dist(cur[li], prev[li]) + _dist(cur[ri], prev[ri])
            cost_swapped += _dist(cur[ri], prev[li]) + _dist(cur[li], prev[ri])

        if cost_swapped < cost_normal * 0.7:
            cur_list = list(cur)
            for li, ri in _LR_PAIRS:
                cur_list[li], cur_list[ri] = cur_list[ri], cur_list[li]
            setattr(frames[idx], attr, cur_list)
            valid[vi] = (idx, cur_list)


def _interpolate_low_visibility(frames, attr, threshold):
    """Replace low-visibility landmarks with cubic spline interpolated values."""
    valid = [(i, getattr(frames[i], attr)) for i in range(len(frames))
             if getattr(frames[i], attr) is not None]

    if len(valid) < 3:
        return

    for vi in range(len(valid)):
        idx = valid[vi][0]
        vis = getattr(frames[idx], "visibility", None)
        if vis is None:
            return

    n_landmarks = len(valid[0][1])

    for li in range(n_landmarks):
        good = []
        for vi, (idx, data) in enumerate(valid):
            v = frames[idx].visibility
            if v is not None and li < len(v) and v[li] >= threshold:
                good.append(vi)

        if len(good) < 2:
            continue

        bad = []
        for vi, (idx, data) in enumerate(valid):
            v = frames[idx].visibility
            if v is not None and li < len(v) and v[li] < threshold:
                bad.append(vi)

        if not bad:
            continue

        # Use cubic spline if enough good frames, else linear
        if len(good) >= 4:
            for ax in range(3):
                good_x = np.array(good, dtype=float)
                good_vals = np.array([valid[gi][1][li][ax] for gi in good])
                cs = CubicSpline(good_x, good_vals, extrapolate=True)

                for bi in bad:
                    idx = valid[bi][0]
                    data_list = list(getattr(frames[idx], attr))
                    old = list(data_list[li])
                    old[ax] = float(cs(bi))
                    data_list[li] = tuple(old)
                    setattr(frames[idx], attr, data_list)
                    valid[bi] = (idx, data_list)
        else:
            for bi in bad:
                before = [g for g in good if g < bi]
                after = [g for g in good if g > bi]

                if before and after:
                    b_i, a_i = before[-1], after[0]
                    t = (bi - b_i) / (a_i - b_i)
                    bd = valid[b_i][1][li]
                    ad = valid[a_i][1][li]
                    interp = (
                        bd[0] + t * (ad[0] - bd[0]),
                        bd[1] + t * (ad[1] - bd[1]),
                        bd[2] + t * (ad[2] - bd[2]),
                    )
                elif before:
                    interp = valid[before[-1]][1][li]
                elif after:
                    interp = valid[after[0]][1][li]
                else:
                    continue

                idx = valid[bi][0]
                data_list = list(getattr(frames[idx], attr))
                data_list[li] = interp
                setattr(frames[idx], attr, data_list)
                valid[bi] = (idx, data_list)


def _enforce_bone_lengths_for_attr(frames, attr):
    """Enforce median bone lengths across frames."""
    valid = [(i, getattr(frames[i], attr)) for i in range(len(frames))
             if getattr(frames[i], attr) is not None]

    if len(valid) < 3:
        return

    first_data = valid[0][1]
    max_idx = max(max(p, c) for p, c in _BONE_PAIRS)
    if len(first_data) <= max_idx:
        return

    bone_lengths = {pair: [] for pair in _BONE_PAIRS}
    for _, data in valid:
        for pi, ci in _BONE_PAIRS:
            length = _dist(data[pi], data[ci])
            if length > 1e-6:
                bone_lengths[(pi, ci)].append(length)

    median_lengths = {}
    for pair, lengths in bone_lengths.items():
        if lengths:
            median_lengths[pair] = float(np.median(lengths))

    if not median_lengths:
        return

    for vi, (idx, data) in enumerate(valid):
        data_list = list(data)
        for pi, ci in _BONE_PAIRS:
            if (pi, ci) not in median_lengths:
                continue

            target_len = median_lengths[(pi, ci)]
            p = np.array(data_list[pi][:3])
            c = np.array(data_list[ci][:3])
            direction = c - p
            current_len = np.linalg.norm(direction)

            if current_len < 1e-8:
                continue

            adjusted = p + direction * (target_len / current_len)
            data_list[ci] = (float(adjusted[0]), float(adjusted[1]), float(adjusted[2]))

        setattr(frames[idx], attr, data_list)


def _dist(a, b):
    """Euclidean distance between two (x,y,z) tuples."""
    return ((a[0]-b[0])**2 + (a[1]-b[1])**2 + (a[2]-b[2])**2) ** 0.5
