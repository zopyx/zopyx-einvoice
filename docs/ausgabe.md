# Ausgabeformate

`zopyx-einvoice` kennt drei Formate: `rich` (Default), `text` und `json`.
Unabhängig davon kann mit `--json-out DATEI` zusätzlich immer eine
JSON-Datei geschrieben werden.

## rich

Die Rich-Ausgabe besteht aus vier Teilen:

1. **Kopfpanel** mit Anzahl der geprüften Dateien, Version der
   `einvoice`-Binary, Laufzeit und einer Zusammenfassungszeile
   (gültig, ungültig, Fehler, keine E-Rechnung, Hinweise).
2. **Ergebnistabelle** mit Statuszeichen, Datei, Profil, Rechnungsnummer,
   Datum, Betrag und einer Bemerkung. Die Tabelle entfällt mit `-q`.
3. **Detailpanels** je Datei mit Befund oder Hinweis: Kopfdaten
   (Rechnungsnummer, Datum, Verkäufer, Käufer, Profil, Typ, Summe,
   Positionen), Fehlertext, Regelverstöße mit Regel-ID und Meldung sowie
   Hinweise. Mit `-v` erscheinen die Panels für alle Dateien außer denen ohne
   E-Rechnung.
4. **Schlusszeile**, die entweder die Konformität aller Dateien bestätigt oder
   die Zahl der Rechnungen mit Befunden nennt.

Statuszeichen: `✓` gültig, `✗` ungültig, `!` Fehler, `–` keine E-Rechnung.

## text

Ein Block pro Datei, danach eine Zusammenfassungszeile. Das Format ist für
CI-Logs gedacht und enthält keine Farben und keine Steuerzeichen.

```text
[VALID] 2026/04/RE-1001.pdf | RE-1001 | 402,22 EUR | ZUGFeRD 2.1
[INVALID] 2026/04/RE-1002.pdf | RE-1002 | 119,00 EUR | XRechnung 3.0
    BR-DE-24-a: Payment means code 48, 54, or 55 ...
# 2 Datei(en): 1 gültig, 1 ungültig, 0 Fehler, 0 ohne E-Rechnung, 0 Hinweis(e)
```

Kopfzeile je Datei: `[STATUS] Pfad | Rechnungsnummer | Betrag | Profil`.
Nicht vorhandene Angaben entfallen. Verstöße erscheinen eingerückt als
`Regel: Meldung`, Hinweise als `warning Regel: Meldung`.

## json

```json
{
  "tool": "zopyx-einvoice",
  "version": "0.1.0",
  "generated": "2026-12-13T10:15:42+01:00",
  "einvoice": {"path": "/Users/ajung/.local/bin/einvoice", "version": "einvoice v0.1.1", "origin": "PATH"},
  "summary": {
    "total": 2,
    "valid": 1,
    "invalid": 1,
    "not_zugferd": 0,
    "errors": 0,
    "violations": 2,
    "warnings": 0,
    "duration_s": 2.431
  },
  "all_valid": false,
  "results": [
    {
      "file": "2026/04/RE-1002.pdf",
      "status": "invalid",
      "valid": false,
      "error": null,
      "duration_s": 1.204,
      "invoice": {
        "number": "RE-1002",
        "date": "2026-04-05",
        "seller": "Beispiel GmbH",
        "buyer": "Muster AG",
        "profile": "XRechnung 3.0",
        "type": "380",
        "grand_total": "119.00",
        "currency": "EUR",
        "line_count": 3
      },
      "violations": [
        {"rule": "BR-DE-24-a", "text": "Payment means code 48, 54, or 55 ...", "description": "..."}
      ],
      "warnings": []
    }
  ]
}
```

### Felder auf oberster Ebene

| Feld | Inhalt |
| --- | --- |
| `tool` | fester Wert `zopyx-einvoice` |
| `version` | Version des Programms |
| `generated` | Zeitpunkt der Ausgabe mit Zeitzone (ISO 8601, sekundengenau) |
| `einvoice` | `path`, `version` und `origin` der verwendeten Binary |
| `summary` | Zählwerte über alle Dateien, siehe unten |
| `all_valid` | `true`, wenn mindestens eine Datei geprüft wurde und alle gültig sind |
| `results` | Liste der Dateiergebnisse in der Reihenfolge der Prüfung |

`origin` beschreibt, woher die Binary stammt: `--einvoice`,
`$ZOPYX_EINVOICE`, `PATH`, `Standardpfad`, `Cache`, `go install` oder
`Release-Download`.

### summary

| Feld | Inhalt |
| --- | --- |
| `total` | Anzahl geprüfter Dateien |
| `valid` | gültige Rechnungen |
| `invalid` | Rechnungen mit Regelverstößen |
| `not_zugferd` | Dateien ohne eingebettete E-Rechnung |
| `errors` | Dateien, die nicht prüfbar waren |
| `violations` | Summe aller Regelverstöße |
| `warnings` | Summe aller Hinweise |
| `duration_s` | summierte Prüfdauer in Sekunden |

### results[]

| Feld | Inhalt |
| --- | --- |
| `file` | Pfad relativ zum Arbeitsverzeichnis, sonst absolut |
| `status` | `valid`, `invalid`, `not_zugferd` oder `error` |
| `valid` | `true` nur bei Status `valid` |
| `error` | Fehlertext oder `null` |
| `duration_s` | Prüfdauer in Sekunden |
| `invoice` | Kopfdaten aus `einvoice info`; leere Strings, wenn nicht lesbar |
| `violations` | Liste aus `rule`, `text`, `description` |
| `warnings` | Liste aus `rule`, `text`, `description` |

### Statuswerte

- `valid` – die Rechnung ist nach den Regeln des erkannten Profils konform.
- `invalid` – die Rechnung ist lesbar, verletzt aber mindestens eine Regel.
- `not_zugferd` – die Datei enthält keine eingebettete E-Rechnung. Das trifft
  auf normale PDFs ohne ZUGFeRD-XML zu.
- `error` – die Datei war nicht lesbar oder nicht prüfbar, etwa bei
  beschädigtem XML oder einer unbekannten Antwort der Binary.

Die Zuordnung erfolgt anhand der Antworten von `einvoice info` und
`einvoice validate`: Liegen Regelverstöße vor, gilt die Rechnung als
`invalid`; meldet `validate` `valid: true`, gilt sie als `valid`. Fehlermeldungen,
die auf eine fehlende E-Rechnung hindeuten (etwa „no embedded files“ oder
„not a zugferd“), ergeben `not_zugferd`, alle übrigen `error`. Konnte `info`
die Rechnung lesen, `validate` aber kein Urteil liefern, wird die Datei als
`error` mit dem Hinweis „einvoice validate lieferte kein Ergebnis“ geführt.
