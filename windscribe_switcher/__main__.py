"""Module entry point for `python -m windscribe_switcher`."""

import sys

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
