"""Tests der Ausgabeformate."""

from __future__ import annotations

import json
from pathlib import Path

from rich.console import Console

from zopyx_einvoice.models import Facts, FileResult, Status, Summary, Violation
from zopyx_einvoice.report import (
    build_payload,
    de_number,
    fmt_amount,
    render_json,
    render_rich,
    render_text,
)


def test_de_number() -> None:
    assert de_number("402.22") == "402,22"
    assert de_number("1234.5") == "1.234,50"
    assert de_number("") == ""
    assert de_number("keine Zahl") == "keine Zahl"


def test_fmt_amount() -> None:
    assert fmt_amount("119.00", "EUR") == "119,00 EUR"
    assert fmt_amount("", "EUR") == ""


def _results() -> list[FileResult]:
    good = FileResult(
        path=Path("a/gueltig.xml"),
        status=Status.VALID,
        facts=Facts(
            number="RE-1",
            date="2026-04-03",
            profile="XRechnung 3.0",
            grand_total="119.00",
            currency="EUR",
            seller="Verkäufer GmbH",
            buyer="Kunde AG",
        ),
        duration=0.1,
    )
    bad = FileResult(
        path=Path("a/ungueltig.xml"),
        status=Status.INVALID,
        facts=Facts(
            number="RE-2",
            date="2026-04-05",
            profile="XRechnung 3.0",
            grand_total="119.00",
            currency="EUR",
        ),
        violations=[Violation(rule="BR-DE-24-a", text="Karte", description="Beschreibung")],
        duration=0.2,
    )
    scan = FileResult(
        path=Path("a/scan.pdf"),
        status=Status.NOT_ZUGFERD,
        error="Failed to parse invoice: PDF contains no embedded files",
        duration=0.05,
    )
    return [good, bad, scan]


def test_render_text_contains_status_and_violation() -> None:
    out = render_text(_results(), base=Path("a"))
    assert "[VALID] gueltig.xml | RE-1 | 119,00 EUR | XRechnung 3.0" in out
    assert "[INVALID] ungueltig.xml" in out
    assert "BR-DE-24-a: Karte" in out
    assert "[NOT_ZUGFERD] scan.pdf" in out


def test_render_json_payload() -> None:
    results = _results()
    summary = Summary.from_results(results)
    payload = build_payload(results, summary, base=Path("a"), einvoice={"version": "v0.1.1"})
    text = render_json(payload)
    data = json.loads(text)
    assert data["tool"] == "zopyx-einvoice"
    assert data["all_valid"] is False
    assert data["summary"]["total"] == 3
    assert data["einvoice"]["version"] == "v0.1.1"
    assert data["results"][1]["violations"][0]["rule"] == "BR-DE-24-a"


def test_render_rich_smoke() -> None:
    console = Console(record=True, width=120, no_color=True)
    results = _results()
    summary = Summary.from_results(results)
    render_rich(console, results, summary, base=Path("a"), einvoice_version="v0.1.1")
    out = console.export_text()
    assert "ZUGFeRD / Factur-X Prüfung" in out
    assert "1 ungültig" in out
    assert "BR-DE-24-a" in out
    assert "Karte" in out


def test_render_rich_quiet_hides_table() -> None:
    console = Console(record=True, width=120, no_color=True)
    results = _results()
    summary = Summary.from_results(results)
    render_rich(console, results, summary, base=Path("a"), quiet=True)
    out = console.export_text()
    assert "gueltig.xml" not in out.split("Details")[0]
    assert "1 ungültig" in out


def test_summary_all_valid_message() -> None:
    console = Console(record=True, width=120, no_color=True)
    results = [FileResult(path=Path("a/x.xml"), status=Status.VALID)]
    render_rich(console, results, Summary.from_results(results), base=Path("a"))
    assert "EN-16931-konform" in console.export_text()
