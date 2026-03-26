"""Session save/load — persist motion capture data as .zeniq files.

.zeniq format is a ZIP archive containing:
  - metadata.json  (fps, frame count, timestamps, app version)
  - pose_world.npy (N × 33 × 3 float32)
  - pose_screen.npy (N × 33 × 3 float32)
  - visibility.npy  (N × 33 float32)
  - left_hand.npy   (N × 21 × 3 float32, optional)
  - right_hand.npy  (N × 21 × 3 float32, optional)
  - face.npy        (N × 478 × 3 float32, optional)
"""

import json
import io
import zipfile
import numpy as np
from app.ui.theme import APP_VERSION


def _frames_to_arrays(frames):
    """Convert list of FrameData into numpy arrays + metadata."""
    n = len(frames)
    if n == 0:
        return None

    # Determine landmark counts from first valid frame
    n_pose = 33
    n_hand = 21
    n_face = 478

    pose_world = np.full((n, n_pose, 3), np.nan, dtype=np.float32)
    pose_screen = np.full((n, n_pose, 3), np.nan, dtype=np.float32)
    visibility = np.full((n, n_pose), np.nan, dtype=np.float32)
    left_hand = np.full((n, n_hand, 3), np.nan, dtype=np.float32)
    right_hand = np.full((n, n_hand, 3), np.nan, dtype=np.float32)
    face = np.full((n, n_face, 3), np.nan, dtype=np.float32)
    timestamps = np.zeros(n, dtype=np.float64)

    has_left_hand = False
    has_right_hand = False
    has_face = False

    for i, f in enumerate(frames):
        timestamps[i] = f.timestamp

        if f.pose_world_landmarks:
            for j, lm in enumerate(f.pose_world_landmarks[:n_pose]):
                pose_world[i, j] = lm[:3]

        if f.pose_landmarks:
            for j, lm in enumerate(f.pose_landmarks[:n_pose]):
                pose_screen[i, j] = lm[:3]

        if f.visibility:
            for j, v in enumerate(f.visibility[:n_pose]):
                visibility[i, j] = v

        if f.left_hand_landmarks:
            has_left_hand = True
            for j, lm in enumerate(f.left_hand_landmarks[:n_hand]):
                left_hand[i, j] = lm[:3]

        if f.right_hand_landmarks:
            has_right_hand = True
            for j, lm in enumerate(f.right_hand_landmarks[:n_hand]):
                right_hand[i, j] = lm[:3]

        if f.face_landmarks:
            has_face = True
            for j, lm in enumerate(f.face_landmarks[:n_face]):
                face[i, j] = lm[:3]

    arrays = {
        "pose_world": pose_world,
        "pose_screen": pose_screen,
        "visibility": visibility,
        "timestamps": timestamps,
    }
    if has_left_hand:
        arrays["left_hand"] = left_hand
    if has_right_hand:
        arrays["right_hand"] = right_hand
    if has_face:
        arrays["face"] = face

    return arrays


def _arrays_to_frames(arrays, metadata):
    """Convert numpy arrays back to list of FrameData."""
    from app.core.recorder import FrameData

    pose_world = arrays.get("pose_world")
    pose_screen = arrays.get("pose_screen")
    vis = arrays.get("visibility")
    timestamps = arrays.get("timestamps")
    left_hand = arrays.get("left_hand")
    right_hand = arrays.get("right_hand")
    face = arrays.get("face")

    n = len(timestamps)
    frames = []

    for i in range(n):
        fd = FrameData(timestamp=float(timestamps[i]))

        if pose_world is not None and not np.all(np.isnan(pose_world[i])):
            fd.pose_world_landmarks = [
                (float(pose_world[i, j, 0]),
                 float(pose_world[i, j, 1]),
                 float(pose_world[i, j, 2]))
                for j in range(pose_world.shape[1])
            ]

        if pose_screen is not None and not np.all(np.isnan(pose_screen[i])):
            fd.pose_landmarks = [
                (float(pose_screen[i, j, 0]),
                 float(pose_screen[i, j, 1]),
                 float(pose_screen[i, j, 2]))
                for j in range(pose_screen.shape[1])
            ]

        if vis is not None and not np.all(np.isnan(vis[i])):
            fd.visibility = [float(vis[i, j]) for j in range(vis.shape[1])]

        if left_hand is not None and not np.all(np.isnan(left_hand[i])):
            fd.left_hand_landmarks = [
                (float(left_hand[i, j, 0]),
                 float(left_hand[i, j, 1]),
                 float(left_hand[i, j, 2]))
                for j in range(left_hand.shape[1])
            ]

        if right_hand is not None and not np.all(np.isnan(right_hand[i])):
            fd.right_hand_landmarks = [
                (float(right_hand[i, j, 0]),
                 float(right_hand[i, j, 1]),
                 float(right_hand[i, j, 2]))
                for j in range(right_hand.shape[1])
            ]

        if face is not None and not np.all(np.isnan(face[i])):
            fd.face_landmarks = [
                (float(face[i, j, 0]),
                 float(face[i, j, 1]),
                 float(face[i, j, 2]))
                for j in range(face.shape[1])
            ]

        frames.append(fd)

    return frames


def _npy_to_bytes(arr):
    """Serialize numpy array to bytes."""
    buf = io.BytesIO()
    np.save(buf, arr)
    return buf.getvalue()


def _bytes_to_npy(data):
    """Deserialize numpy array from bytes."""
    buf = io.BytesIO(data)
    return np.load(buf)


class SessionManager:
    """Save and load .zeniq session files."""

    @staticmethod
    def save(frames, filepath, fps=30.0):
        """Save frames to a .zeniq file.

        Args:
            frames: list of FrameData
            filepath: output path (should end with .zeniq)
            fps: recording FPS

        Returns:
            True if saved successfully.
        """
        arrays = _frames_to_arrays(frames)
        if arrays is None:
            return False

        metadata = {
            "version": APP_VERSION,
            "format": "zeniq-v1",
            "frame_count": len(frames),
            "fps": fps,
            "has_left_hand": "left_hand" in arrays,
            "has_right_hand": "right_hand" in arrays,
            "has_face": "face" in arrays,
        }

        with zipfile.ZipFile(filepath, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("metadata.json", json.dumps(metadata, indent=2))
            for name, arr in arrays.items():
                zf.writestr(f"{name}.npy", _npy_to_bytes(arr))

        return True

    @staticmethod
    def load(filepath):
        """Load a .zeniq session file.

        Args:
            filepath: path to .zeniq file

        Returns:
            (frames, metadata) tuple, or (None, None) on failure.
        """
        try:
            with zipfile.ZipFile(filepath, "r") as zf:
                metadata = json.loads(zf.read("metadata.json"))

                arrays = {}
                for name in zf.namelist():
                    if name.endswith(".npy"):
                        key = name.replace(".npy", "")
                        arrays[key] = _bytes_to_npy(zf.read(name))

                frames = _arrays_to_frames(arrays, metadata)
                return frames, metadata
        except Exception:
            return None, None
