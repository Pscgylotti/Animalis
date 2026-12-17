"""Package-level CLI entry point exposing `animalis` from any working directory."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import motion  # noqa: E402


def main(argv=None):
    motion.main(argv)


if __name__ == "__main__":
    main()
