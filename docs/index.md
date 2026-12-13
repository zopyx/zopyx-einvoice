# zopyx-einvoice

<div class="hero" markdown>

**Rechnungen prüfen, bevor die Buchhaltung es merkt.**
`zopyx-einvoice` validiert PDF- und XML-Rechnungen gegen ZUGFeRD, Factur-X und
XRechnung (EN 16931) und zeigt in einem Durchlauf, welche Datei konform ist –
und welche Regel warum verletzt wird.

[Installieren](installation.md){ .md-button .md-button--primary }
[Benutzung](benutzung.md){ .md-button }
[GitHub](https://github.com/zopyx/zopyx-einvoice){ .md-button }

</div>

```console
$ zopyx-einvoice .   # oder: uvx zopyx-einvoice ~/Documents/Rechnungen/2026/04
╭───────────────────────── ZUGFeRD / Factur-X Prüfung ─────────────────────────╮
│ 3 Datei(en) geprüft · einvoice v0.1.1 · 0.1 s                                │
│                                                                              │
│ ✓ 1 gültig   ✗ 1 ungültig   – 1 keine E-Rechnung                             │
╰─────────────────────────────────────────────────────── zopyx-einvoice 0.1.0 ─╯

1 Rechnung(en) mit Befunden, 1 ohne eingebettete E-Rechnung.
```

![Ablauf der Prüfung](assets/ablauf.svg)

## Was es kann

<div class="grid cards" markdown>

-   :material-file-document-check-outline:{ .lg .middle } **PDF und XML**

    ---

    Hybride ZUGFeRD-/Factur-X-PDFs werden inklusive XMP-Metadaten und
    eingebettetem XML geprüft – nicht nur das sichtbare PDF.

-   :material-format-list-checks:{ .lg .middle } **Regelverstöße mit ID**

    ---

    Jeder Befund kommt mit Regel-ID (`BR-DE-24-a`), Meldung und Klartext-
    Beschreibung, gruppiert je Datei.

-   :material-flash:{ .lg .middle } **Parallel und schnell**

    ---

    Mehrere Dateien gleichzeitig, ganze Verzeichnisse mit `-r`, dedupliziert
    über den aufgelösten Pfad.

-   :material-export-variant:{ .lg .middle } **Drei Ausgabeformate**

    ---

    Rich-Report für Menschen, Klartext für CI-Logs, JSON (`--json-out`) für
    die Weiterverarbeitung.

-   :material-download-network:{ .lg .middle } **einvoice bei Bedarf**

    ---

    Fehlt die Validator-Binary, baut `--install-einvoice` sie per
    `go install` – ohne Go wird das Release-Binary geladen.

-   :material-cloud-check-outline:{ .lg .middle } **Exit-Codes für CI**

    ---

    `0` konform, `1` Befund, `2` Aufruffehler, `3` Validator fehlt – direkt
    als Gate in Pipelines nutzbar.

</div>

## Wie es arbeitet

`zopyx-einvoice` ruft für jede Datei `einvoice info` und `einvoice validate`
auf, klassifiziert das Ergebnis und rendert es. Die Validierung selbst
übernimmt der Go-Validator [speedata/einvoice](https://github.com/speedata/einvoice)
mit den EN-16931-Kernregeln, PEPPOL BIS 3.0, den deutschen BR-DE-Regeln und
den BR-HYBRID-Regeln für die PDF-Einbettung.

## Weiterlesen

- [Installation](installation.md) – Paket und `einvoice`-Binary einrichten
- [Benutzung](benutzung.md) – Optionen, Beispiele, Exit-Codes
- [Ausgabeformate](ausgabe.md) – Rich-Report, Klartext, JSON-Schema
- [E-Rechnung und Prüfung](einvoice.md) – Hintergrund zu EN 16931, ZUGFeRD,
  Factur-X, XRechnung
- [Entwicklung](entwicklung.md) – lokales Setup, Tests, Doku-Build
- [Changelog](changelog.md) – Änderungen je Version
