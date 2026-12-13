# Beiträge zu zopyx-einvoice

Danke für dein Interesse. Dieses Dokument beschreibt, wie Beiträge zu
`zopyx-einvoice` ablaufen. Es ist bewusst kurz gehalten: Was hier steht, prüft
auch die CI.

## Voraussetzungen

- Python 3.13 oder neuer
- [uv](https://docs.astral.sh/uv/) für Umgebung, Tests und Build
- Go (optional) sowie eine `einvoice`-Binary, wenn du die Integrationstests
  lokal ausführen willst

## Lokales Setup

```bash
git clone git@github.com:zopyx/zopyx-einvoice.git
cd zopyx-einvoice
uv sync
```

`uv sync` legt `.venv` an und installiert das Projekt im editierbaren Modus
inklusive der Entwicklungsgruppe (`pytest`, `pytest-cov`, `ruff`). Die
Doku-Abhängigkeiten stecken in einer eigenen Gruppe und werden nur bei Bedarf
geladen:

```bash
uv run --group docs mkdocs serve
```

## Tests

```bash
uv run pytest -m "not integration"    # Unit-Tests, keine Binary nötig
uv run pytest                         # alles, was lokal möglich ist
```

Die Unit-Tests decken Dateiauswahl, Klassifizierung, Report- und JSON-Aufbau
sowie die Auflösung der Binary ab. Sie laufen gegen ein Fake-Binary und
brauchen kein Go.

### Integrationstests

Tests mit dem Marker `integration` rufen eine echte `einvoice`-Binary auf und
prüfen das Zusammenspiel mit dem Go-Validator. Sie werden übersprungen, wenn
keine Binary gefunden wird. Zum Ausführen:

```bash
go install github.com/speedata/einvoice/cmd/einvoice@latest
uv run pytest -m integration -v
```

Alternativ lässt sich der Pfad explizit setzen:

```bash
ZOPYX_EINVOICE=/pfad/zu/einvoice uv run pytest -m integration
```

Die CI führt diesen Job separat aus und baut die Binary vorher mit
`go install`. Schlägt dort ein Integrationstest fehl, liegt die Ursache häufig
in einer geänderten Ausgabe des Validators – bitte prüfe dann zuerst, welche
`einvoice`-Version verwendet wurde.

## Lint und Formatierung

```bash
uv run ruff check .
uv run ruff format --check .
uv run ruff format .        # automatisch formatieren
uv run ruff check --fix .   # behebbare Befunde automatisch korrigieren
```

Konfiguration steht in `pyproject.toml`: Zeilenlänge 100, Zielversion py313,
Regelsatz `E,F,W,I,UP,B,SIM,C4,RUF`. Die Regeln `RUF001`–`RUF003` sind
abgeschaltet, weil die deutschsprachigen Texte typografische Zeichen
(Gedankenstrich, Anführungszeichen) enthalten.

## Dokumentation

Die Doku liegt in `docs/` (MkDocs Material, deutschsprachig). Vor einem
größeren Beitrag lohnt der strikte Build, der fehlende Navigationseinträge und
tote interne Links als Fehler behandelt:

```bash
uv run --group docs mkdocs build --strict
```

Änderungen an Optionen, Hilfetexten oder Exit-Codes gehören immer auch in
`docs/benutzung.md`, `docs/ausgabe.md` und die Optionsliste in `README.md`.
Das JSON-Format ist an `build_payload` (`report.py`) und `FileResult.to_dict`
(`models.py`) gebunden; Änderungen daran bitte nur abwärtskompatibel.

## Branches

Branch-Namen folgen dem Muster `<typ>/<kurzbeschreibung>`, in Kleinbuchstaben,
Wörter mit Bindestrich getrennt:

```text
feat/json-lines
fix/xmp-conformance-level
docs/installation-go
```

Als Typen sind `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`,
`ci` und `chore` üblich. Alle Änderungen kommen über Pull Requests gegen `main`;
direkte Commits auf `main` bitte vermeiden.

## Commits

Commit-Nachrichten folgen [Conventional Commits](https://www.conventionalcommits.org/de/v1.0.0/):

```text
<typ>(<bereich>)?: <kurze Beschreibung im Imperativ>

<optionaler Fließtext>

<optionale Fußzeilen>
```

Beispiele:

```text
feat(cli): --jobs validieren und auf 1 begrenzen
fix(einvoice_bin): Release-Download auch ohne tar entpacken
docs: Exit-Codes in benutzung.md ergänzen
test(discovery): Symlink-Schleifen abdecken
```

Regeln, die den Alltag erleichtern:

- Erste Zeile höchstens 72 Zeichen, kein Punkt am Ende.
- Betreff beschreibt die Wirkung der Änderung, nicht die Datei, die angefasst
  wurde.
- `BREAKING CHANGE:` in der Fußzeile, wenn sich CLI-Optionen, Exit-Codes oder
  das JSON-Schema inkompatibel ändern.
- Ein Commit pro logischer Änderung; Formatierungs- und Sachänderungen nicht
  vermischen.

## Pull Requests

1. Branch vom aktuellen `main` abzweigen.
2. Änderung mit Tests ergänzen – neue Logik in `discovery`, `models` oder
   `report` lässt sich fast immer ohne Binary testen.
3. `uv run ruff check .`, `uv run ruff format --check .` und
   `uv run pytest -m "not integration"` lokal grün bekommen.
4. `CHANGELOG.md` unter `## [Unreleased]` ergänzen (Abschnitte
   *Hinzugefügt*, *Geändert*, *Behoben*).
5. PR gegen `main` eröffnen und das Template ausfüllen. Die CI muss grün sein;
   Review vor dem Merge.

Kleine Korrekturen (Tippfehler in der Doku, ein klarer Bugfix) dürfen auch als
einzelner Commit kommen – die Checkliste gilt trotzdem sinngemäß.

## Was eher nicht angenommen wird

- Neue Laufzeitabhängigkeiten ohne vorherige Absprache im Issue. Das Projekt
  setzt außer `rich` bewusst auf die Standardbibliothek.
- Änderungen, die den `einvoice`-Aufruf durch eigene Regelprüfungen ersetzen.
  Die Konformitätsprüfung ist Aufgabe des Validators.
- Große Refactorings ohne Bezug zu einem Issue.

## Sicherheitslücken

Bitte nicht als öffentliches Issue melden – siehe [SECURITY.md](SECURITY.md).

## Verhaltenskodex

Für alle Beiträge gilt der [Code of Conduct](CODE_OF_CONDUCT.md).

## Lizenz

Beiträge stehen unter der MIT-Lizenz des Projekts (siehe [LICENSE](LICENSE)).
Mit dem Einreichen eines Pull Requests erklärst du dich damit einverstanden,
dass dein Beitrag unter dieser Lizenz veröffentlicht wird.
