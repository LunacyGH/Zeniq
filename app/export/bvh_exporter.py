"""BVH (Biovision Hierarchy) exporter for motion capture data.

Converts MediaPipe pose landmarks to BVH format.
Exports a simplified 20-joint skeleton derived from MediaPipe's 33 body landmarks.
"""

import math
import numpy as np
from scipy.spatial.transform import Rotation


# ── MediaPipe landmark indices ──────────────────────────────────────
# Mapping from our skeleton joint names to MediaPipe pose landmark indices
JOINT_MAP = {
    "Hips": (23, 24),           # midpoint of left/right hip
    "Spine": (23, 24, 11, 12),  # midpoint hips -> midpoint shoulders (1/3)
    "Spine1": (23, 24, 11, 12), # midpoint hips -> midpoint shoulders (2/3)
    "Neck": (11, 12),           # midpoint of shoulders
    "Head": 0,                  # nose
    "LeftShoulder": 11,
    "LeftArm": 13,              # left elbow
    "LeftForeArm": 15,          # left wrist
    "LeftHand": 19,             # left index finger (or 15 wrist)
    "RightShoulder": 12,
    "RightArm": 14,             # right elbow
    "RightForeArm": 16,         # right wrist
    "RightHand": 20,            # right index finger
    "LeftUpLeg": 23,            # left hip
    "LeftLeg": 25,              # left knee
    "LeftFoot": 27,             # left ankle
    "LeftToeBase": 31,          # left foot index
    "RightUpLeg": 24,           # right hip
    "RightLeg": 26,             # right knee
    "RightFoot": 28,            # right ankle
    "RightToeBase": 32,         # right foot index
}

# Skeleton hierarchy: (joint_name, parent_name or None)
SKELETON = [
    ("Hips", None),
    ("Spine", "Hips"),
    ("Spine1", "Spine"),
    ("Neck", "Spine1"),
    ("Head", "Neck"),
    ("LeftShoulder", "Neck"),
    ("LeftArm", "LeftShoulder"),
    ("LeftForeArm", "LeftArm"),
    ("LeftHand", "LeftForeArm"),
    ("RightShoulder", "Neck"),
    ("RightArm", "RightShoulder"),
    ("RightForeArm", "RightArm"),
    ("RightHand", "RightForeArm"),
    ("LeftUpLeg", "Hips"),
    ("LeftLeg", "LeftUpLeg"),
    ("LeftFoot", "LeftLeg"),
    ("LeftToeBase", "LeftFoot"),
    ("RightUpLeg", "Hips"),
    ("RightLeg", "RightUpLeg"),
    ("RightFoot", "RightLeg"),
    ("RightToeBase", "RightFoot"),
]

# End sites (leaf joints that need an End Site in BVH)
END_SITES = {"Head", "LeftHand", "RightHand", "LeftToeBase", "RightToeBase"}

# Scale factor: MediaPipe world landmarks are in meters
SCALE = 100.0  # convert to centimeters for BVH


def _get_children(joint_name: str) -> list[str]:
    """Get child joints of a given joint."""
    return [name for name, parent in SKELETON if parent == joint_name]


def _get_joint_position(landmarks: list[tuple], joint_name: str) -> np.ndarray:
    """Extract 3D position for a joint from MediaPipe landmarks."""
    mapping = JOINT_MAP[joint_name]

    if joint_name == "Hips":
        lh = np.array(landmarks[23])
        rh = np.array(landmarks[24])
        return (lh + rh) / 2.0

    if joint_name == "Spine":
        hips = (np.array(landmarks[23]) + np.array(landmarks[24])) / 2.0
        shoulders = (np.array(landmarks[11]) + np.array(landmarks[12])) / 2.0
        return hips + (shoulders - hips) * 0.33

    if joint_name == "Spine1":
        hips = (np.array(landmarks[23]) + np.array(landmarks[24])) / 2.0
        shoulders = (np.array(landmarks[11]) + np.array(landmarks[12])) / 2.0
        return hips + (shoulders - hips) * 0.66

    if joint_name == "Neck":
        ls = np.array(landmarks[11])
        rs = np.array(landmarks[12])
        return (ls + rs) / 2.0

    idx = mapping
    return np.array(landmarks[idx])


def _compute_rotation(parent_pos: np.ndarray, child_pos: np.ndarray,
                       ref_dir: np.ndarray) -> np.ndarray:
    """Compute rotation (Euler XYZ in degrees) from reference direction to actual bone direction."""
    bone_dir = child_pos - parent_pos
    bone_len = np.linalg.norm(bone_dir)
    ref_len = np.linalg.norm(ref_dir)

    if bone_len < 1e-8 or ref_len < 1e-8:
        return np.array([0.0, 0.0, 0.0])

    bone_dir = bone_dir / bone_len
    ref_dir_n = ref_dir / ref_len

    cross = np.cross(ref_dir_n, bone_dir)
    dot = np.dot(ref_dir_n, bone_dir)
    dot = np.clip(dot, -1.0, 1.0)

    if np.linalg.norm(cross) < 1e-8:
        if dot > 0:
            return np.array([0.0, 0.0, 0.0])
        else:
            return np.array([180.0, 0.0, 0.0])

    angle = math.acos(dot)
    axis = cross / np.linalg.norm(cross)

    rot = Rotation.from_rotvec(axis * angle)
    euler = rot.as_euler("XYZ", degrees=True)
    return euler


