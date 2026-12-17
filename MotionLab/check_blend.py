"""Verify the blend in a fresh Blender process."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_scene import run

if __name__ == "__main__":
    run(portable=False)
