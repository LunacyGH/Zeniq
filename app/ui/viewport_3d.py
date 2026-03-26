"""3D skeleton viewport — solid bone model with matplotlib."""

import numpy as np
import customtkinter as ctk
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from app.ui.theme import (
    BG_DARKEST, BG_SECONDARY, BORDER,
    TEXT_SECONDARY, TEXT_DIM,
    FONT_FAMILY, FONT_TINY_SIZE,
    JOINT_COLOR_3D, BONE_COLOR_3D, BG_3D,
    FLOOR_DARK, FLOOR_LIGHT,
    GHOST_BONE, GHOST_JOINT,
    LEFT_BONE_3D, LEFT_JOINT_3D,
    RIGHT_BONE_3D, RIGHT_JOINT_3D,
    CENTER_BONE_3D, CENTER_JOINT_3D,
)

# 21-joint skeleton hierarchy for 3D rendering
SKELETON_BONES = [
    ("Hips", "Spine"),
    ("Spine", "Spine1"),
    ("Spine1", "Neck"),
    ("Neck", "Head"),
    ("Neck", "LeftShoulder"),
    ("LeftShoulder", "LeftArm"),
    ("LeftArm", "LeftForeArm"),
    ("LeftForeArm", "LeftHand"),
    ("Neck", "RightShoulder"),
    ("RightShoulder", "RightArm"),
    ("RightArm", "RightForeArm"),
    ("RightForeArm", "RightHand"),
    ("Hips", "LeftUpLeg"),
    ("LeftUpLeg", "LeftLeg"),
    ("LeftLeg", "LeftFoot"),
    ("LeftFoot", "LeftToeBase"),
    ("Hips", "RightUpLeg"),
    ("RightUpLeg", "RightLeg"),
    ("RightLeg", "RightFoot"),
    ("RightFoot", "RightToeBase"),
]

# Map joint names to MediaPipe pose landmark indices
JOINT_INDICES = {
    "Hips": (23, 24),
    "Spine": (23, 24, 11, 12),
    "Spine1": (23, 24, 11, 12),
    "Neck": (11, 12),
    "Head": 0,
    "LeftShoulder": 11,
    "LeftArm": 13,
    "LeftForeArm": 15,
    "LeftHand": 19,
    "RightShoulder": 12,
    "RightArm": 14,
    "RightForeArm": 16,
    "RightHand": 20,
    "LeftUpLeg": 23,
    "LeftLeg": 25,
    "LeftFoot": 27,
    "LeftToeBase": 31,
    "RightUpLeg": 24,
    "RightLeg": 26,
    "RightFoot": 28,
    "RightToeBase": 32,
}

# Joint side classification for L/R coloring
_LEFT_JOINTS = {"LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand",
                "LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase"}
_RIGHT_JOINTS = {"RightShoulder", "RightArm", "RightForeArm", "RightHand",
                 "RightUpLeg", "RightLeg", "RightFoot", "RightToeBase"}

_VIS_THRESHOLD = 0.3

# ── Bone radius table (parent → child) ──────────────────────────────────
# Tapered cylinder: radius at parent end, radius at child end
_BONE_RADII = {
    ("Hips", "Spine"):          (0.040, 0.032),
    ("Spine", "Spine1"):        (0.032, 0.028),
    ("Spine1", "Neck"):         (0.028, 0.020),
    ("Neck", "Head"):           (0.018, 0.012),
    ("Neck", "LeftShoulder"):   (0.018, 0.016),
    ("LeftShoulder", "LeftArm"):    (0.016, 0.018),
    ("LeftArm", "LeftForeArm"):     (0.018, 0.014),
    ("LeftForeArm", "LeftHand"):    (0.014, 0.008),
    ("Neck", "RightShoulder"):  (0.018, 0.016),
    ("RightShoulder", "RightArm"):  (0.016, 0.018),
    ("RightArm", "RightForeArm"):   (0.018, 0.014),
    ("RightForeArm", "RightHand"):  (0.014, 0.008),
    ("Hips", "LeftUpLeg"):      (0.035, 0.028),
    ("LeftUpLeg", "LeftLeg"):   (0.028, 0.022),
    ("LeftLeg", "LeftFoot"):    (0.022, 0.016),
    ("LeftFoot", "LeftToeBase"):(0.016, 0.010),
    ("Hips", "RightUpLeg"):     (0.035, 0.028),
    ("RightUpLeg", "RightLeg"): (0.028, 0.022),
    ("RightLeg", "RightFoot"):  (0.022, 0.016),
    ("RightFoot", "RightToeBase"):(0.016, 0.010),
}

