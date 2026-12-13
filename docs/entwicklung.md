# Entwicklung

## Lokales Setup

```bash
git clone git@github.com:zopyx/zopyx-einvoice.git
cd zopyx-einvoice
uv sync
```

`uv sync` legt die virtuelle Umgebung an und installiert die
Entwicklungsabhängigkeiten (`pytest`, `pytest-cov`, `ruff`).

## Tests

```bash
uv run pytest
uv run pytest -m "not integration"
```

Integrationstests laufen nur, wenn eine `einvoice`-Binary verfügbar ist. Ohne
Binary werden sie über den Marker `integration` ausgeschlossen; die
Unit-Tests decken Dateiauswahl, Klassifizierung, Report- und JSON-Aufbau
sowie die Binary-Auflösung ab.

## Lint und Formatierung

```bash
uv run ruff check .
uv run ruff format --check .
```

Die Zeilenlänge ist auf 100 Zeichen gesetzt, Zielversion ist Python 3.13.
Deutschsprachige Texte enthalten typografische Zeichen, daher sind die
Regeln `RUF001`, `RUF002` und `RUF003` projektweit abgeschaltet.

## Dokumentation

Die Doku liegt in `docs/`, die Konfiguration in `mkdocs.yml`. Sie basiert auf
MkDocs mit dem Material-Theme und ist deutschsprachig.

```bash
uv run --group docs mkdocs serve         # lokale Vorschau mit Reload
uv run --group docs mkdocs build --strict
```

Der Build mit `--strict` behandelt Warnungen als Fehler. Er schlägt fehl, wenn
eine Seite in der Navigation fehlt, ein interner Link ins Leere zeigt oder
eine Seite nicht in der Navigation auftaucht. Vor dem Commit sollte er
fehlerfrei durchlaufen.

## Aufbau des Pakets

```text
src/zopyx_einvoice/
├── __init__.py       Version des Pakets
├── cli.py            argparse-Definition, Ablaufsteuerung, Exit-Codes
├── discovery.py      Auflösung der Pfadangaben in prüfbare Dateien
├── einvoice_bin.py   Suche, Build und Download der einvoice-Binary
├── models.py         Datenklassen, Status und Klassifizierung
├── report.py         Rich-, Text- und JSON-Ausgabe
└── runner.py         parallele Aufrufe von einvoice info/validate
```

Die Trennung ist bewusst: `discovery` und `models` sind ohne
Prozessaufrufe testbar, `report` erzeugt aus Ergebnissen nur Text, und
`runner` kapselt Subprozesse und Wiederholungslogik.

## Änderungen an der CLI

Optionen, Hilfetexte und Exit-Codes stehen ausschließlich in `cli.py`
(`build_parser`, `EPILOG`, `EXIT_*`). Wird dort etwas ergänzt, gehören die
betreffenden Tabellen in `docs/benutzung.md` und `docs/ausgabe.md` sowie die
Optionsliste in `README.md` dazu. Das JSON-Schema ist an `build_payload` in
`report.py` und `FileResult.to_dict` in `models.py` gebunden; Änderungen daran
sind nur abwärtskompatibel sinnvoll.

## Veröffentlichung

Doku und Paket laufen getrennt:

| Ziel | Auslöser | Konfiguration |
| --- | --- | --- |
| Doku auf Vercel | Push auf `main` (Vercel-Git-Integration) | `vercel.json`, Projekt `zopyx-einvoice` |
| Doku-Kopie auf GitHub Pages | Push auf `main` via `.github/workflows/docs.yml` | `mkdocs gh-deploy` nach `gh-pages` |
| TestPyPI | Tag `v*` | `.github/workflows/release.yml` |
| PyPI | GitHub-Release als veröffentlicht (nicht Pre-Release) | `.github/workflows/publish-pypi.yml` |

Der Vercel-Build nutzt eine lokale venv, weil die Python-Installation der
Build-Umgebung PEP-668-geschützt ist. Der Zweig `gh-pages` ist in Vercel per
Ignore-Step von Builds ausgenommen, damit die Pages-Kopie keine roten Builds
erzeugt.
