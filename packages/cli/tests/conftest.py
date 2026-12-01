"""Run every CLI test in a throwaway cwd so `check` never writes into the repo root.

The terminal environment is pinned too, so golden output does not depend on the
shell that runs pytest: with FORCE_COLOR=0 and TERM=dumb, Rich wraps at 80
columns and every golden table differs (see the QA golden triage, D-41).
"""

from __future__ import annotations

import os

import pytest

# Golden tests compare Rich output. Clear the variables that change how Rich
# sizes and colours its console, at import time (consoles created when the CLI
# modules are first imported) and again per test (below).
_TERMINAL_ENV = {"TERM": "xterm-256color"}
_CLEARED_ENV = ("FORCE_COLOR", "NO_COLOR", "COLUMNS", "LINES")


def _pin_terminal_env(setenv, delenv) -> None:
    for name in _CLEARED_ENV:
        delenv(name)
    for name, value in _TERMINAL_ENV.items():
        setenv(name, value)


_pin_terminal_env(os.environ.__setitem__, lambda n: os.environ.pop(n, None))


@pytest.fixture(autouse=True)
def _hermetic_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _pin_terminal_env(
        monkeypatch.setenv, lambda n: monkeypatch.delenv(n, raising=False)
    )
