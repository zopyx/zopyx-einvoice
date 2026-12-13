"""Zusätzliche Tests der Ausgabeformate: Panels, Tabelle und Randfälle."""

from __future__ import annotations

from pathlib import Path

import pytest
from rich.console import Console

from zopyx_einvoice.models import Facts, FileResult, Status, Summary, Violation
from zopyx_einvoice.report import (
    _status_text,
    de_number,
    detail_panel,
    render_rich,
    render_text,
    results_table,
    summary_line,
)


def _render(renderable: object) -> str:
    console = Console(record=True, width=120, no_color=True)
    console.print(renderable)
    return console.export_text()


def test_de_number_negative_and_invalid() -> None:
    assert de_number("-1234.5") == "-1.234,50"
    assert de_number("-0.5") == "-0,50"
    assert de_number(" 42 ") == "42,00"
    assert de_number("12,34") == "12,34"
    assert de_number("   ") == ""


def test_status_text_composition() -> None:
    text = _status_text(FileResult(path=Path("a.xml"), status=Status.VALID))
    assert text.plain == "✓ gültig"
    assert text.style == "bold green"


def test_detail_panel_error() -> None:
    result = FileResult(
        path=Path("/belege/kaputt.xml"),
        status=Status.ERROR,
        error="Failed to parse invoice: unexpected EOF",
    )
    out = _render(detail_panel(result))
    assert "kaputt.xml" in out
    assert "Failed to parse invoice: unexpected EOF" in out


def test_detail_panel_not_zugferd() -> None:
    result = FileResult(
        path=Path("/belege/scan.pdf"),
        status=Status.NOT_ZUGFERD,
        error="PDF contains no embedded files (not a ZUGFeRD/Factur-X invoice)",
    )
    out = _render(detail_panel(result, base=Path("/belege")))
    assert "scan.pdf" in out
    assert "no embedded files" in out


def test_detail_panel_verbose_shows_text_and_description() -> None:
    result = FileResult(
        path=Path("ungueltig.xml"),
        status=Status.INVALID,
        facts=Facts(number="RE-2"),
        violations=[
            Violation(
                rule="BR-DE-24-a",
                text="Karte erfordert BG-18",
                description="Payment card needs BG-18",
            )
        ],
    )
    out = _render(detail_panel(result, verbose=True))
    assert "Karte erfordert BG-18" in out
    assert "Payment card needs BG-18" in out


def test_detail_panel_without_verbose_hides_description() -> None:
    result = FileResult(
        path=Path("ungueltig.xml"),
        status=Status.INVALID,
        violations=[
            Violation(
                rule="BR-DE-24-a",
                text="Karte erfordert BG-18",
                description="Payment card needs BG-18",
            )
        ],
    )
    out = _render(detail_panel(result))
    assert "Karte erfordert BG-18" in out
    assert "Payment card needs BG-18" not in out


def test_detail_panel_warnings() -> None:
    result = FileResult(
        path=Path("warnung.xml"),
        status=Status.VALID,
        warnings=[
            Violation(rule="BR-DE-99", text="Hinweis zum Feld"),
            Violation(rule="BR-DE-98", text="Zweiter Hinweis"),
        ],
    )
    out = _render(detail_panel(result))
    assert "2 Hinweis(e)" in out
    assert "BR-DE-99 Hinweis zum Feld" in out
    assert "BR-DE-98 Zweiter Hinweis" in out


def test_summary_line_with_warnings() -> None:
    summary = Summary(total=3, valid=2, invalid=1, warnings=2)
    plain = summary_line(summary).plain
    assert "✓ 2 gültig" in plain
    assert "✗ 1 ungültig" in plain
    assert "2 Hinweis(e)" in plain


def test_summary_line_empty() -> None:
    assert summary_line(Summary()).plain == ""


def test_results_table_content() -> None:
    results = [
        FileResult(
            path=Path("a/gueltig.xml"),
            status=Status.VALID,
            facts=Facts(
                number="RE-1",
                date="2026-04-03",
                profile="XRechnung 3.0",
                grand_total="119.00",
                currency="EUR",
            ),
        ),
        FileResult(
            path=Path("a/ungueltig.xml"),
            status=Status.INVALID,
            facts=Facts(number="RE-2"),
            violations=[
                Violation(rule="BR-1", text="eins"),
                Violation(rule="BR-2", text="zwei"),
            ],
        ),
        FileResult(path=Path("a/kaputt.xml"), status=Status.ERROR, error="EOF"),
        FileResult(path=Path("a/scan.pdf"), status=Status.NOT_ZUGFERD),
        FileResult(
            path=Path("a/warnung.xml"),
            status=Status.VALID,
            warnings=[Violation(rule="BR-9", text="Hinweis")],
        ),
    ]
    # breite Tabelle, damit keine Spalte abgeschnitten wird
    table = results_table(results, base=Path("a"), width=110)
    out = _render(table)
    assert table.row_count == 5
    assert "gueltig.xml" in out
    assert "XRechnung" in out
    assert "RE-1" in out
    assert "2026-04-03" in out
    assert "119,00 EUR" in out
    assert "2 Verstöße" in out
    assert "nicht lesbar" in out
    assert "kein eingebettetes XML" in out
    assert "1 Hinweis" in out


def test_render_text_includes_warnings() -> None:
    result = FileResult(
        path=Path("a/warnung.xml"),
        status=Status.VALID,
        warnings=[Violation(rule="BR-DE-99", text="Hinweis zum Feld")],
    )
    out = render_text([result], base=Path("a"))
    assert "[VALID] warnung.xml" in out
    assert "warning BR-DE-99: Hinweis zum Feld" in out


def test_render_text_uses_description_without_text() -> None:
    result = FileResult(
        path=Path("a/ungueltig.xml"),
        status=Status.INVALID,
        violations=[Violation(rule="BR-1", description="Nur Beschreibung")],
    )
    out = render_text([result], base=Path("a"))
    assert "BR-1: Nur Beschreibung" in out


def test_render_rich_message_without_not_zugferd() -> None:
    console = Console(record=True, width=120, no_color=True)
    results = [
        FileResult(
            path=Path("a/ungueltig.xml"),
            status=Status.INVALID,
            violations=[Violation(rule="BR-1", text="Verstoß")],
        )
    ]
    render_rich(console, results, Summary.from_results(results), base=Path("a"))
    out = console.export_text()
    assert "1 Rechnung(en) mit Befunden." in out
    assert "ohne eingebettete E-Rechnung" not in out


@pytest.mark.parametrize(
    ("status", "error"),
    [(Status.ERROR, "kaputt"), (Status.NOT_ZUGFERD, "kein XML")],
)
def test_detail_panel_error_variants_render(status: Status, error: str) -> None:
    out = _render(detail_panel(FileResult(path=Path("a.pdf"), status=status, error=error)))
    assert error in out
