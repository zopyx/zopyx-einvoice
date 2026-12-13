"""Zusätzliche CLI-Tests: Binary-Beschaffung, Optionen und Fehlerpfade.

Alle Tests laufen offline: ``resolve``, ``has_go`` und ``Confirm.ask`` werden
monkeygepatcht, es wird nie etwas installiert.
"""

from __future__ import annotations

import json
import types
from pathlib import Path

import pytest
from rich.console import Console

from zopyx_einvoice import cli
from zopyx_einvoice.cli import EXIT_FINDINGS, EXIT_NO_EINVOICE, EXIT_OK, main
from zopyx_einvoice.einvoice_bin import EinvoiceBinary, EinvoiceNotFound

WARNING_FILE = "warnung.xml"


def _binary(path: Path) -> EinvoiceBinary:
    return EinvoiceBinary(path=path, version="einvoice v0.0.0-fake", origin="go install")


def _tty(monkeypatch: pytest.MonkeyPatch, *, is_tty: bool) -> None:
    monkeypatch.setattr(cli.sys, "stdin", types.SimpleNamespace(isatty=lambda: is_tty))


def _add_payload(binary: Path, name: str, payload: dict) -> None:
    """Ergänzt die Antwortdatei des Fake-Binaries um eine Datei."""
    payload_file = binary.with_name("einvoice.json")
    data = json.loads(payload_file.read_text(encoding="utf-8"))
    data[name] = payload
    payload_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _warning_payload(name: str = WARNING_FILE, *, warnings: int = 1) -> dict:
    return {
        "info": {
            "file": name,
            "invoice": {
                "number": "RE-7",
                "date": "2026-05-04",
                "currency": "EUR",
                "profile": "ZUGFeRD 2.1",
                "seller": {"name": "Warnung GmbH"},
                "totals": {"grand_total": "10.00"},
            },
        },
        "validate": {
            "file": name,
            "valid": True,
            "violations": [],
            "warnings": [{"rule": f"BR-DE-9{i}", "text": f"Hinweis {i}"} for i in range(warnings)],
        },
    }


def _warning_dir(tmp_path: Path, *, warnings: int = 1) -> Path:
    directory = tmp_path / "warnungen"
    directory.mkdir()
    (directory / WARNING_FILE).write_text("<x/>")
    return directory


