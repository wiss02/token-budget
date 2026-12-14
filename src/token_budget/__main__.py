"""Allow `python3 -m token_budget` execution."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
