"""Backward-compatible command for validating source files."""
from scripts.data_validation.validate import main

if __name__ == '__main__':
    raise SystemExit(main())