def test_explicit_einvoice_not_runnable_exits_3(
    tmp_path: Path, invoice_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bogus = tmp_path / "einvoice.txt"
    bogus.write_text("nur text", encoding="utf-8")
    bogus.chmod(0o644)
    assert main(["--einvoice", str(bogus), str(invoice_dir)]) == EXIT_NO_EINVOICE
    out = capsys.readouterr().out
    assert "einvoice nicht verfügbar" in out
    assert "keine lauffähige" in out


def test_interactive_install_accepted(
    monkeypatch: pytest.MonkeyPatch,
    fake_einvoice: Path,
    invoice_dir: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    calls: list[tuple[str | None, bool]] = []
    asked: list[str] = []

    def fake_resolve(
        explicit: str | None = None,
        *,
        allow_install: bool = False,
        prefer_go: bool = True,
        version: str | None = None,
        log: list[str] | None = None,
    ) -> EinvoiceBinary:
        calls.append((explicit, allow_install))
        if not allow_install:
            raise EinvoiceNotFound("einvoice nicht gefunden")
        return _binary(fake_einvoice)

    def fake_ask(question: str, *, default: bool = True, console: Console | None = None) -> bool:
        asked.append(question)
        return True

    monkeypatch.setattr(cli, "resolve", fake_resolve)
    monkeypatch.setattr(cli, "has_go", lambda: True)
    monkeypatch.setattr(cli.Confirm, "ask", fake_ask)
    _tty(monkeypatch, is_tty=True)

    code = main(["--no-color", str(invoice_dir)])
    out = capsys.readouterr().out

    assert code == EXIT_FINDINGS
    assert calls == [(None, False), (None, True)]
    assert asked and "go install" in asked[0]
    assert "einvoice nicht gefunden" in out


def test_interactive_install_declined(
    monkeypatch: pytest.MonkeyPatch,
    invoice_dir: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    calls: list[tuple[str | None, bool]] = []

    def fake_resolve(
        explicit: str | None = None,
        *,
        allow_install: bool = False,
        prefer_go: bool = True,
        version: str | None = None,
        log: list[str] | None = None,
    ) -> EinvoiceBinary:
        calls.append((explicit, allow_install))
        raise EinvoiceNotFound("einvoice nicht gefunden")

    monkeypatch.setattr(cli, "resolve", fake_resolve)
    monkeypatch.setattr(cli, "has_go", lambda: True)
    monkeypatch.setattr(cli.Confirm, "ask", lambda *a, **k: False)
    _tty(monkeypatch, is_tty=True)

    assert main(["--no-color", str(invoice_dir)]) == EXIT_NO_EINVOICE
    assert calls == [(None, False)]  # kein zweiter Beschaffungsversuch
    assert "einvoice nicht verfügbar" in capsys.readouterr().out


def test_without_tty_never_prompts(
    monkeypatch: pytest.MonkeyPatch,
    invoice_dir: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def fake_resolve(*args: object, **kwargs: object) -> EinvoiceBinary:
        raise EinvoiceNotFound("einvoice nicht gefunden")

    def no_prompt(*args: object, **kwargs: object) -> bool:
        raise AssertionError("Confirm.ask darf ohne TTY nicht aufgerufen werden")

    monkeypatch.setattr(cli, "resolve", fake_resolve)
    monkeypatch.setattr(cli, "has_go", lambda: True)
    monkeypatch.setattr(cli.Confirm, "ask", no_prompt)
    _tty(monkeypatch, is_tty=False)

    assert main(["--no-color", str(invoice_dir)]) == EXIT_NO_EINVOICE
    assert "einvoice nicht verfügbar" in capsys.readouterr().out


def test_install_flag_passes_allow_install(
    monkeypatch: pytest.MonkeyPatch,
    fake_einvoice: Path,
    invoice_dir: Path,
) -> None:
    calls: list[tuple[str | None, bool, str | None]] = []

    def fake_resolve(
        explicit: str | None = None,
        *,
        allow_install: bool = False,
        prefer_go: bool = True,
        version: str | None = None,
        log: list[str] | None = None,
    ) -> EinvoiceBinary:
        calls.append((explicit, allow_install, version))
        return _binary(fake_einvoice)

    monkeypatch.setattr(cli, "resolve", fake_resolve)
    monkeypatch.setattr(cli.Confirm, "ask", lambda *a, **k: pytest.fail("kein Prompt erwartet"))

    code = main(
        [
            "--install-einvoice",
            "--einvoice-version",
            "v0.2.0",
            "--no-color",
            str(invoice_dir),
        ]
    )
    assert code == EXIT_FINDINGS
    assert calls == [(None, True, "v0.2.0")]


def test_install_flag_failure_exits_3(
    monkeypatch: pytest.MonkeyPatch, invoice_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def fake_resolve(*args: object, **kwargs: object) -> EinvoiceBinary:
        raise EinvoiceNotFound("go install fehlgeschlagen")

    monkeypatch.setattr(cli, "resolve", fake_resolve)
    monkeypatch.setattr(cli.Confirm, "ask", lambda *a, **k: pytest.fail("kein Prompt erwartet"))
    _tty(monkeypatch, is_tty=True)

    assert main(["--install-einvoice", str(invoice_dir)]) == EXIT_NO_EINVOICE
    assert "go install fehlgeschlagen" in capsys.readouterr().out


def test_keyboard_interrupt_exits_130(
    monkeypatch: pytest.MonkeyPatch,
    fake_einvoice: Path,
    invoice_dir: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def interrupted(*args: object, **kwargs: object) -> list:
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "_run_checks", interrupted)
    code = main(["--einvoice", str(fake_einvoice), str(invoice_dir)])
    assert code == 130
    assert "Abgebrochen" in capsys.readouterr().out


def test_fail_on_warning(
    fake_einvoice: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _add_payload(fake_einvoice, WARNING_FILE, _warning_payload())
    directory = _warning_dir(tmp_path)

    assert main(["--einvoice", str(fake_einvoice), "--no-color", str(directory)]) == EXIT_OK
    out = capsys.readouterr().out
    assert "1 Hinweis" in out

    code = main(
        [
            "--einvoice",
            str(fake_einvoice),
            "--no-color",
            "--fail-on-warning",
            str(directory),
        ]
    )
    assert code == EXIT_FINDINGS
    assert "Hinweis" in capsys.readouterr().out


def test_json_out_with_json_format(
    fake_einvoice: Path,
    invoice_dir: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    target = tmp_path / "bericht.json"
    code = main(
        [
            "--einvoice",
            str(fake_einvoice),
            "--format",
            "json",
            "--json-out",
            str(target),
            str(invoice_dir),
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    written = json.loads(target.read_text(encoding="utf-8"))
    assert code == EXIT_FINDINGS
    assert payload["summary"]["total"] == 4
    assert written["summary"]["total"] == 4
    assert written["results"] == payload["results"]


def test_no_progress_and_no_color(
    fake_einvoice: Path, invoice_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(
        [
            "--einvoice",
            str(fake_einvoice),
            "--no-progress",
            "--no-color",
            str(invoice_dir),
        ]
    )
    out = capsys.readouterr().out
    assert code == EXIT_FINDINGS
    assert "\x1b[" not in out
    assert "Prüfe Rechnungen" not in out
    assert "1 ungültig" in out


@pytest.mark.parametrize("jobs", ["0", "-3"])
def test_jobs_non_positive_fall_back_to_default(
    fake_einvoice: Path,
    invoice_dir: Path,
    capsys: pytest.CaptureFixture[str],
    jobs: str,
) -> None:
    code = main(
        [
            "--einvoice",
            str(fake_einvoice),
            "--jobs",
            jobs,
            "--format",
            "json",
            str(invoice_dir),
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert code == EXIT_FINDINGS
    assert payload["summary"]["total"] == 4


def test_run_checks_with_progress(fake_einvoice: Path, invoice_dir: Path) -> None:
    console = Console(record=True, width=100, no_color=True)
    files = sorted(path for path in invoice_dir.iterdir() if path.is_file())
    results = cli._run_checks(
        str(fake_einvoice),
        files,
        jobs=2,
        console=console,
        show_progress=True,
        base=invoice_dir,
    )
    assert [result.path for result in results] == files
    statuses = {result.path.name: result.status.value for result in results}
    assert statuses["gueltig.xml"] == "valid"
    assert statuses["ungueltig.xml"] == "invalid"


@pytest.mark.parametrize("argv", [[], [""], ["/usr/bin/python3"], ["/opt/x/zopyx-einvoice"]])
def test_prog_name_fallbacks(monkeypatch: pytest.MonkeyPatch, argv: list[str]) -> None:
    monkeypatch.setattr(cli.sys, "argv", argv)
    assert cli._prog_name() == "zopyx-einvoice"
