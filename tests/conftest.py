"""Gemeinsame Fixtures: Fake-einvoice-Binary und Beispieldateien."""

from __future__ import annotations

import json
import stat
import sys
from pathlib import Path
from typing import Any

import pytest

DATA = Path(__file__).parent / "data"

# Die Antworten liegen neben der Binary in ``einvoice.json``; das Skript selbst
# enthält keine einzusetzenden Werte.
FAKE_SOURCE = '''#!__PYTHON__
"""Minimaler einvoice-Ersatz für Tests (liest Antworten aus einvoice.json)."""
import json
import sys
from pathlib import Path

PAYLOADS = json.loads(Path(__file__).with_name("einvoice.json").read_text(encoding="utf-8"))


def main(argv):
    if len(argv) < 2:
        print("usage: einvoice <command> [options] <file>", file=sys.stderr)
        return 1
    command = argv[1]
    if command == "version":
        print("einvoice v0.0.0-fake")
        return 0
    path = Path(argv[-1])
    payload = PAYLOADS.get(path.name)
    if payload is None:
        error = "Failed to parse invoice: unbekannte Datei"
        payload = {"info": {"file": path.name, "error": error},
                   "validate": {"file": path.name, "valid": False, "error": error}}
    if command == "info":
        print(json.dumps(payload["info"], ensure_ascii=False, indent=2))
        return 0 if "invoice" in payload["info"] else 1
    if command == "validate":
        print(json.dumps(payload["validate"], ensure_ascii=False, indent=2))
        return 2 if payload["validate"].get("violations") else 0
    print("unknown command " + command, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
'''


@pytest.fixture
def invoice_payloads() -> dict[str, dict[str, Any]]:
    """Standardantworten für die Testdateien."""
    return {
        "gueltig.xml": {
            "info": {
                "file": "gueltig.xml",
                "invoice": {
                    "number": "RE-1001",
                    "date": "2026-04-03",
                    "currency": "EUR",
                    "profile": "XRechnung 3.0",
                    "type": "Commercial invoice",
                    "seller": {"name": "Beispiel Software GmbH"},
                    "buyer": {"name": "Musterkunde AG"},
                    "totals": {
                        "line_total": "100.00",
                        "tax_total": "19.00",
                        "grand_total": "119.00",
                        "due_payable_amount": "119.00",
                    },
                    "lines": [{"id": "1", "name": "Softwareentwicklung"}],
                    "line_count": 1,
                },
            },
            "validate": {
                "file": "gueltig.xml",
                "invoice": {"number": "RE-1001", "date": "2026-04-03", "total": "119.00"},
                "violations": [],
                "valid": True,
            },
        },
        "ungueltig.xml": {
            "info": {
                "file": "ungueltig.xml",
                "invoice": {
                    "number": "RE-1002",
                    "date": "2026-04-05",
                    "currency": "EUR",
                    "profile": "XRechnung 3.0",
                    "seller": {"name": "Beispiel Software GmbH"},
                    "buyer": {"name": "Musterkunde AG"},
                    "totals": {"grand_total": "119.00"},
                },
            },
            "validate": {
                "file": "ungueltig.xml",
                "invoice": {"number": "RE-1002", "total": "119.00"},
                "violations": [
                    {
                        "rule": "BR-DE-24-a",
                        "description": "Kartenzahlung erfordert BG-18.",
                        "text": "Payment card requires BG-18 PAYMENT CARD INFORMATION",
                    },
                    {
                        "rule": "BR-DE-24-b",
                        "description": "Kartenzahlung darf BG-17 nicht enthalten.",
                        "text": "must not contain BG-17 CREDIT TRANSFER",
                    },
                ],
                "valid": False,
            },
        },
        "scan.pdf": {
            "info": {
                "file": "scan.pdf",
                "error": "Failed to parse invoice: PDF contains no embedded files "
                "(not a ZUGFeRD/Factur-X invoice)",
            },
            "validate": {
                "file": "scan.pdf",
                "error": "Failed to parse invoice: PDF contains no embedded files "
                "(not a ZUGFeRD/Factur-X invoice)",
                "valid": False,
            },
        },
        "kaputt.xml": {
            "info": {"file": "kaputt.xml", "error": "Failed to parse invoice: unexpected EOF"},
            "validate": {
                "file": "kaputt.xml",
                "error": "Failed to parse invoice: unexpected EOF",
                "valid": False,
            },
        },
    }


@pytest.fixture
def fake_einvoice(tmp_path: Path, invoice_payloads: dict[str, Any]) -> Path:
    """Legt ein ausführbares Fake-Binary inklusive Antwortdatei ab."""
    payload_file = tmp_path / "einvoice.json"
    payload_file.write_text(json.dumps(invoice_payloads, ensure_ascii=False), encoding="utf-8")
    binary = tmp_path / "einvoice"
    binary.write_text(FAKE_SOURCE.replace("__PYTHON__", sys.executable), encoding="utf-8")
    binary.chmod(binary.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return binary


@pytest.fixture
def invoice_dir(tmp_path: Path) -> Path:
    """Verzeichnis mit Testrechnungen (Inhalt ist für das Fake-Binary irrelevant)."""
    directory = tmp_path / "rechnungen"
    directory.mkdir()
    for name in ("gueltig.xml", "ungueltig.xml", "scan.pdf", "kaputt.xml"):
        (directory / name).write_text("<dummy/>" if name.endswith(".xml") else "%PDF-1.4\n")
    return directory
