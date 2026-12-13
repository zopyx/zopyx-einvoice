## Was ändert dieser Pull Request?

<!-- Kurz beschreiben: Ausgangslage, Änderung, Wirkung. -->

Fixes #<!-- Issue-Nummer, falls vorhanden -->

## Art der Änderung

- [ ] Bugfix (korrigiert ein bestehendes Verhalten)
- [ ] Neue Funktion
- [ ] Dokumentation
- [ ] Refactoring / Aufräumen ohne Verhaltensänderung
- [ ] Build, CI oder Abhängigkeiten

## Checkliste

- [ ] `uv run ruff check .` läuft fehlerfrei
- [ ] `uv run ruff format --check .` läuft fehlerfrei
- [ ] `uv run pytest -m "not integration"` läuft fehlerfrei
- [ ] Neue oder geänderte Logik ist durch Tests abgedeckt
- [ ] `CHANGELOG.md` unter `## [Unreleased]` ergänzt (Hinzugefügt / Geändert / Behoben)
- [ ] Doku angepasst, falls Optionen, Ausgabeformate, Exit-Codes oder das JSON-Schema betroffen sind
  (`README.md`, `docs/benutzung.md`, `docs/ausgabe.md`)
- [ ] Commit-Nachrichten folgen Conventional Commits
- [ ] Keine Zugangsdaten, echten Rechnungen oder personenbezogenen Daten im Diff

## Integrationstests

- [ ] Integrationstests (`uv run pytest -m integration`) lokal ausgeführt – Ausgabe unten eingefügt
- [ ] Nicht lokal ausgeführt; die CI prüft sie im Job „Integration (einvoice-Binary)“

Verwendete `einvoice`-Version (`einvoice version`):

```text
<!-- z. B. v0.1.1 -->
```

## Hinweise für das Review

<!-- Unklarheiten, bewusste Entscheidungen, offene Punkte, Breaking Changes. -->
