"""Portable distribution builder for ZENIQ.

Instead of PyInstaller (which can't handle MediaPipe's C++ bindings),
this copies the real Python runtime + packages into a self-contained
folder that works on any Windows 10/11 machine.

Run:   python package.py
Output: dist/ZENIQ/ZENIQ.exe  (launcher)

The resulting dist/ZENIQ folder can be zipped and sent to testers.
They do NOT need Python installed.
"""

import os
import sys
import shutil
import struct
import glob

# ── Config ────────────────────────────────────────────────────────
OUTPUT = os.path.join("dist", "ZENIQ")
RUNTIME = os.path.join(OUTPUT, "runtime")
# sys.executable in a venv points to .venv/Scripts/python.exe
# We need the REAL Python installation directory
PYTHON_DIR = os.path.dirname(os.path.realpath(sys.executable))
# If we're in a venv, resolve to the base Python install
if "Scripts" in PYTHON_DIR or "scripts" in PYTHON_DIR:
    PYTHON_DIR = os.path.dirname(PYTHON_DIR)
# Check for system Python indicators (python.exe alongside DLLs/ and Lib/)
if not os.path.isdir(os.path.join(PYTHON_DIR, "DLLs")):
    # Try common location
    candidate = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Python", f"Python{sys.version_info.major}{sys.version_info.minor}")
    if os.path.isdir(os.path.join(candidate, "DLLs")):
        PYTHON_DIR = candidate
    else:
        candidate = f"C:\\Program Files\\Python{sys.version_info.major}{sys.version_info.minor}"
        if os.path.isdir(os.path.join(candidate, "DLLs")):
            PYTHON_DIR = candidate
VENV_SITE = os.path.join(".venv", "Lib", "site-packages")

# App source files to include
APP_FILES = ["main.py"]
APP_DIRS = ["app"]


def copy_if_exists(src, dst):
    """Copy file or directory if source exists."""
    if os.path.isdir(src):
        shutil.copytree(src, dst, dirs_exist_ok=True)
        return True
    elif os.path.isfile(src):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        return True
    return False


