"""Build Axo.exe (single file, no console window).

  build.cmd            (or: python tools\build.py)
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
DIST = os.path.join(ROOT, "dist")


def main():
    os.makedirs(BUILD, exist_ok=True)
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
           "--name", "Axo",
           "--icon", os.path.join(BUILD, "axo_large.ico"),
           "--add-data", os.path.join(ROOT, "axo", "res") + ";" + "axo/res",
           "--version-file", os.path.join(ROOT, "build_src", "version_info.txt"),
           "--distpath", DIST, "--workpath", os.path.join(BUILD, "work"), "--specpath", BUILD,
           os.path.join(ROOT, "Axo.pyw")]
    subprocess.check_call(cmd, cwd=ROOT)
    exe = os.path.join(DIST, "Axo.exe")
    print("built", exe, f"{os.path.getsize(exe) / 1e6:.1f} MB")
    # tools used by the verification harness live next to the sources, not in the exe
    return 0


if __name__ == "__main__":
    sys.exit(main())
