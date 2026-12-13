# E-Rechnung und Prüfung

## Was geprüft wird

`zopyx-einvoice` prüft zwei Dinge an einer Datei:

1. Enthält die Datei überhaupt eine strukturierte E-Rechnung? Bei PDFs heißt
   das: ein eingebettetes XML nach ZUGFeRD oder Factur-X. Reine Text-PDFs
   fallen durch und landen im Status `not_zugferd`.
2. Entspricht diese E-Rechnung dem erkannten Profil nach EN 16931? Hier
   zählen die Geschäftsregeln (BR-*), die länderspezifischen Regeln (etwa
   BR-DE-* für XRechnung) und bei hybriden PDFs die Regeln zur Einbettung
   (BR-HYBRID-*).

Die Prüfung ersetzt keine steuerliche oder rechtliche Bewertung. Sie stellt
fest, ob ein Dokument die technischen Regeln des Standards einhält, und
liefert die Regel-IDs, an denen es scheitert.

## Die Formate

- **ZUGFeRD** ist das deutsche Format für hybride Rechnungen: ein PDF/A-3 mit
  eingebettetem XML. Das XML trägt die strukturierten Daten, das PDF die
  visuelle Darstellung.
- **Factur-X** ist die französische Bezeichnung desselben Modells; beide
  Formate sind technisch gleich aufgebaut.
- **XRechnung** ist der deutsche Standard für öffentliche Auftraggeber. Sie
  existiert als reines XML und kann zusätzlich in ein PDF eingebettet werden.
- **EN 16931** ist die europäische Norm, auf der all diese Formate aufsetzen.
  Sie definiert die Semantik der Rechnungsfelder und die gemeinsamen
  Geschäftsregeln.

ZUGFeRD und Factur-X kennen Profile mit unterschiedlichem Umfang, etwa
MINIMUM, BASIC, EN 16931 (COMFORT) und EXTENDED. XRechnung ist ein eigenes
Profil mit zusätzlichen Pflichtfeldern für öffentliche Auftraggeber, darunter
Leitweg-ID und Verkäuferkontaktdaten.

## Hybride PDFs

Bei ZUGFeRD- und Factur-X-PDFs prüft der Validator nicht nur das XML, sondern
auch die Einbettung:

- die XMP-Metadaten mit dem Conformance-Level (`fx:ConformanceLevel`)
- die Beziehung der eingebetteten Datei zum PDF (`AFRelationship`)
- die Einhaltung des PDF/A-Teils, soweit für das Profil gefordert

Ein PDF kann also ein inhaltlich korrektes XML enthalten und trotzdem
durchfallen, wenn die Einbettung nicht den Regeln entspricht.

## Wer prüft

Die Validierung übernimmt [`speedata/einvoice`](https://github.com/speedata/einvoice),
ein Go-Validator mit den EN-16931-Kernregeln, den PEPPOL-BIS-3.0-Regeln und
den BR-HYBRID-Regeln. `zopyx-einvoice` ruft für jede Datei zwei Unterbefehle
dieser Binary auf:

```text
einvoice info     --format json <datei>
einvoice validate --format json <datei>
```

`info` liefert die Kopfdaten (Nummer, Datum, Verkäufer, Käufer, Profil, Typ,
Summe, Positionen), `validate` das eigentliche Urteil samt Regelverstößen und
Hinweisen. Beide Aufrufe laufen parallel, mehrere Dateien gleichzeitig,
begrenzt durch `--jobs`.

Die Binary wird nicht mitgeliefert. Sie ist ein separates Projekt von
speedata unter BSD-3-Clause-Lizenz und muss selbst gebaut, heruntergeladen
oder über `--install-einvoice` beschafft werden (siehe
[Installation](installation.md)).

## Sonderfälle beim Einlesen

- **iCloud-Dateien**: Sind Dateien nur als Platzhalter vorhanden, schlägt der
  erste Lesezugriff mit einem Deadlock-Fehler fehl. `zopyx-einvoice` fordert
  die Datei dann über `brctl download` an, wartet auf lokale Verfügbarkeit und
  wiederholt den Aufruf, bis zu drei Versuche lang.
- **Warnungen vor dem JSON**: Gibt die Binary vor dem JSON zusätzliche Zeilen
  aus, wird der JSON-Block aus der Ausgabe herausgelöst und trotzdem
  verarbeitet.
- **Nicht prüfbare Dateien**: Liefert die Binary für `info` und `validate`
  keine verwertbare Ausgabe, erscheint die Datei mit Status `error` und dem
  Text, den die Binary ausgegeben hat.

## Grenzen

- Geprüft wird die Konformität zum Standard, nicht die sachliche Richtigkeit
  der Rechnung. Ob Beträge, Steuersätze und Leistungsbeschreibungen stimmen,
  kann der Validator nicht beurteilen.
- Eine E-Rechnung ohne eingebettetes XML ist kein Fehler des Dokuments, wird
  aber als Befund gewertet, weil sie nicht maschinell weiterverarbeitet werden
  kann. Für Stapel mit gemischtem Inhalt lässt sich das über die Auswertung
  des JSON-Ergebnisses getrennt behandeln.
- Die Prüfregeln sind so aktuell wie die verwendete `einvoice`-Version.
  Version und Herkunft der Binary stehen im Report und im JSON-Feld
  `einvoice`.