def main():
    print("=" * 60)
    print("  ZENIQ Portable Distribution Builder")
    print("=" * 60)
    print(f"\nPython: {sys.version}")
    print(f"Python dir: {PYTHON_DIR}")
    print(f"Venv packages: {VENV_SITE}")
    print(f"Output: {OUTPUT}\n")

    # ── Clean ─────────────────────────────────────────────────────
    if os.path.exists(OUTPUT):
        print("Cleaning old build...")
        shutil.rmtree(OUTPUT)
    os.makedirs(RUNTIME)

    # ── 1. Copy Python runtime ────────────────────────────────────
    print("\n[1/5] Copying Python runtime...")

    # Core executables and DLLs
    core_files = [
        "pythonw.exe",
        "python.exe",
        "python3.dll",
        f"python{sys.version_info.major}{sys.version_info.minor}.dll",
        "vcruntime140.dll",
        "vcruntime140_1.dll",
    ]
    for f in core_files:
        src = os.path.join(PYTHON_DIR, f)
        if copy_if_exists(src, os.path.join(RUNTIME, f)):
            print(f"  + {f}")

    # Standard library zip (only exists in embeddable distribution)
    for f in glob.glob(os.path.join(PYTHON_DIR, "python*.zip")):
        name = os.path.basename(f)
        shutil.copy2(f, os.path.join(RUNTIME, name))
        print(f"  + {name}")

    # DLLs directory (_tkinter.pyd, _ssl.pyd, etc.)
    dlls_src = os.path.join(PYTHON_DIR, "DLLs")
    if os.path.isdir(dlls_src):
        shutil.copytree(dlls_src, os.path.join(RUNTIME, "DLLs"))
        print(f"  + DLLs/ ({len(os.listdir(dlls_src))} files)")

    # tcl/tk data (required for tkinter)
    for d in ["tcl",]:
        src = os.path.join(PYTHON_DIR, d)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(RUNTIME, d))
            print(f"  + {d}/")

    # ── 2. Copy standard library ─────────────────────────────────
    print("\n[2/5] Copying standard library...")

    lib_src = os.path.join(PYTHON_DIR, "Lib")
    lib_dst = os.path.join(RUNTIME, "Lib")

    # Copy the entire Lib directory (full installation has no python311.zip)
    if os.path.isdir(lib_src):
        # Exclude test suites and __pycache__ to save space
        def ignore_patterns(directory, contents):
            ignored = set()
            dir_base = os.path.basename(directory)
            for item in contents:
                item_lower = item.lower()
                if item_lower == "__pycache__":
                    ignored.add(item)
                elif item_lower in ("test", "tests", "testing"):
                    ignored.add(item)
                elif item_lower == "idle_test":
                    ignored.add(item)
                elif item_lower.startswith("test_") and item_lower.endswith(".py"):
                    ignored.add(item)
                # Skip site-packages inside Lib (we copy from venv separately)
                elif item_lower == "site-packages" and dir_base == "Lib":
                    ignored.add(item)
            return ignored

        shutil.copytree(lib_src, lib_dst, ignore=ignore_patterns, dirs_exist_ok=True)
        count = sum(1 for _ in os.listdir(lib_dst))
        print(f"  + Lib/ ({count} entries, excluding tests and __pycache__)")
    else:
        print(f"  WARNING: {lib_src} not found!")

    # ── 3. Copy site-packages ─────────────────────────────────────
    print("\n[3/5] Copying packages from venv...")

    site_dst = os.path.join(RUNTIME, "Lib", "site-packages")
    os.makedirs(site_dst, exist_ok=True)

    if not os.path.isdir(VENV_SITE):
        print(f"  ERROR: {VENV_SITE} not found!")
        sys.exit(1)

    # Copy ALL packages — avoids missing transitive dependencies
    # (e.g. matplotlib -> pyparsing, cycler, kiwisolver, etc.)
    # Skip only __pycache__ to save space
    count = 0
    for entry in os.listdir(VENV_SITE):
        src = os.path.join(VENV_SITE, entry)
        dst = os.path.join(site_dst, entry)

        # Skip __pycache__ and pip/setuptools (not needed at runtime)
        entry_lower = entry.lower()
        if entry == "__pycache__":
            continue
        if entry_lower.startswith(("pip-", "pip.", "setuptools-", "setuptools.",
                             "_distutils_hack", "pkg_resources")):
            continue
        # Skip if already exists (e.g. system Lib/ has site-packages/pip)
        if os.path.exists(dst):
            continue

        if os.path.isdir(src):
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(src, dst)
        count += 1

    print(f"  + Copied {count} packages/files from site-packages")

    # ── 4. Copy app source ────────────────────────────────────────
    print("\n[4/5] Copying app source...")

    for f in APP_FILES:
        shutil.copy2(f, os.path.join(OUTPUT, f))
        print(f"  + {f}")

    for d in APP_DIRS:
        shutil.copytree(d, os.path.join(OUTPUT, d))
        print(f"  + {d}/")

    # ── 5. Create python path config ──────────────────────────────
    print("\n[5/5] Creating launcher and config...")

    # python311._pth — tells Python where to find modules
    ver = f"python{sys.version_info.major}{sys.version_info.minor}"
    pth = os.path.join(RUNTIME, f"{ver}._pth")
    with open(pth, "w") as f:
        f.write(f"{ver}.zip\n")
        f.write(".\n")
        f.write("DLLs\n")
        f.write("Lib\n")
        f.write("Lib\\site-packages\n")
        f.write("..\n")
        f.write("import site\n")
    print(f"  + {ver}._pth")

    # Launcher batch file (hidden console)
    bat = os.path.join(OUTPUT, "ZENIQ.bat")
    with open(bat, "w") as f:
        f.write('@echo off\n')
        f.write('start "" "%~dp0runtime\\pythonw.exe" "%~dp0main.py"\n')
    print("  + ZENIQ.bat")

    # Debug launcher (shows console for error messages)
    bat_debug = os.path.join(OUTPUT, "ZENIQ-debug.bat")
    with open(bat_debug, "w") as f:
        f.write('@echo off\n')
        f.write('echo Starting ZENIQ (debug mode)...\n')
        f.write('echo.\n')
        f.write('"%~dp0runtime\\python.exe" "%~dp0main.py"\n')
        f.write('echo.\n')
        f.write('echo ---------------------------------\n')
        f.write('echo If you see an error above, please screenshot it.\n')
        f.write('pause\n')
    print("  + ZENIQ-debug.bat")

    # ── Summary ───────────────────────────────────────────────────
    total_size = 0
    for root, dirs, files in os.walk(OUTPUT):
        for f in files:
            total_size += os.path.getsize(os.path.join(root, f))

    print("\n" + "=" * 60)
    print(f"  Build complete!")
    print(f"  Location: {os.path.abspath(OUTPUT)}")
    print(f"  Size: {total_size / (1024*1024):.0f} MB")
    print(f"")
    print(f"  Run:  ZENIQ.bat       (normal)")
    print(f"        ZENIQ-debug.bat (shows errors)")
    print(f"")
    print(f"  To distribute: zip the ZENIQ folder and send it.")
    print("=" * 60)


if __name__ == "__main__":
    main()
