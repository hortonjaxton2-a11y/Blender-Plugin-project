#!/usr/bin/env python3
"""Environment check for reproducing the CoMaya / dependency-conflict work.

Standard library only, so it runs with any Python >= 3.9:

    python study/env/check_env.py
    .\.venv\Scripts\python.exe study\env\check_env.py

Exit code 0 means every REQUIRED check passed (phases A-D can start).
WARN entries are optional tools needed only in later phases.
"""

from __future__ import annotations

import ctypes
import glob
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEMO = PROJECT_ROOT / "study" / "examples" / "study_demo.py"
REQUIRED_PYTHON = (3, 10)

OK, WARN, FAIL = "[ OK ]", "[WARN]", "[FAIL]"
ROWS = []
FAILURES = 0
COLLECTED = {}


def record(level, item, detail):
    global FAILURES
    ROWS.append((level, item, detail))
    COLLECTED.setdefault("checks", []).append(
        {"level": level.strip("[] "), "item": item, "detail": detail}
    )
    if level is FAIL:
        FAILURES += 1


def human_bytes(size):
    size = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}"
        size /= 1024


def memory_status():
    """Total/available physical memory in bytes (Windows only)."""
    class MemoryStatusEx(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    if os.name != "nt":
        return None
    try:
        status = MemoryStatusEx()
        status.dwLength = ctypes.sizeof(status)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return None
        return status.ullTotalPhys, status.ullAvailPhys
    except Exception:
        return None


def cpu_name():
    if os.name == "nt":
        try:
            import winreg

            key_path = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
                name = winreg.QueryValueEx(key, "ProcessorNameString")[0]
            return " ".join(str(name).split())
        except OSError:
            pass
    return " ".join(platform.processor().split()) or "unknown"


def windows_build():
    if os.name != "nt":
        return None
    try:
        import winreg

        key_path = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
            build = str(winreg.QueryValueEx(key, "CurrentBuild")[0])
            display = str(winreg.QueryValueEx(key, "DisplayVersion")[0])
        return f"build {build} ({display})"
    except OSError:
        return None


def has_module(name):
    return importlib.util.find_spec(name) is not None


def module_version(name):
    try:
        module = __import__(name)
        return getattr(module, "__version__", "installed")
    except Exception:
        return "installed"



def find_blenders():
    """Portable Blender installs (D:\\Blender\\blender-<ver>-windows-x64\\blender.exe)."""
    found = []
    for root in (r"D:\Blender", r"C:\Blender", r"D:\Program Files\Blender Foundation",
                 r"C:\Program Files\Blender Foundation"):
        if not os.path.isdir(root):
            continue
        for path in glob.glob(os.path.join(root, "**", "blender.exe"), recursive=True):
            if os.path.isfile(path) and path not in found:
                found.append(path)
    on_path = shutil.which("blender")
    if on_path and on_path not in found:
        found.append(on_path)
    return found

def find_mayapy():
    candidates = []
    location = os.environ.get("MAYA_LOCATION")
    if location:
        candidates.append(Path(location) / "bin" / "mayapy.exe")
    for base in (r"C:\Program Files\Autodesk", r"C:\Program Files (x86)\Autodesk",
                 r"D:\Program Files\Autodesk", r"D:\Autodesk"):
        candidates.extend(Path(p) for p in glob.glob(os.path.join(base, "Maya*", "bin", "mayapy.exe")))
    on_path = shutil.which("mayapy") or shutil.which("mayapy.exe") or shutil.which("maya")
    if on_path:
        candidates.append(Path(on_path))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def section(title):
    print()
    print(f"== {title} ==")


def print_rows():
    width = max((len(item) for _, item, _ in ROWS), default=10)
    for level, item, detail in ROWS:
        print(f"{level} {item.ljust(width)}  {detail}")


def main(argv):
    as_json = "--json" in argv

    # --- machine -----------------------------------------------------------
    total, available = memory_status() or (0, 0)
    section("Machine")
    print(f"OS        : {platform.platform()}" + (f"  {windows_build()}" if windows_build() else ""))
    print(f"CPU       : {cpu_name()}  ({os.cpu_count()} logical threads)")
    if total:
        record(OK if total >= 8 * 1024**3 else WARN, "physical memory",
               f"{human_bytes(total)} total, {human_bytes(available)} available")
    else:
        record(WARN, "physical memory", "could not query (WMI unavailable); check Task Manager")
    project_free = shutil.disk_usage(PROJECT_ROOT).free
    record(OK if project_free >= 1024**3 else FAIL, "free disk on project drive",
           f"{human_bytes(project_free)} (>= 1 GB needed for phases A-D)")
    if project_free < 20 * 1024**3:
        record(WARN, "free disk for Maya", f"only {human_bytes(project_free)}; Maya 2025 install needs ~12 GB")
    record(OK if os.access(PROJECT_ROOT, os.W_OK) else FAIL, "project writable", str(PROJECT_ROOT))

    # --- python ------------------------------------------------------------
    section("Python")
    print(f"version   : {platform.python_version()}  ({sys.executable})")
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    print(f"venv      : {'yes -> ' + sys.prefix if in_venv else 'no (base interpreter)'}")
    version_ok = sys.version_info[:2] >= REQUIRED_PYTHON
    record(OK if version_ok else FAIL, "python >= 3.10",
           platform.python_version() + ("" if version_ok else " -> install Python 3.11"))

    # --- packages ----------------------------------------------------------
    section("Packages (optional, phase A-D run on the standard library alone)")
    for name, why in (
        ("pytest", "test runner for phase 3+"),
        ("networkx", "SDG figures / reference graph checks"),
        ("numpy", "P08 timing statistics"),
        ("matplotlib", "P08 charts; not needed to pass correctness tests"),
    ):
        if has_module(name):
            record(OK, name, f"{module_version(name)}")
        else:
            record(WARN, name, f"missing ({why})")

    # --- teaching demo -----------------------------------------------------
    section("Teaching example")
    if not DEMO.is_file():
        record(FAIL, "study_demo.py", f"not found at {DEMO}")
    else:
        try:
            result = subprocess.run([sys.executable, str(DEMO)], capture_output=True,
                                    text=True, timeout=120)
            lines = (result.stdout or "").strip().splitlines() or ["no output"]
            passed = [line for line in lines if line.startswith("PASS:")]
            if result.returncode == 0 and passed:
                record(OK, "study_demo.py", passed[-1])
            else:
                record(FAIL, "study_demo.py", f"exit {result.returncode}: {lines[-1]}")
        except Exception as error:  # noqa: BLE001 - report, do not crash
            record(FAIL, "study_demo.py", f"could not run: {error}")

    # --- Blender (main line) -----------------------------------------------
    section("Blender (main line)")
    blenders = find_blenders()
    if blenders:
        for path in blenders:
            version = ""
            match = __import__("re").search(r"blender-(\d+\.\d+\.\d+)", path)
            if match:
                version = match.group(1)
            record(OK, "blender", (version + " " if version else "") + path)
    else:
        record(WARN, "Blender", "not installed; main line needs Blender 5.2 LTS (and 4.5 LTS)")

    # --- Maya --------------------------------------------------------------
    section("Maya (phase 8 only)")
    mayapy = find_mayapy()
    if mayapy:
        record(OK, "mayapy", str(mayapy))
    else:
        record(WARN, "Maya / mayapy", "not installed; phases A-D do not need it")

    print()
    print_rows()
    print()
    if FAILURES:
        print(f"RESULT: {FAILURES} required check(s) failed; fix them before phase A.")
    else:
        print("RESULT: READY - all required checks passed for phases A-D (pure Python).")
        print("Next: python study/examples/study_demo.py")

    if as_json:
        print(json.dumps(COLLECTED, ensure_ascii=False, indent=2))
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
