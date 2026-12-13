# zopyx-einvoice

[![CI](https://github.com/zopyx/zopyx-einvoice/actions/workflows/ci.yml/badge.svg)](https://github.com/zopyx/zopyx-einvoice/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/zopyx-einvoice.svg)](https://pypi.org/project/zopyx-einvoice/)
[![Python](https://img.shields.io/badge/python-3.13%20%7C%203.14%20%7C%203.15-blue.svg)](https://pypi.org/project/zopyx-einvoice/)
[![coverage](https://img.shields.io/badge/coverage-%E2%89%A590%25-brightgreen.svg)](#tests-und-testabdeckung)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Docs](https://img.shields.io/badge/docs-zopyx.github.io-blue.svg)](https://zopyx.github.io/zopyx-einvoice/)

<img src="docs/assets/ablauf.svg" alt="Ablauf: Rechnungen werden parallel von einvoice info und einvoice validate geprüft, klassifiziert und als Rich-Report, Text oder JSON ausgegeben" width="100%">

Prüft PDF- und XML-Rechnungen auf **ZUGFeRD-/Factur-X-/XRechnung-Konformität (EN 16931)**
und liefert einen lesbaren Rich-Report, Klartext oder JSON.

Die eigentliche Prüfung übernimmt der Go-Validator
[`speedata/einvoice`](https://github.com/speedata/einvoice) (`einvoice validate` mit
EN-16931-Kernregeln, PEPPOL-BIS-3.0- und länderspezifischen Regeln sowie den
BR-HYBRID-Regeln für die PDF-Einbettung). `zopyx-einvoice` kümmert sich um
Dateiauswahl, Parallelisierung, Binary-Beschaffung und Aufbereitung der Ergebnisse.

## Features

- **PDF und XML** – hybride ZUGFeRD-/Factur-X-PDFs werden inklusive der XMP-Metadaten
  und des eingebetteten XML geprüft (`fx:ConformanceLevel`, `AFRelationship`, PDF/A-Teil).
- **Verzeichnisse** mit `-r`, mehrere Pfade gemischt, Dedupe über den aufgelösten Pfad.
- **Parallel** – mehrere Dateien gleichzeitig, Fortschrittsbalken von Rich.
- **Drei Ausgabeformate** – `rich` (Default), `text` (CI-Logs) und `json` (`--json-out`).
- **Kopfdaten im Report** – Rechnungsnummer, Datum, Verkäufer/Käufer, Profil, Summe,
  Positionszahl, jeweils mit Regelverstößen (Regel-ID + Beschreibung).
- **einvoice bei Bedarf** – `--install-einvoice` baut die Binary mit `go install`
  (Fallback: vorgebautes Release-Binary, falls kein Go vorhanden ist).
- **iCloud-tauglich** – dataless Dateien werden über `brctl download` materialisiert
  und der Aufruf wird wiederholt, statt mit `EDEADLK` abzubrechen.
- **Saubere Exit-Codes** für Skripte und CI.

## Installation

```bash
uvx zopyx-einvoice --help              # ohne Installation ausprobieren
uv tool install zopyx-einvoice         # dauerhaft installieren
pipx install zopyx-einvoice            # Alternative
```

Vorabversionen liegen auf TestPyPI:

```bash
uvx --index-url https://test.pypi.org/simple/ \
    --extra-index-url https://pypi.org/simple/ zopyx-einvoice --version
```

Voraussetzung ist eine erreichbare `einvoice`-Binary:

```bash
# Variante 1: selbst bauen (Go erforderlich)
go install github.com/speedata/einvoice/cmd/einvoice@latest

# Variante 2: zopyx-einvoice beschafft sie bei Bedarf
zopyx-einvoice --install-einvoice Rechnung.pdf

# Variante 3: explizit auf eine Binary zeigen
ZOPYX_EINVOICE=/pfad/zu/einvoice zopyx-einvoice Rechnung.pdf
```

Gesucht wird in dieser Reihenfolge: `--einvoice`, `$ZOPYX_EINVOICE`, `PATH`,
`~/bin`, `~/.local/bin`, `/opt/homebrew/bin`, `/usr/local/bin`, dann das
Cache-Verzeichnis (`~/Library/Caches/zopyx-einvoice/bin` bzw.
`$XDG_CACHE_HOME/zopyx-einvoice/bin`).

## Benutzung

```bash
# einzelne Datei
zopyx-einvoice Rechnung.pdf

# ganzes Verzeichnis rekursiv, mehrere Pfade gemischt
zopyx-einvoice ~/Documents/Rechnungen/2026/04 -r ~/Downloads/RE-4711.xml

# Maschinenlesbar für die Weiterverarbeitung
zopyx-einvoice Belege/ -r --format json --json-out pruefung.json

# CI: nur Klartext, Abbruch bei jedem Befund (Exit-Code 1)
zopyx-einvoice Rechnungen/ -r --format text -q
```

Beispielausgabe (`zopyx-einvoice .` in einem Verzeichnis mit einer gültigen, einer
fehlerhaften XRechnung und einem PDF ohne eingebettetes XML):

```console
╭─────────────────────────────────── ZUGFeRD / Factur-X Prüfung ───────────────────────────────────╮
│ 3 Datei(en) geprüft · einvoice v0.1.1 · 0.1 s                                                    │
│                                                                                                  │
│ ✓ 1 gültig   ✗ 1 ungültig   – 1 keine E-Rechnung                                                 │
╰─────────────────────────────────────────────────────────────────────────── zopyx-einvoice 0.1.0 ─╯

     Datei             Profil            Rechnung          Datum            Betrag   Bemerkung
────────────────────────────────────────────────────────────────────────────────────────────────────
✓    RE-1001.xml       XRechnung 3.0     RE-2026-0001      2026-04-05   119,00 EUR   —
✗    RE-1002.xml       XRechnung 3.0     RE-1002           2026-04-05   119,00 EUR   1 Verstoß
–    scan.pdf          —                 —                 —                     —   kein eingebett…
Details
╭─ ✗ RE-1002.xml ──────────────────────────────────────────────────────────────────────────────────╮
│ Rechnung    RE-1002                                                                              │
│ Datum       2026-04-05                                                                           │
│ Verkäufer   Beispiel Software GmbH                                                               │
│ Käufer      Musterkunde AG                                                                       │
│ Profil      XRechnung 3.0                                                                        │
│ Typ         Standard Invoice                                                                     │
│ Summe       119,00 EUR                                                                           │
│ Positionen  1                                                                                    │
│                                                                                                  │
│ 1 Regelverstoß/Verstöße                                                                          │
│ Regel            Befund                                                                          │
│ ──────────────────────────────────────────────────────────────────────────────────────────────── │
│ BR-CO-16         Due payable amount 120 does not match GrandTotal - TotalPrepaid +               │
│                  RoundingAmount = 119 (with rounding)                                            │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
1 Rechnung(en) mit Befunden, 1 ohne eingebettete E-Rechnung.
```

### Optionen

| Option | Bedeutung |
| --- | --- |
| `-r`, `--recursive` | Verzeichnisse rekursiv durchsuchen |
| `-j`, `--jobs N` | parallele Prüfungen (Default 8) |
| `--format {rich,text,json}` | Ausgabeformat |
| `--json-out DATEI` | Ergebnis zusätzlich als JSON schreiben |
| `-v`, `--verbose` | Details (inkl. Rechnungsdaten) für alle Dateien |
| `-q`, `--quiet` | nur Zusammenfassung |
| `--no-progress`, `--no-color` | Darstellung |
| `--fail-on-warning` | Exit-Code 1 auch bei Warnungen |
| `--einvoice BINARY` | Pfad zur einvoice-Binary |
| `--install-einvoice` | Binary bei Bedarf bauen/herunterladen |
| `--einvoice-version TAG` | Version für Build/Download (Default `latest`) |

### Exit-Codes

| Code | Bedeutung |
| --- | --- |
| 0 | alle Dateien konform |
| 1 | mindestens ein Befund (ungültig, Fehler oder kein E-Rechnungsteil) |
| 2 | Aufruffehler / keine prüfbaren Dateien |
| 3 | `einvoice` fehlt und konnte nicht beschafft werden |

## JSON-Ausgabe

```json
{
  "tool": "zopyx-einvoice",
  "version": "0.1.0",
  "summary": {"total": 1, "valid": 0, "invalid": 1, "violations": 2},
  "all_valid": false,
  "results": [
    {
      "file": "2026/04/RE-1002.pdf",
      "status": "invalid",
      "valid": false,
      "invoice": {"number": "RE-1002", "date": "2026-04-05", "grand_total": "119.00"},
      "violations": [
        {"rule": "BR-DE-24-a", "text": "Payment means code 48, 54, or 55 ..."}
      ]
    }
  ]
}
```

Der Status ist einer von `valid`, `invalid`, `not_zugferd` (Datei enthält keine
eingebettete E-Rechnung) oder `error` (Datei nicht lesbar/parsebar).

## Dokumentation

Ausführliche Doku: <https://zopyx.github.io/zopyx-einvoice/>

## Entwicklung

```bash
git clone git@github.com:zopyx/zopyx-einvoice.git
cd zopyx-einvoice
uv sync
uv run pytest                     # Unit- + Integrationstests, mit Coverage
uv run pytest -m "not integration"  # nur Unit-Tests (ohne einvoice-Binary)
uv run ruff check . && uv run ruff format --check .
uv run --group docs mkdocs serve  # lokale Doku
```

Alternativ über das [`Makefile`](Makefile): `make test`, `make lint`, `make docs`,
`make build`.

Integrationstests laufen nur, wenn eine `einvoice`-Binary verfügbar ist
(sonst überspringen sie sich). In der CI baut der Job `integration` die Binary
per `go install` und führt sie aus.

## Tests und Testabdeckung

Die Testsuite deckt alle vier Ergebniszustände, die CLI-Optionen und
Exit-Codes, die Dateiauswahl inklusive Dedupe und Pfadkürzung, die
einvoice-Beschaffung (go install, Release-Download, Fehlerpfade), den
Wiederholungsmechanismus für dataless iCloud-Dateien sowie die drei
Ausgabeformate ab. Netzwerk- und Go-Aufrufe sind in den Tests gemockt, die
Integrationstests laufen gegen eine echte `einvoice`-Binary.

```bash
uv run pytest --cov --cov-report=term-missing   # Coverage-Bericht
uv run coverage html && open htmlcov/index.html  # HTML-Bericht
```

Die Zeilenabdeckung liegt bei über 90 %; der CI-Job schlägt fehl, wenn sie
unter diesen Wert fällt. Details je Modul stehen im Job-Log.

## Mitwirken

- [`CONTRIBUTING.md`](CONTRIBUTING.md) – Setup, Commit-Konventionen, PR-Ablauf
- [`SECURITY.md`](SECURITY.md) – Schwachstellen bitte per E-Mail, nicht als Issue
- [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) – Verhaltenskodex
- [`CHANGELOG.md`](CHANGELOG.md) – Änderungen je Version

## Lizenz

MIT – siehe [LICENSE](LICENSE). Die geprüfte `einvoice`-Binary ist ein separates
Projekt von speedata (BSD-3-Clause) und wird nicht mitgeliefert.