# Joint sphere radius
_JOINT_RADII = {
    "Hips": 0.042, "Spine": 0.034, "Spine1": 0.030, "Neck": 0.022, "Head": 0.050,
    "LeftShoulder": 0.020, "LeftArm": 0.020, "LeftForeArm": 0.016, "LeftHand": 0.012,
    "RightShoulder": 0.020, "RightArm": 0.020, "RightForeArm": 0.016, "RightHand": 0.012,
    "LeftUpLeg": 0.030, "LeftLeg": 0.024, "LeftFoot": 0.018, "LeftToeBase": 0.012,
    "RightUpLeg": 0.030, "RightLeg": 0.024, "RightFoot": 0.018, "RightToeBase": 0.012,
}

# Resolution for mesh primitives (keep low for performance)
_SPHERE_RES = 8      # lat/lon slices for spheres
_CYLINDER_RES = 8    # circumferential segments for cylinders


# ── Mesh primitive generators ────────────────────────────────────────────

def _make_sphere_polys(center, radius, resolution=_SPHERE_RES):
    """Generate triangular polygon faces for a UV sphere."""
    cx, cy, cz = center
    polys = []
    lats = resolution
    lons = resolution

    for i in range(lats):
        theta0 = np.pi * i / lats
        theta1 = np.pi * (i + 1) / lats
        for j in range(lons):
            phi0 = 2.0 * np.pi * j / lons
            phi1 = 2.0 * np.pi * (j + 1) / lons

            # Four corners of the quad
            p00 = (cx + radius * np.sin(theta0) * np.cos(phi0),
                   cy + radius * np.sin(theta0) * np.sin(phi0),
                   cz + radius * np.cos(theta0))
            p10 = (cx + radius * np.sin(theta1) * np.cos(phi0),
                   cy + radius * np.sin(theta1) * np.sin(phi0),
                   cz + radius * np.cos(theta1))
            p01 = (cx + radius * np.sin(theta0) * np.cos(phi1),
                   cy + radius * np.sin(theta0) * np.sin(phi1),
                   cz + radius * np.cos(theta0))
            p11 = (cx + radius * np.sin(theta1) * np.cos(phi1),
                   cy + radius * np.sin(theta1) * np.sin(phi1),
                   cz + radius * np.cos(theta1))

            # Two triangles per quad
            polys.append([p00, p10, p11])
            polys.append([p00, p11, p01])

    return polys


def _make_ellipsoid_polys(center, rx, ry, rz, resolution=_SPHERE_RES):
    """Generate triangular polygon faces for an ellipsoid (for head)."""
    cx, cy, cz = center
    polys = []
    lats = resolution
    lons = resolution

    for i in range(lats):
        theta0 = np.pi * i / lats
        theta1 = np.pi * (i + 1) / lats
        for j in range(lons):
            phi0 = 2.0 * np.pi * j / lons
            phi1 = 2.0 * np.pi * (j + 1) / lons

            def _pt(th, ph):
                return (cx + rx * np.sin(th) * np.cos(ph),
                        cy + ry * np.sin(th) * np.sin(ph),
                        cz + rz * np.cos(th))

            p00 = _pt(theta0, phi0)
            p10 = _pt(theta1, phi0)
            p01 = _pt(theta0, phi1)
            p11 = _pt(theta1, phi1)

            polys.append([p00, p10, p11])
            polys.append([p00, p11, p01])

    return polys


