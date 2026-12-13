"""Tests für Statusklassifizierung und Zusammenfassung."""

from __future__ import annotations

from pathlib import Path

from zopyx_einvoice.models import Facts, FileResult, Status, Summary, classify

P = Path("rechnung.xml")


def test_classify_valid() -> None:
    result = classify(
        P,
        info={"invoice": {"number": "RE-1"}},
        validation={"valid": True, "violations": []},
    )
    assert result.status is Status.VALID
    assert result.error == ""
    assert result.facts.number == "RE-1"


def test_classify_invalid_with_violations() -> None:
    result = classify(
        P,
        info={"invoice": {"number": "RE-2"}},
        validation={
            "valid": False,
            "violations": [{"rule": "BR-DE-24-a", "text": "Karte", "description": "Beschreibung"}],
        },
    )
    assert result.status is Status.INVALID
    assert result.violations[0].rule == "BR-DE-24-a"
    assert result.violations[0].description == "Beschreibung"


def test_classify_pdf_without_embedded_xml() -> None:
    error = (
        "Failed to parse invoice: PDF contains no embedded files (not a ZUGFeRD/Factur-X invoice)"
    )
    result = classify(P, info={"error": error}, validation={"error": error, "valid": False})
    assert result.status is Status.NOT_ZUGFERD
    assert "no embedded files" in result.error


def test_classify_parse_error() -> None:
    result = classify(P, info={"error": "Failed to parse invoice: unexpected EOF"}, validation=None)
    assert result.status is Status.ERROR


def test_classify_without_any_output() -> None:
    result = classify(P, info=None, validation=None)
    assert result.status is Status.ERROR
    assert result.error


def test_classify_warns_but_valid() -> None:
    result = classify(
        P,
        info={"invoice": {"number": "RE-3"}},
        validation={
            "valid": True,
            "violations": [],
            "warnings": [{"rule": "BR-CO-10", "text": "x"}],
        },
    )
    assert result.status is Status.VALID
    assert result.has_warnings
    assert len(result.warnings) == 1


def test_facts_from_info() -> None:
    facts = Facts.from_info(
        {
            "invoice": {
                "number": "RE-9",
                "date": "2026-04-05",
                "currency": "EUR",
                "profile": "ZUGFeRD 2.1",
                "seller": {"name": "Verkäufer"},
                "buyer": {"name": "Käufer"},
                "totals": {"grand_total": "119.00"},
                "lines": [{"id": "1"}],
            }
        }
    )
    assert facts.number == "RE-9"
    assert facts.seller == "Verkäufer"
    assert facts.grand_total == "119.00"
    assert facts.line_count == 1


def test_summary_counts() -> None:
    results = [
        FileResult(path=Path("a"), status=Status.VALID),
        FileResult(path=Path("b"), status=Status.INVALID),
        FileResult(path=Path("c"), status=Status.NOT_ZUGFERD),
        FileResult(path=Path("d"), status=Status.ERROR),
    ]
    summary = Summary.from_results(results)
    assert summary.total == 4
    assert (summary.valid, summary.invalid, summary.not_zugferd, summary.errors) == (1, 1, 1, 1)
    assert not summary.all_valid


def test_result_to_dict_relative_path(tmp_path: Path) -> None:
    path = tmp_path / "sub" / "rechnung.xml"
    result = FileResult(path=path, status=Status.VALID)
    payload = result.to_dict(base=tmp_path)
    assert payload["file"] == "sub/rechnung.xml"
    assert payload["valid"] is True
    assert payload["status"] == "valid"
