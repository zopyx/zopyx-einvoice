"""Zusätzliche Tests für Statusattribute, Fakten und Randfälle."""

from __future__ import annotations

from pathlib import Path

import pytest

from zopyx_einvoice.models import (
    Facts,
    FileResult,
    Status,
    Summary,
    Violation,
    _as_violations,
    classify,
)

P = Path("rechnung.xml")


@pytest.mark.parametrize(
    ("status", "label", "glyph", "style", "ok", "is_finding"),
    [
        (Status.VALID, "gültig", "✓", "green", True, False),
        (Status.INVALID, "ungültig", "✗", "red", False, True),
        (Status.NOT_ZUGFERD, "keine E-Rechnung", "–", "cyan", False, False),
        (Status.ERROR, "Fehler", "!", "yellow", False, True),
    ],
)
def test_status_attributes(
    status: Status, label: str, glyph: str, style: str, ok: bool, is_finding: bool
) -> None:
    assert status.label == label
    assert status.glyph == glyph
    assert status.style == style
    assert status.ok is ok
    assert status.is_finding is is_finding


def test_to_dict_with_error_and_warnings() -> None:
    result = FileResult(
        path=Path("/belege/kaputt.xml"),
        status=Status.ERROR,
        error="unexpected EOF",
        duration=0.123456,
        warnings=[Violation(rule="BR-1", text="Text", description="Beschreibung")],
    )
    payload = result.to_dict()
    assert payload["file"] == "/belege/kaputt.xml"
    assert payload["status"] == "error"
    assert payload["valid"] is False
    assert payload["error"] == "unexpected EOF"
    assert payload["duration_s"] == 0.123
    assert payload["warnings"] == [{"rule": "BR-1", "text": "Text", "description": "Beschreibung"}]
    assert payload["violations"] == []


def test_to_dict_without_error_sets_null() -> None:
    payload = FileResult(path=Path("a.xml"), status=Status.VALID).to_dict()
    assert payload["error"] is None
    assert payload["warnings"] == []


def test_to_dict_base_outside_path_keeps_absolute() -> None:
    payload = FileResult(path=Path("/a/b.xml"), status=Status.VALID).to_dict(base=Path("/c"))
    assert payload["file"] == "/a/b.xml"


@pytest.mark.parametrize("info", [None, {}])
def test_facts_from_info_missing(info: dict | None) -> None:
    assert Facts.from_info(info) == Facts()


def test_facts_without_lines_has_no_line_count() -> None:
    facts = Facts.from_info({"invoice": {"number": "RE-1"}})
    assert facts.number == "RE-1"
    assert facts.line_count is None


def test_facts_counts_lines_when_line_count_missing() -> None:
    facts = Facts.from_info({"invoice": {"lines": [{"id": "1"}, {"id": "2"}]}})
    assert facts.line_count == 2


def test_facts_ignores_line_count_of_wrong_type() -> None:
    facts = Facts.from_info({"invoice": {"line_count": "3", "lines": [{"id": "1"}]}})
    assert facts.line_count == 1


def test_facts_uses_due_payable_amount() -> None:
    facts = Facts.from_info({"invoice": {"totals": {"due_payable_amount": "5.00"}}})
    assert facts.grand_total == "5.00"


def test_as_violations_accepts_strings_and_ignores_junk() -> None:
    out = _as_violations(
        [
            "  Freitext  ",
            "",
            42,
            None,
            {"rule": " R-1 ", "text": " t ", "description": None},
        ]
    )
    assert [(v.rule, v.text, v.description) for v in out] == [
        ("", "Freitext", ""),
        ("R-1", "t", ""),
    ]


@pytest.mark.parametrize("items", [None, "kein list", {"rule": "R-1"}, 3])
def test_as_violations_non_list_returns_empty(items: object) -> None:
    assert _as_violations(items) == []


def test_classify_info_without_verdict() -> None:
    result = classify(P, info={"invoice": {"number": "RE-1"}}, validation={})
    assert result.status is Status.ERROR
    assert result.error == "einvoice validate lieferte kein Ergebnis"


def test_summary_all_valid() -> None:
    assert Summary().all_valid is False
    single = Summary.from_results([FileResult(path=P, status=Status.VALID)])
    assert single.all_valid is True
    mixed = Summary.from_results(
        [
            FileResult(path=P, status=Status.VALID),
            FileResult(path=P, status=Status.NOT_ZUGFERD),
        ]
    )
    assert mixed.all_valid is False
