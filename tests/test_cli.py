"""End-to-End-Tests der CLI mit einer Fake-einvoice-Binary."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from zopyx_einvoice import cli
from zopyx_einvoice.cli import EXIT_FINDINGS, EXIT_NO_EINVOICE, EXIT_OK, EXIT_USAGE, main


def test_cli_without_arguments_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == EXIT_USAGE
    assert "mindestens eine Datei" in capsys.readouterr().out


def test_cli_missing_path_exits_2(
    tmp_path: Path, fake_einvoice: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["--einvoice", str(fake_einvoice), str(tmp_path / "nix.pdf")])
    assert code == EXIT_USAGE


def test_cli_without_einvoice_exits_3(
    tmp_path: Path, invoice_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["--einvoice", str(tmp_path / "fehlt"), str(invoice_dir)])
    assert code == EXIT_NO_EINVOICE
    assert "einvoice nicht verfügbar" in capsys.readouterr().out


def test_cli_reports_findings(
    fake_einvoice: Path, invoice_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["--einvoice", str(fake_einvoice), "--no-color", str(invoice_dir)])
    out = capsys.readouterr().out
    assert code == EXIT_FINDINGS
    assert "ZUGFeRD / Factur-X Prüfung" in out
    assert "1 ungültig" in out
    assert "BR-DE-24-a" in out


def test_cli_all_valid_exits_0(
    fake_einvoice: Path, invoice_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    only_valid = invoice_dir / "einzel"
    only_valid.mkdir()
    (only_valid / "gueltig.xml").write_text("<x/>")
    code = main(["--einvoice", str(fake_einvoice), str(only_valid)])
    assert code == EXIT_OK
    assert "EN-16931-konform" in capsys.readouterr().out


def test_cli_json_format(
    fake_einvoice: Path, invoice_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["--einvoice", str(fake_einvoice), "--format", "json", str(invoice_dir)])
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert code == EXIT_FINDINGS
    assert payload["summary"]["total"] == 4
    assert payload["summary"]["valid"] == 1
    assert payload["summary"]["invalid"] == 1
    assert payload["summary"]["not_zugferd"] == 1
    assert payload["summary"]["errors"] == 1
    statuses = {Path(r["file"]).name: r["status"] for r in payload["results"]}
    assert statuses["gueltig.xml"] == "valid"
    assert statuses["scan.pdf"] == "not_zugferd"
    assert statuses["kaputt.xml"] == "error"


def test_cli_text_format(
    fake_einvoice: Path, invoice_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["--einvoice", str(fake_einvoice), "--format", "text", str(invoice_dir)])
    out = capsys.readouterr().out
    assert code == EXIT_FINDINGS
    assert "gueltig.xml | RE-1001 | 119,00 EUR | XRechnung 3.0" in out
    assert "BR-DE-24-a" in out
    assert "4 Datei(en): 1 gültig" in out


def test_cli_json_out_file(
    fake_einvoice: Path, invoice_dir: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "report.json"
    main(["--einvoice", str(fake_einvoice), "--json-out", str(target), str(invoice_dir)])
    capsys.readouterr()
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["summary"]["total"] == 4
    assert payload["einvoice"]["version"] == "einvoice v0.0.0-fake"


def test_cli_recursive_and_dedupe(
    fake_einvoice: Path, invoice_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sub = invoice_dir / "2026" / "04"
    sub.mkdir(parents=True)
    (sub / "gueltig.xml").write_text("<x/>")
    main(
        [
            "--einvoice",
            str(fake_einvoice),
            "-r",
            "--format",
            "json",
            str(invoice_dir),
            str(sub / "gueltig.xml"),
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    names = [Path(r["file"]).name for r in payload["results"]]
    assert names.count("gueltig.xml") == 2  # Root-Datei + Datei im Unterordner (gleicher Name)
    assert payload["summary"]["total"] == 5


def test_cli_quiet_output(
    fake_einvoice: Path, invoice_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["--einvoice", str(fake_einvoice), "-q", str(invoice_dir)])
    out = capsys.readouterr().out
    # nur Zusammenfassung: keine Tabelle, keine Detailpanels
    assert "RE-1001" not in out
    assert "Details" not in out
    assert "BR-DE-24-a" not in out
    assert "1 ungültig" in out


def test_cli_quiet_text_format(
    fake_einvoice: Path, invoice_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["--einvoice", str(fake_einvoice), "--format", "text", "-q", str(invoice_dir)])
    out = capsys.readouterr().out
    assert out.strip().startswith("# 4 Datei(en)")
    assert "BR-DE-24-a" not in out


def test_alias_prog_name() -> None:
    assert cli.build_parser("zugferd-check").prog == "zugferd-check"


def test_prog_name_from_argv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli.sys, "argv", ["/usr/local/bin/zugferd-check"])
    assert cli._prog_name() == "zugferd-check"
    monkeypatch.setattr(cli.sys, "argv", ["/usr/bin/pytest"])
    assert cli._prog_name() == "zopyx-einvoice"


def test_cli_verbose_shows_details_for_valid(
    fake_einvoice: Path, invoice_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["--einvoice", str(fake_einvoice), "-v", str(invoice_dir)])
    out = capsys.readouterr().out
    assert "Beispiel Software GmbH" in out
    assert "Musterkunde AG" in out
