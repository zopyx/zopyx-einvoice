# Sicherheit

## Schwachstellen melden

Sicherheitslücken bitte **nicht** als öffentliches Issue, in Diskussionen oder
in Pull Requests melden. Stattdessen per E-Mail an:

**info@zopyx.com**

Hilfreich sind:

- betroffene Version (`zopyx-einvoice --version` bzw. die Version aus
  `pip show zopyx-einvoice`) und Python-Version
- Betriebssystem und, falls relevant, die verwendete `einvoice`-Version
  (`einvoice version`)
- eine Beschreibung des Problems und, wenn möglich, eine minimale
  Reproduktion (Datei, Kommando, Ausgabe)
- eine Einschätzung der Auswirkung

Du erhältst eine Eingangsbestätigung. Bitte gib uns Zeit für eine Bewertung und
eine Korrektur, bevor du Details veröffentlichst. Wenn du genannt werden
möchtest, nehmen wir dich in die Release Notes auf.

## Unterstützte Versionen

Sicherheitskorrekturen erscheinen ausschließlich in der aktuellen
Release-Linie. Ältere Versionen werden nicht separat gepflegt; ein Update auf
die neueste Version ist der vorgesehene Weg.

| Version | Unterstützt |
| ------- | ----------- |
| 0.1.x   | Ja          |
| < 0.1   | Nein        |

## Umfang

`zopyx-einvoice` ist ein CLI-Wrapper: Es wählt Dateien aus, ruft die
`einvoice`-Binary als Unterprozess auf und stellt deren Ergebnisse dar.
Interessant sind daher vor allem:

- Argument- und Pfadverarbeitung (rekursive Suche, Symlinks, Dedupe)
- Aufruf der Binary (Argumentbau, Umgang mit Pfaden, die als Optionen
  interpretiert werden könnten)
- Umgang mit fehlerhaften oder bösartigen PDF-/XML-Eingaben, soweit das Tool
  selbst darauf reagiert
- Beschaffung der Binary (`--install-einvoice`: Download und Ablage im
  Cache-Verzeichnis)

## Die einvoice-Binary ist ein externes Projekt

Die eigentliche Rechnungsprüfung übernimmt
[`speedata/einvoice`](https://github.com/speedata/einvoice) – ein separates
Projekt von speedata unter BSD-3-Clause, das nicht zu diesem Repository gehört
und nicht mit dem Python-Paket ausgeliefert wird. Es wird zur Laufzeit
beschafft (`go install` oder vorgebautes Release-Binary) oder über
`ZOPYX_EINVOICE` bzw. `--einvoice` bereitgestellt.

Daraus folgt:

- Schwachstellen im Parser oder in den Prüfregeln der Binary gehören upstream
  zu [speedata/einvoice](https://github.com/speedata/einvoice/issues). Bitte
  dort melden; wir können sie hier nicht beheben.
- Die Binary läuft als derselbe Benutzer wie das CLI und verarbeitet
  möglicherweise nicht vertrauenswürdige Dateien. Wer Rechnungen aus fremden
  Quellen prüft, sollte das in einer dafür vorgesehenen Umgebung tun.
- Für Reproduzierbarkeit im CI empfiehlt sich eine feste Version
  (`--einvoice-version`) statt `latest`.