class BVHExporter:
    """Export recorded motion data to BVH format."""

    def __init__(self):
        self._t_pose_offsets: dict[str, np.ndarray] = {}
        self._ref_directions: dict[str, np.ndarray] = {}

    def export(self, frames: list, filepath: str) -> bool:
        """Export frames to a BVH file.

        Args:
            frames: list of FrameData from MotionRecorder
            filepath: output .bvh file path

        Returns:
            True if export succeeded
        """
        valid_frames = [f for f in frames if f.pose_world_landmarks is not None]
        if not valid_frames:
            return False

        # Compute T-pose offsets from first frame
        first_lm = valid_frames[0].pose_world_landmarks
        self._compute_offsets(first_lm)

        # Compute FPS
        if len(valid_frames) > 1:
            duration = valid_frames[-1].timestamp - valid_frames[0].timestamp
            if duration > 0:
                fps = (len(valid_frames) - 1) / duration
            else:
                fps = 30.0
        else:
            fps = 30.0

        frame_time = 1.0 / fps

        lines = []
        lines.append("HIERARCHY")
        self._write_joint(lines, "Hips", 0)
        lines.append("MOTION")
        lines.append(f"Frames: {len(valid_frames)}")
        lines.append(f"Frame Time: {frame_time:.6f}")

        for frame in valid_frames:
            lm = frame.pose_world_landmarks
            channel_values = self._compute_frame_channels(lm)
            lines.append(" ".join(f"{v:.4f}" for v in channel_values))

        with open(filepath, "w") as f:
            f.write("\n".join(lines))
            f.write("\n")

        return True

    def _compute_offsets(self, landmarks: list[tuple]):
        """Compute rest-pose offsets between joints."""
        positions = {}
        for joint_name, _ in SKELETON:
            pos = _get_joint_position(landmarks, joint_name) * SCALE
            positions[joint_name] = pos

        self._t_pose_offsets.clear()
        self._ref_directions.clear()

        for joint_name, parent_name in SKELETON:
            if parent_name is None:
                self._t_pose_offsets[joint_name] = positions[joint_name]
            else:
                offset = positions[joint_name] - positions[parent_name]
                self._t_pose_offsets[joint_name] = offset
                self._ref_directions[joint_name] = offset.copy()

    def _write_joint(self, lines: list[str], joint_name: str, depth: int):
        """Recursively write HIERARCHY section."""
        indent = "  " * depth
        children = _get_children(joint_name)

        if depth == 0:
            lines.append(f"ROOT {joint_name}")
        else:
            lines.append(f"{indent}JOINT {joint_name}")

        lines.append(f"{indent}{{")

        offset = self._t_pose_offsets.get(joint_name, np.zeros(3))
        lines.append(f"{indent}  OFFSET {offset[0]:.4f} {offset[1]:.4f} {offset[2]:.4f}")

        if depth == 0:
            lines.append(f"{indent}  CHANNELS 6 Xposition Yposition Zposition Xrotation Yrotation Zrotation")
        else:
            lines.append(f"{indent}  CHANNELS 3 Xrotation Yrotation Zrotation")

        for child in children:
            self._write_joint(lines, child, depth + 1)

        if joint_name in END_SITES and not children:
            lines.append(f"{indent}  End Site")
            lines.append(f"{indent}  {{")
            lines.append(f"{indent}    OFFSET 0.0000 0.0000 0.0000")
            lines.append(f"{indent}  }}")

        lines.append(f"{indent}}}")

    def _compute_frame_channels(self, landmarks: list[tuple]) -> list[float]:
        """Compute all channel values for one frame."""
        positions = {}
        for joint_name, _ in SKELETON:
            positions[joint_name] = _get_joint_position(landmarks, joint_name) * SCALE

        channels = []

        for joint_name, parent_name in SKELETON:
            if parent_name is None:
                # Root: position + rotation
                pos = positions[joint_name]
                channels.extend([pos[0], pos[1], pos[2]])

                # Root rotation from first child direction
                children = _get_children(joint_name)
                if children:
                    child_name = children[0]  # Spine
                    ref = self._ref_directions.get(child_name, np.array([0, 1, 0]))
                    euler = _compute_rotation(
                        positions[joint_name],
                        positions[child_name],
                        ref
                    )
                    channels.extend([euler[0], euler[1], euler[2]])
                else:
                    channels.extend([0.0, 0.0, 0.0])
            else:
                # Non-root: rotation only
                children = _get_children(joint_name)
                if children:
                    child_name = children[0]
                    ref = self._ref_directions.get(child_name, np.array([0, 1, 0]))
                    euler = _compute_rotation(
                        positions[joint_name],
                        positions[child_name],
                        ref
                    )
                    channels.extend([euler[0], euler[1], euler[2]])
                else:
                    # Leaf joint: no rotation
                    channels.extend([0.0, 0.0, 0.0])

        return channels