def _make_cylinder_polys(start, end, r_start, r_end, resolution=_CYLINDER_RES):
    """Generate quad faces for a tapered cylinder between two points."""
    s = np.array(start, dtype=float)
    e = np.array(end, dtype=float)
    direction = e - s
    length = np.linalg.norm(direction)
    if length < 1e-8:
        return []

    d = direction / length

    # Find two perpendicular vectors
    if abs(d[2]) < 0.9:
        up = np.array([0.0, 0.0, 1.0])
    else:
        up = np.array([1.0, 0.0, 0.0])

    u = np.cross(d, up)
    u = u / np.linalg.norm(u)
    v = np.cross(d, u)

    polys = []
    for i in range(resolution):
        angle0 = 2.0 * np.pi * i / resolution
        angle1 = 2.0 * np.pi * (i + 1) / resolution

        c0, s0_v = np.cos(angle0), np.sin(angle0)
        c1, s1_v = np.cos(angle1), np.sin(angle1)

        # Points on start circle
        ps0 = s + r_start * (c0 * u + s0_v * v)
        ps1 = s + r_start * (c1 * u + s1_v * v)
        # Points on end circle
        pe0 = e + r_end * (c0 * u + s0_v * v)
        pe1 = e + r_end * (c1 * u + s1_v * v)

        polys.append([tuple(ps0), tuple(ps1), tuple(pe1), tuple(pe0)])

    # Cap at start
    center_s = tuple(s)
    for i in range(resolution):
        angle0 = 2.0 * np.pi * i / resolution
        angle1 = 2.0 * np.pi * (i + 1) / resolution
        ps0 = s + r_start * (np.cos(angle0) * u + np.sin(angle0) * v)
        ps1 = s + r_start * (np.cos(angle1) * u + np.sin(angle1) * v)
        polys.append([center_s, tuple(ps1), tuple(ps0)])

    # Cap at end
    center_e = tuple(e)
    for i in range(resolution):
        angle0 = 2.0 * np.pi * i / resolution
        angle1 = 2.0 * np.pi * (i + 1) / resolution
        pe0 = e + r_end * (np.cos(angle0) * u + np.sin(angle0) * v)
        pe1 = e + r_end * (np.cos(angle1) * u + np.sin(angle1) * v)
        polys.append([center_e, tuple(pe0), tuple(pe1)])

    return polys


# ── Helpers ────────────────────────────────────────────────────────────

def _hex_to_rgb(hex_color):
    """Convert '#RRGGBB' to (r, g, b) floats in [0, 1]."""
    return tuple(int(hex_color[i:i+2], 16) / 255.0 for i in (1, 3, 5))


def _shade_color(base_rgb, factor):
    """Brighten or darken an RGB tuple. factor > 1 = brighter."""
    return tuple(min(1.0, c * factor) for c in base_rgb)


def _get_landmark_indices(joint_name):
    idx = JOINT_INDICES[joint_name]
    return (idx,) if isinstance(idx, int) else idx


def _joint_visible(joint_name, visibility):
    if visibility is None:
        return True
    indices = _get_landmark_indices(joint_name)
    return all(
        i < len(visibility) and visibility[i] >= _VIS_THRESHOLD
        for i in indices
    )


def _get_joint_visibility_score(joint_name, visibility):
    if visibility is None:
        return 1.0
    indices = _get_landmark_indices(joint_name)
    scores = [visibility[i] for i in indices if i < len(visibility)]
    return sum(scores) / len(scores) if scores else 1.0


def _get_joint_pos(landmarks, joint_name):
    if joint_name == "Hips":
        return (np.array(landmarks[23]) + np.array(landmarks[24])) / 2.0
    if joint_name == "Spine":
        hips = (np.array(landmarks[23]) + np.array(landmarks[24])) / 2.0
        shoulders = (np.array(landmarks[11]) + np.array(landmarks[12])) / 2.0
        return hips + (shoulders - hips) * 0.33
    if joint_name == "Spine1":
        hips = (np.array(landmarks[23]) + np.array(landmarks[24])) / 2.0
        shoulders = (np.array(landmarks[11]) + np.array(landmarks[12])) / 2.0
        return hips + (shoulders - hips) * 0.66
    if joint_name == "Neck":
        return (np.array(landmarks[11]) + np.array(landmarks[12])) / 2.0
    return np.array(landmarks[JOINT_INDICES[joint_name]])


def _compute_visible_positions(landmarks, visibility):
    positions = {}
    for name in JOINT_INDICES:
        if _joint_visible(name, visibility):
            positions[name] = _get_joint_pos(landmarks, name)
    return positions


def _get_joint_side(name):
    if name in _LEFT_JOINTS:
        return "left"
    if name in _RIGHT_JOINTS:
        return "right"
    return "center"


def _get_side_colors(name, lr_colors):
    """Get (bone_rgb, joint_rgb) for a joint based on L/R mode."""
    if not lr_colors:
        return _hex_to_rgb(BONE_COLOR_3D), _hex_to_rgb(JOINT_COLOR_3D)
    side = _get_joint_side(name)
    if side == "left":
        return _hex_to_rgb(LEFT_BONE_3D), _hex_to_rgb(LEFT_JOINT_3D)
    if side == "right":
        return _hex_to_rgb(RIGHT_BONE_3D), _hex_to_rgb(RIGHT_JOINT_3D)
    return _hex_to_rgb(CENTER_BONE_3D), _hex_to_rgb(CENTER_JOINT_3D)


