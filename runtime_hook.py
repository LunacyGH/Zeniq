"""Runtime hook — executed BEFORE any app imports in the frozen .exe.

Registers DLL search directories so that mediapipe's
_framework_bindings.pyd can find opencv_world3410.dll and any
other native libraries it loads via LoadLibrary at C++ level.
"""

import os
import sys

if getattr(sys, "frozen", False):
    base = sys._MEIPASS  # PyInstaller extracted temp directory

    # Directories where mediapipe DLLs may live
    search_dirs = [
        base,
        os.path.join(base, "mediapipe"),
        os.path.join(base, "mediapipe", "python"),
        os.path.join(base, "cv2"),
    ]

    for d in search_dirs:
        if os.path.isdir(d):
            # Python 3.8+ API — adds to Windows DLL search order
            os.add_dll_directory(d)

    # Also prepend to PATH as fallback for older-style LoadLibrary calls
    extra = os.pathsep.join(d for d in search_dirs if os.path.isdir(d))
    os.environ["PATH"] = extra + os.pathsep + os.environ.get("PATH", "")
