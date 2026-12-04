"""Check add-on registration in an isolated factory-startup Blender."""
from pathlib import Path
import sys

import addon_utils
import bpy

DEMO = Path(__file__).resolve().parent
sys.path.insert(0, str(DEMO / "vendor"))
sys.path.insert(0, str(DEMO / "scripts/addons"))
name = sys.argv[sys.argv.index("--") + 1]
module = addon_utils.enable(name, default_set=True, persistent=False)
if module is None or name not in bpy.context.preferences.addons:
    raise RuntimeError(f"Failed to register {name}")
print("ADDON_REGISTERED", name, bpy.app.version_string, "preferences", name in bpy.context.preferences.addons)
