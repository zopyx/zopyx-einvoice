# Changelog

Alle nennenswerten Änderungen an diesem Projekt. Format angelehnt an
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionierung nach
[Semantic Versioning](https://semver.org/lang/de/).

## [0.1.0] – 2026-12-13

### Hinzugefügt

- CLI `zopyx-einvoice`/`zugferd-check` zur Prüfung von PDF- und XML-Rechnungen
  (ZUGFeRD, Factur-X, XRechnung) über `einvoice info` und `einvoice validate`.
- Rich-Report mit Zusammenfassung, Ergebnistabelle und Detailpanels je Befund
  (Regel-ID, Meldung, Klartextbeschreibung).
- Ausgabeformate `rich`, `text` und `json` (inkl. `--json-out`).
- Parallele Prüfung mehrerer Dateien (`--jobs`), rekursive Verzeichnissuche.
- Automatische Beschaffung der `einvoice`-Binary: `go install` (bevorzugt),
  Fallback auf das vorgebaute Release-Binary; Cache unter `~/Library/Caches`
  bzw. `$XDG_CACHE_HOME`.
- Wiederholtes Einlesen dataless iCloud-Dateien via `brctl download`.
- Exit-Codes 0/1/2/3 für Skript- und CI-Nutzung.
- Testsuite mit 173 Tests und 99 % Zeilenabdeckung (`pytest-cov`, Gate bei 90 %),
  inklusive Integrationstests gegen eine echte `einvoice`-Binary.
- Dokumentation unter <https://zopyx-einvoice.vercel.app/> (MkDocs Material,
  deutsch) mit Ablaufgrafik und Beispielausgabe, zusätzlich als GitHub-Pages-Kopie.
- CI/CD: GitHub Actions für Tests (3.13–3.15), Lint, Coverage, Build,
  TestPyPI bei Tag, PyPI beim Veröffentlichen des GitHub-Releases, Doku-Deploy.
- Projektdateien: `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`,
  Issue-Formulare, Dependabot, `Makefile`, `py.typed`.
