"""Smoke test: proves the package installs and pytest runs (Phase 0)."""

import parser_py


def test_package_imports() -> None:
    assert parser_py.__doc__ is not None
