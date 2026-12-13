# zopyx-einvoice

`zopyx-einvoice` prüft PDF- und XML-Rechnungen auf Konformität mit
**ZUGFeRD**, **Factur-X** und **XRechnung** nach **EN 16931** und gibt das
Ergebnis als lesbaren Report, als Klartext oder als JSON aus.

Die eigentliche Validierung übernimmt der Go-Validator
[`speedata/einvoice`](https://github.com/speedata/einvoice) mit den
EN-16931-Kernregeln, den PEPPOL-BIS-3.0-Regeln sowie den BR-HYBRID-Regeln für
die Einbettung in PDF. `zopyx-einvoice` übernimmt Dateiauswahl,
Parallelisierung, die Beschaffung der Binary und die Aufbereitung der
Ergebnisse.

![Ablauf der Prüfung](assets/ablauf.svg)

## Funktionsumfang

- **PDF und XML**: hybride ZUGFeRD-/Factur-X-PDFs werden einschließlich der
  XMP-Metadaten und des eingebetteten XML geprüft.
- **Verzeichnisse**: mit `-r` rekursiv, mehrere Pfade gemischt, doppelte
  Treffer werden über den aufgelösten Pfad entfernt.
- **Parallel**: mehrere Dateien gleichzeitig, mit Fortschrittsbalken.
- **Drei Ausgabeformate**: `rich` (Default), `text` für CI-Logs und `json`
  inklusive `--json-out`.
- **Kopfdaten im Report**: Rechnungsnummer, Datum, Verkäufer, Käufer, Profil,
  Summe und Positionszahl, dazu Regelverstöße mit Regel-ID und Beschreibung.
- **einvoice bei Bedarf**: `--install-einvoice` baut die Binary mit
  `go install`, ohne Go wird das vorgebaute Release-Binary geladen.
- **iCloud-tauglich**: dataless Dateien werden über `brctl download`
  materialisiert und der Aufruf wird wiederholt.
- **Exit-Codes** 0/1/2/3 für Skripte und CI.

## Schnellstart

```bash
uvx zopyx-einvoice Rechnung.pdf
```

```text
╭───────────── ZUGFeRD / Factur-X Prüfung ─────────────╮
│ 14 Datei(en) geprüft · einvoice v0.1.1 · 2.4 s       │
│                                                       │
│ ✓ 11 gültig   ✗ 2 ungültig   – 1 keine E-Rechnung     │
╰──────────────────────────  zopyx-einvoice 0.1.0 ─────╯
```

Voraussetzung ist eine erreichbare `einvoice`-Binary. Wie sie gefunden oder
beschafft wird, steht unter [Installation](installation.md). Alle Optionen und
Beispiele stehen unter [Benutzung](benutzung.md), die Formate und das
JSON-Schema unter [Ausgabeformate](ausgabe.md).

## Weiterlesen

- [Installation](installation.md) – Installation des Pakets und der
  `einvoice`-Binary
- [Benutzung](benutzung.md) – Optionen, Beispiele, Exit-Codes
- [Ausgabeformate](ausgabe.md) – Rich-Report, Klartext, JSON-Schema
- [E-Rechnung und Prüfung](einvoice.md) – Hintergrund zu EN 16931, ZUGFeRD,
  Factur-X, XRechnung und den Prüfregeln
- [Entwicklung](entwicklung.md) – lokales Setup, Tests, Doku-Build
