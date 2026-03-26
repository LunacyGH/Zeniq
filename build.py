"""PyInstaller build script for ZENIQ.

Run:  python build.py
Output: dist/ZENIQ/ZENIQ.exe
"""

import subprocess
import sys
import os
import shutil
import glob

# ── Step 1: Locate mediapipe native files ────────────────────────
import mediapipe
mp_path = os.path.dirname(mediapipe.__file__)
mp_python_path = os.path.join(mp_path, "python")

# Find ALL .dll and .pyd files in mediapipe
mp_dlls = glob.glob(os.path.join(mp_path, "**", "*.dll"), recursive=True)
mp_pyds = glob.glob(os.path.join(mp_path, "**", "*.pyd"), recursive=True)

print(f"MediaPipe path: {mp_path}")
print(f"Found {len(mp_dlls)} DLL(s): {[os.path.basename(f) for f in mp_dlls]}")
print(f"Found {len(mp_pyds)} PYD(s): {[os.path.basename(f) for f in mp_pyds]}")

# ── Step 2: Build --add-binary flags for every native file ───────
# This forces PyInstaller to include them as BINARIES (not data),
# preserving their location relative to the mediapipe package.
add_binary_flags = []
for dll in mp_dlls + mp_pyds:
    # Compute destination relative to site-packages
    rel = os.path.relpath(os.path.dirname(dll), os.path.dirname(mp_path))
    add_binary_flags += ["--add-binary", f"{dll};{rel}"]

# ── Step 3: Run PyInstaller with runtime hook ────────────────────
cmd = [
    sys.executable, "-m", "PyInstaller",
    "--name", "ZENIQ",
    "--windowed",
    "--noconfirm",
    "--clean",
    # Runtime hook — sets DLL search paths BEFORE any imports
    "--runtime-hook", "runtime_hook.py",
    # Collect all mediapipe data/models + customtkinter themes
    "--collect-all", "mediapipe",
    "--collect-all", "customtkinter",
    # Explicitly add native binaries
    *add_binary_flags,
    # Hidden imports
    "--hidden-import", "cv2",
    "--hidden-import", "PIL",
    "--hidden-import", "scipy.spatial.transform",
    "--hidden-import", "google.protobuf",
    "--hidden-import", "absl",
    "--hidden-import", "attrs",
    # Entry point
    "main.py",
]

print("\nBuilding ZENIQ...")
subprocess.run(cmd, check=True)

# ── Step 4: Post-build — copy DLLs to every possible location ───
dist_dir = os.path.join("dist", "ZENIQ")

for dll in mp_dlls:
    name = os.path.basename(dll)

    # Copy to top-level (next to ZENIQ.exe)
    dest = os.path.join(dist_dir, name)
    shutil.copy2(dll, dest)
    print(f"  -> {dest}")

    # Copy to mediapipe/python/ inside dist
    dest_mp = os.path.join(dist_dir, "mediapipe", "python", name)
    os.makedirs(os.path.dirname(dest_mp), exist_ok=True)
    shutil.copy2(dll, dest_mp)
    print(f"  -> {dest_mp}")

print("\nBuild complete! Output: dist/ZENIQ/ZENIQ.exe")
