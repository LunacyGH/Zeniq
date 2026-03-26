import sys


def get_system_font():
    """Return the platform-specific system font."""
    if sys.platform == 'win32':
        return "Segoe UI"
    elif sys.platform == 'darwin':
        return "SF Pro Display"
    else:
        return "Sans"  # Generic fallback


# ── Surface Colors (neutral gray ramp) ────────────────────────────
BG_DARKEST = "#141414"          # Deepest background
BG_DARK = "#1B1B1B"             # Main background
BG_SECONDARY = "#242424"        # Panel backgrounds
BG_TERTIARY = "#2C2C2C"         # Cards, input fields
BG_ELEVATED = "#363636"         # Hover, elevated elements
BG_HIGHLIGHT = "#404040"        # Active/selected elements

# ── Accent (single restrained blue) ───────────────────────────────
ACCENT = "#5B9DFF"              # Primary accent - professional blue
ACCENT_HOVER = "#7BB3FF"        # Hover state
ACCENT_DIM = "#3D6DB5"          # Subdued accent for backgrounds
ACCENT_MUTED = "#2A4A7A"        # Very subtle accent tint

# ── Text ──────────────────────────────────────────────────────────
TEXT_PRIMARY = "#D4D4D4"         # Main text - soft white (not harsh)
TEXT_SECONDARY = "#858585"       # Labels, hints
TEXT_DIM = "#505050"             # Disabled, decorative

# ── Borders ───────────────────────────────────────────────────────
BORDER = "#333333"              # Default border
BORDER_LIGHT = "#3D3D3D"        # Subtle dividers

# ── Semantic ──────────────────────────────────────────────────────
SUCCESS = "#5CB85C"             # Muted green
DANGER = "#D94040"              # Recording red
DANGER_HOVER = "#E55555"
WARNING = "#D4A040"             # Amber

# ── Skeleton overlay colors (BGR for OpenCV) ──────────────────────
SKELETON_BODY = (255, 157, 91)  # Accent blue in BGR
SKELETON_HANDS = (130, 200, 255)  # Warm light in BGR
SKELETON_FACE = (140, 140, 140)   # Subtle gray in BGR
LANDMARK_DOT = (255, 180, 120)    # Light blue dot in BGR

# ── Recording indicator ───────────────────────────────────────────
REC_COLOR = "#D94040"
REC_PULSE = "#FF5555"

# ── Fonts ─────────────────────────────────────────────────────────
FONT_FAMILY = get_system_font()
FONT_TITLE_SIZE = 15
FONT_HEADING_SIZE = 12
FONT_SUBHEADING_SIZE = 11
FONT_BODY_SIZE = 11
FONT_SMALL_SIZE = 10
FONT_TINY_SIZE = 9

# ── Dimensions ────────────────────────────────────────────────────
SIDEBAR_WIDTH = 280
PADDING = 12
PADDING_SMALL = 6
PADDING_TINY = 3
CORNER_RADIUS = 4              # Subtle rounding, not bubbly
BUTTON_HEIGHT = 32
SECTION_GAP = 2                # Gap between sections

# ── Application ───────────────────────────────────────────────────
APP_NAME = "ZENIQ"
APP_SUBTITLE = "Motion Capture Studio"
APP_VERSION = "1.0.0"
WINDOW_MIN_WIDTH = 1100
WINDOW_MIN_HEIGHT = 700
VIDEO_FPS = 30

# ── 3D Viewport ─────────────────────────────────────────────────
JOINT_COLOR_3D = "#5B9DFF"      # Blue joint dots
BONE_COLOR_3D = "#858585"       # Gray bone lines
GRID_COLOR_3D = "#2A2A2A"       # Subtle grid
BG_3D = "#0A0A0A"               # 3D viewport background

# Checkerboard floor (like Blender/Captury)
FLOOR_DARK = "#111111"          # Dark tile
FLOOR_LIGHT = "#1E1E1E"         # Light tile

# Ghost frames / onion skinning (like Blender)
GHOST_BONE = "#3D5A80"          # Muted blue bones
GHOST_JOINT = "#2A4060"         # Darker blue joints

# L/R color distinction (inspired by OpenPose)
LEFT_BONE_3D = "#5B9DFF"        # Blue for left side
LEFT_JOINT_3D = "#7BB3FF"       # Lighter blue joints
RIGHT_BONE_3D = "#FF6B6B"       # Red/warm for right side
RIGHT_JOINT_3D = "#FF8E8E"      # Lighter red joints
CENTER_BONE_3D = "#858585"      # Gray for center joints
CENTER_JOINT_3D = "#A0A0A0"     # Lighter gray

# ── Timeline ────────────────────────────────────────────────────
TIMELINE_HEIGHT = 48