def _get_bone_side_color(parent, child, lr_colors):
    """Get bone RGB based on which side of the body it belongs to."""
    if not lr_colors:
        return _hex_to_rgb(BONE_COLOR_3D)
    ps = _get_joint_side(parent)
    cs = _get_joint_side(child)
    if ps == "left" or cs == "left":
        return _hex_to_rgb(LEFT_BONE_3D)
    if ps == "right" or cs == "right":
        return _hex_to_rgb(RIGHT_BONE_3D)
    return _hex_to_rgb(CENTER_BONE_3D)


# ── Coordinate transform ────────────────────────────────────────────────
# MediaPipe world: x=right, y=down, z=towards camera
# Matplotlib plot: we map x→x, z→y_mpl, y→z_mpl (existing convention)

def _to_plot(pos):
    """Convert (x, y, z) position to matplotlib plot coords."""
    return (pos[0], pos[2], pos[1])


# ── Skeleton render ──────────────────────────────────────────────────────

class Viewport3D(ctk.CTkFrame):
    """3D skeleton viewer with solid bone model."""

    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color=BG_DARKEST, corner_radius=0, **kwargs)

        # Header bar
        header = ctk.CTkFrame(self, fg_color=BG_SECONDARY, height=28, corner_radius=0)
        header.pack(fill="x")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header, text="  3D VIEW",
            font=(FONT_FAMILY, FONT_TINY_SIZE, "bold"), text_color=TEXT_SECONDARY,
        ).pack(side="left", padx=4)

        self._info_label = ctk.CTkLabel(
            header, text="",
            font=(FONT_FAMILY, FONT_TINY_SIZE), text_color=TEXT_DIM,
        )
        self._info_label.pack(side="right", padx=8)

        ctk.CTkFrame(self, fg_color=BORDER, height=1, corner_radius=0).pack(fill="x")

        # Matplotlib figure
        self._fig = plt.figure(facecolor=BG_3D, dpi=80)
        self._ax = self._fig.add_subplot(111, projection="3d", facecolor=BG_3D)

        self._canvas = FigureCanvasTkAgg(self._fig, master=self)
        self._canvas.get_tk_widget().pack(fill="both", expand=True)

        self._setup_axes()
        self._canvas.draw_idle()

    # ── Axes setup ────────────────────────────────────────────────

    def _setup_axes(self):
        ax = self._ax
        ax.set_xlim(-0.8, 0.8)
        ax.set_ylim(-0.8, 0.8)
        ax.set_zlim(-1.5, 0.5)

        ax.set_xticklabels([])
        ax.set_yticklabels([])
        ax.set_zticklabels([])
        ax.tick_params(labelsize=0, length=0)
        ax.xaxis.pane.fill = False
        ax.yaxis.pane.fill = False
        ax.zaxis.pane.fill = False
        ax.xaxis.pane.set_edgecolor("none")
        ax.yaxis.pane.set_edgecolor("none")
        ax.zaxis.pane.set_edgecolor("none")
        ax.xaxis.line.set_color("none")
        ax.yaxis.line.set_color("none")
        ax.zaxis.line.set_color("none")
        ax.grid(False)

        self._draw_floor(ax)
        ax.view_init(elev=-75, azim=-90)

    def _draw_floor(self, ax):
        """Draw a checkerboard floor at the bottom."""
        floor_z = -1.5
        tile_size = 0.2
        n_tiles = 8
        offset = -n_tiles * tile_size / 2

        dark = _hex_to_rgb(FLOOR_DARK)
        light = _hex_to_rgb(FLOOR_LIGHT)

        polys = []
        colors = []
        for i in range(n_tiles):
            for j in range(n_tiles):
                x0 = offset + i * tile_size
                y0 = offset + j * tile_size
                polys.append([
                    (x0, y0, floor_z),
                    (x0 + tile_size, y0, floor_z),
                    (x0 + tile_size, y0 + tile_size, floor_z),
                    (x0, y0 + tile_size, floor_z),
                ])
                colors.append(dark if (i + j) % 2 == 0 else light)

        collection = Poly3DCollection(polys)
        collection.set_facecolors(colors)
        collection.set_edgecolors("none")
        ax.add_collection3d(collection)

    # ── Solid skeleton drawing ──────────────────────────────────────

    def _add_mesh(self, polys, face_color, edge_color, alpha):
        """Add a Poly3DCollection to the axes."""
        if not polys:
            return
        col = Poly3DCollection(polys)
        col.set_facecolor((*face_color, alpha))
        col.set_edgecolor((*edge_color, alpha * 0.3))
        col.set_linewidth(0.3)
        self._ax.add_collection3d(col)

    def _draw_skeleton_solid(self, positions, bone_color_rgb, joint_color_rgb,
                             alpha, lr_colors=False, visibility=None,
                             radius_scale=1.0):
        """Draw a solid 3D skeleton model with tapered bones and sphere joints."""

        # ── Draw bones as tapered cylinders ──
        for parent, child in SKELETON_BONES:
            if parent not in positions or child not in positions:
                continue

            p_pos = _to_plot(positions[parent])
            c_pos = _to_plot(positions[child])

            r_start, r_end = _BONE_RADII.get((parent, child), (0.015, 0.012))
            r_start *= radius_scale
            r_end *= radius_scale

            # Confidence-based radius
            if visibility is not None:
                avg_vis = (_get_joint_visibility_score(parent, visibility) +
                           _get_joint_visibility_score(child, visibility)) / 2.0
                scale = max(0.4, avg_vis)
                r_start *= scale
                r_end *= scale

            color = _get_bone_side_color(parent, child, lr_colors) if lr_colors else bone_color_rgb
            edge = _shade_color(color, 0.6)

            polys = _make_cylinder_polys(p_pos, c_pos, r_start, r_end)
            self._add_mesh(polys, color, edge, alpha)

        # ── Draw joints as spheres ──
        for name, pos in positions.items():
            plot_pos = _to_plot(pos)
            radius = _JOINT_RADII.get(name, 0.015) * radius_scale

            _, jc = _get_side_colors(name, lr_colors) if lr_colors else (None, joint_color_rgb)
            if not lr_colors:
                jc = joint_color_rgb

            ja = alpha
            if visibility is not None:
                vis_score = _get_joint_visibility_score(name, visibility)
                radius *= max(0.3, vis_score)
                ja = alpha * max(0.3, vis_score)

            edge = _shade_color(jc, 0.7)

            # Head gets an ellipsoid
            if name == "Head":
                head_polys = _make_ellipsoid_polys(
                    plot_pos,
                    rx=radius * 0.7,
                    ry=radius * 0.7,
                    rz=radius * 1.1,
                )
                self._add_mesh(head_polys, jc, edge, ja)
            else:
                sphere_polys = _make_sphere_polys(plot_pos, radius)
                self._add_mesh(sphere_polys, jc, edge, ja)

    def _draw_skeleton_wireframe(self, positions, bone_color, joint_color,
                                 bone_width, joint_size, alpha):
        """Fallback wireframe draw for ghost frames (faster)."""
        ax = self._ax
        for parent, child in SKELETON_BONES:
            if parent in positions and child in positions:
                p = _to_plot(positions[parent])
                c = _to_plot(positions[child])
                ax.plot(
                    [p[0], c[0]], [p[1], c[1]], [p[2], c[2]],
                    color=bone_color, linewidth=bone_width, alpha=alpha,
                )
        for name, pos in positions.items():
            pt = _to_plot(pos)
            ax.scatter(
                [pt[0]], [pt[1]], [pt[2]],
                c=joint_color, s=joint_size, alpha=alpha, depthshade=False,
            )

    # ── Public API ────────────────────────────────────────────────

    def update_skeleton(self, pose_world_landmarks, visibility=None,
                        ghosts=None, lr_colors=False):
        """Draw skeleton model with optional ghost frames and L/R coloring."""
        if pose_world_landmarks is None or len(pose_world_landmarks) < 33:
            return

        elev = self._ax.elev
        azim = self._ax.azim

        self._ax.cla()
        self._setup_axes()
        self._ax.view_init(elev=elev, azim=azim)

        # Ghost frames first (wireframe for performance)
        if ghosts:
            for gi, (g_lm, g_vis) in enumerate(ghosts):
                if g_lm is None or len(g_lm) < 33:
                    continue
                opacity = max(0.06, 0.25 - gi * 0.07)
                g_pos = _compute_visible_positions(g_lm, g_vis)
                self._draw_skeleton_wireframe(
                    g_pos, GHOST_BONE, GHOST_JOINT,
                    bone_width=1.5, joint_size=15, alpha=opacity,
                )

        # Current frame — solid model
        positions = _compute_visible_positions(pose_world_landmarks, visibility)
        bone_rgb = _hex_to_rgb(BONE_COLOR_3D)
        joint_rgb = _hex_to_rgb(JOINT_COLOR_3D)
        self._draw_skeleton_solid(
            positions, bone_rgb, joint_rgb,
            alpha=0.92, lr_colors=lr_colors, visibility=visibility,
        )

        self._canvas.draw_idle()

    def set_info(self, text: str):
        self._info_label.configure(text=text)

    def clear(self):
        self._ax.cla()
        self._setup_axes()
        self._canvas.draw_idle()
        self._info_label.configure(text="")
