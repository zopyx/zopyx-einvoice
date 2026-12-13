"""Tests für ``python -m zopyx_einvoice``."""

from __future__ import annotations

import runpy
import subprocess
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).parent


def test_python_m_version_as_subprocess() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "zopyx_einvoice", "--version"],
        cwd=TESTS_DIR,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 0
    assert "zopyx-einvoice 0.1.0" in proc.stdout
    assert proc.stderr == ""


def test_module_entrypoint_in_process(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Deckt ``__main__.py`` in-process ab (Subprozesse messen keine Coverage)."""
    monkeypatch.setattr(sys, "argv", ["zopyx-einvoice", "--version"])
    with pytest.raises(SystemExit) as excinfo:
        runpy.run_module("zopyx_einvoice", run_name="__main__")
    assert excinfo.value.code == 0
    assert "zopyx-einvoice 0.1.0" in capsys.readouterr().out
