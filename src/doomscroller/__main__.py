"""Allow running the package via `python -m doomscroller`."""
from __future__ import annotations

from doomscroller.adapters.cli.main import main

if __name__ == "__main__":
    raise SystemExit(main())
