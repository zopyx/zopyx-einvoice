# Benutzung

## Aufruf

```text
zopyx-einvoice [PATH ...] [Optionen]
```

`PATH` ist eine oder mehrere Dateien und/oder Verzeichnisse. Ohne Pfadangabe
gibt das Programm die Hilfe aus und endet mit Exit-Code 2.

## Beispiele

```bash
# einzelne Datei
zopyx-einvoice Rechnung.pdf

# ganzes Verzeichnis rekursiv, mehrere Pfade gemischt
zopyx-einvoice ~/Documents/Rechnungen/2026/04 -r ~/Downloads/RE-4711.xml

# Maschinenlesbar für die Weiterverarbeitung
zopyx-einvoice Belege/ -r --format json --json-out pruefung.json

# CI: nur Klartext, Abbruch bei jedem Befund (Exit-Code 1)
zopyx-einvoice Rechnungen/ -r --format text -q

# einvoice bei Bedarf bauen
zopyx-einvoice --install-einvoice --recursive Belege/
```

## Optionen

| Option | Bedeutung |
| --- | --- |
| `PATH ...` | Datei(en) und/oder Verzeichnis(se) |
| `-r`, `--recursive` | Verzeichnisse rekursiv durchsuchen |
| `-j N`, `--jobs N` | parallele Prüfungen (Default: 8) |
| `--format {rich,text,json}` | Ausgabeformat (Default: `rich`) |
| `--json-out DATEI` | Ergebnis zusätzlich als JSON-Datei schreiben |
| `-v`, `--verbose` | Details für alle Dateien anzeigen |
| `-q`, `--quiet` | nur Zusammenfassung ausgeben |
| `--no-progress` | keinen Fortschrittsbalken zeigen |
| `--no-color` | Ausgabe ohne Farben |
| `--fail-on-warning` | auch bei Warnungen (Hinweisen) mit Exit-Code 1 beenden |
| `--einvoice BINARY` | Pfad zur einvoice-Binary |
| `--install-einvoice` | einvoice bei Bedarf automatisch beschaffen |
| `--einvoice-version TAG` | Version für Build/Download (Default: `latest`) |
| `--version` | Version des Programms ausgeben |

`--jobs 0` (der Default) bedeutet acht parallele Prüfungen; jeder Wert größer
null wird als Obergrenze für gleichzeitig laufende `einvoice`-Aufrufe
verwendet.

## Dateiauswahl

- Ohne `-r` werden Verzeichnisse nur in der obersten Ebene gelesen; mit `-r`
  werden alle Unterverzeichnisse einbezogen.
- In Verzeichnissen zählen nur Dateien mit der Endung `.pdf` oder `.xml`
  (Groß-/Kleinschreibung ist unerheblich). Versteckte Dateien und
  Verzeichnisse werden übersprungen.
- Explizit genannte Dateien werden unabhängig von ihrer Endung geprüft.
- Mehrfach genannte Dateien (etwa direkt und zugleich über ihr Verzeichnis)
  werden über den aufgelösten Pfad zusammengefasst.
- Die Ausgabe ist nach Verzeichnis und Dateiname sortiert.
- Nicht existierende Pfade werden nur dann gemeldet, wenn aus allen Angaben
  zusammen keine prüfbare Datei übrig bleibt. In diesem Fall endet das
  Programm mit Exit-Code 2.

## Fortschrittsanzeige

Der Fortschrittsbalken erscheint nur, wenn das Format `rich` ist, die Ausgabe
in ein Terminal geht und weder `-q` noch `--no-progress` gesetzt ist. In
Umleitungen und CI-Logs unterbleibt er automatisch.

## Exit-Codes

| Code | Bedeutung |
| --- | --- |
| 0 | alle geprüften Dateien sind konform |
| 1 | mindestens eine Datei mit Befund (ungültig, Fehler oder keine E-Rechnung) |
| 2 | Aufruffehler / keine Dateien gefunden |
| 3 | `einvoice` fehlt und konnte nicht beschafft werden |
| 130 | Abbruch mit Strg+C |

Mit `--fail-on-warning` führt zusätzlich jeder Hinweis (Warnung) zu Exit-Code
1. Ohne diese Option beeinflussen Hinweise den Exit-Code nicht.

## Gut zu wissen

- `--json-out` wird unabhängig vom gewählten Ausgabeformat geschrieben, immer
  als UTF-8 mit eingerücktem JSON. `~` im Dateinamen wird expandiert.
- `-q` unterdrückt in der Rich-Ausgabe die Ergebnistabelle; die
  Zusammenfassung bleibt sichtbar. Bei `--format text` bleiben die
  Einzelzeilen erhalten.
- `-v` zeigt in der Rich-Ausgabe Details für alle Dateien außer denen ohne
  E-Rechnung; ohne `-v` erscheinen Detailpanels nur für Dateien mit Befund
  oder Hinweis.
- Pro Lauf wird die einvoice-Binary genau einmal aufgelöst, unabhängig davon,
  wie viele Dateien geprüft werden.
