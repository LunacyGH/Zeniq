"""CSV exporter for motion capture data.

Exports landmark positions as a CSV file with one row per frame.
Compatible with Excel, MATLAB, Blender, and data analysis tools.
"""

import numpy as np


# Joint names matching viewport_3d.py / bvh_exporter.py skeleton
_JOINT_NAMES = [
    "Hips", "Spine", "Spine1", "Neck", "Head",
    "LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand",
    "RightShoulder", "RightArm", "RightForeArm", "RightHand",
    "LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase",
    "RightUpLeg", "RightLeg", "RightFoot", "RightToeBase",
]

# Map joint names to MediaPipe pose landmark indices (same as viewport_3d.py)
_JOINT_INDICES = {
    "Hips": (23, 24),
    "Spine": (23, 24, 11, 12),
    "Spine1": (23, 24, 11, 12),
    "Neck": (11, 12),
    "Head": 0,
    "LeftShoulder": 11, "LeftArm": 13, "LeftForeArm": 15, "LeftHand": 19,
    "RightShoulder": 12, "RightArm": 14, "RightForeArm": 16, "RightHand": 20,
    "LeftUpLeg": 23, "LeftLeg": 25, "LeftFoot": 27, "LeftToeBase": 31,
    "RightUpLeg": 24, "RightLeg": 26, "RightFoot": 28, "RightToeBase": 32,
}


def _get_joint_pos(landmarks, joint_name):
    """Get 3D position for a skeleton joint from raw MediaPipe landmarks."""
    if joint_name == "Hips":
        return ((np.array(landmarks[23]) + np.array(landmarks[24])) / 2.0).tolist()
    if joint_name == "Spine":
        hips = (np.array(landmarks[23]) + np.array(landmarks[24])) / 2.0
        shoulders = (np.array(landmarks[11]) + np.array(landmarks[12])) / 2.0
        return (hips + (shoulders - hips) * 0.33).tolist()
    if joint_name == "Spine1":
        hips = (np.array(landmarks[23]) + np.array(landmarks[24])) / 2.0
        shoulders = (np.array(landmarks[11]) + np.array(landmarks[12])) / 2.0
        return (hips + (shoulders - hips) * 0.66).tolist()
    if joint_name == "Neck":
        return ((np.array(landmarks[11]) + np.array(landmarks[12])) / 2.0).tolist()
    idx = _JOINT_INDICES[joint_name]
    return list(landmarks[idx][:3])


class CSVExporter:
    """Export motion capture data to CSV format."""

    @staticmethod
    def export(frames, filepath, use_world=True):
        """Export frames to CSV.

        Args:
            frames: list of FrameData
            filepath: output .csv path
            use_world: if True, use pose_world_landmarks (meters); else pose_landmarks (normalized)

        Returns:
            True if export succeeded.
        """
        valid = []
        for f in frames:
            lm = f.pose_world_landmarks if use_world else f.pose_landmarks
            if lm is not None and len(lm) >= 33:
                valid.append(f)

        if not valid:
            return False

        # Build header
        header_parts = ["frame", "timestamp"]
        for name in _JOINT_NAMES:
            header_parts.extend([f"{name}_x", f"{name}_y", f"{name}_z"])
        header = ",".join(header_parts)

        lines = [header]
        for idx, f in enumerate(valid):
            lm = f.pose_world_landmarks if use_world else f.pose_landmarks
            row = [str(idx), f"{f.timestamp:.6f}"]
            for name in _JOINT_NAMES:
                pos = _get_joint_pos(lm, name)
                row.extend([f"{pos[0]:.6f}", f"{pos[1]:.6f}", f"{pos[2]:.6f}"])
            lines.append(",".join(row))

        with open(filepath, "w", newline="") as fh:
            fh.write("\n".join(lines))
            fh.write("\n")

        return True
