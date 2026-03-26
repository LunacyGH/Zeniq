"""PyInstaller build script for ZENIQ.

Run:  python build.py
Output: dist/ZENIQ/ZENIQ.exe
"""

import subprocess
import sys
import os

# Find mediapipe path for bundling model files
import mediapipe
mp_path = os.path.dirname(mediapipe.__file__)

# Platform-aware executable name
if sys.platform == 'darwin':
    exe_name = "ZENIQ.app"
elif sys.platform == 'win32':
    exe_name = "ZENIQ.exe"
else:
    exe_name = "ZENIQ"

cmd = [
    sys.executable, "-m", "PyInstaller",
    "--name", "ZENIQ",
    "--windowed",                       # no console window
    "--noconfirm",                      # overwrite without asking
    "--clean",                          # clean cache before build
    # Bundle mediapipe models + data (use os.pathsep for cross-platform)
    "--add-data", f"{mp_path}{os.pathsep}mediapipe",
    # Hidden imports that PyInstaller misses
    "--hidden-import", "mediapipe",
    "--hidden-import", "mediapipe.python",
    "--hidden-import", "mediapipe.python.solutions",
    "--hidden-import", "mediapipe.python.solutions.holistic",
    "--hidden-import", "cv2",
    "--hidden-import", "PIL",
    "--hidden-import", "customtkinter",
    "--hidden-import", "scipy.spatial.transform",
    # Collect all customtkinter assets (themes, etc.)
    "--collect-all", "customtkinter",
    # Entry point
    "main.py",
]

print("Building ZENIQ...")
print(f"Command: {' '.join(cmd)}\n")
subprocess.run(cmd, check=True)
print(f"\nBuild complete! Output: dist/ZENIQ/{exe_name}")
