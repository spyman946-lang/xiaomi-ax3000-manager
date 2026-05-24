#!/usr/bin/env python3
"""Точка входа: GUI по умолчанию, CLI — с аргументами."""

import sys

if __name__ == "__main__":
    if len(sys.argv) > 1:
        from ax3000.cli import main

        raise SystemExit(main())
    from ax3000.gui import run_app

    run_app()
