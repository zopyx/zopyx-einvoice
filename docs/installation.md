# Installation

## Voraussetzungen

- Python 3.13 oder neuer
- eine lauffähige `einvoice`-Binary (siehe unten)

`zopyx-einvoice` selbst hängt nur von `rich` ab. Die Validierung findet
ausschließlich in der externen Go-Binary statt.

## Paket installieren

```bash
uvx zopyx-einvoice --help              # ohne Installation ausprobieren
uv tool install zopyx-einvoice         # dauerhaft installieren
pipx install zopyx-einvoice            # Alternative
```

Neben `zopyx-einvoice` wird das Alias `zugferd-check` installiert; beide
Kommandos rufen dieselbe Funktion auf und akzeptieren dieselben Optionen.

## Vorabversion von TestPyPI

Die aktuelle Vorabversion (`0.1.0`) liegt auf TestPyPI:

```bash
uvx --index-url https://test.pypi.org/simple/ \
    --extra-index-url https://pypi.org/simple/ zopyx-einvoice --version
```

Die reguläre Veröffentlichung auf PyPI folgt; der Stand ist im
[Changelog](changelog.md) und in den
[Releases](https://github.com/zopyx/zopyx-einvoice/releases) dokumentiert.

## einvoice-Binary bereitstellen

Es gibt drei Wege:

```bash
# Variante 1: selbst bauen (Go erforderlich)
go install github.com/speedata/einvoice/cmd/einvoice@latest

# Variante 2: zopyx-einvoice beschafft sie bei Bedarf
zopyx-einvoice --install-einvoice Rechnung.pdf

# Variante 3: explizit auf eine Binary zeigen
ZOPYX_EINVOICE=/pfad/zu/einvoice zopyx-einvoice Rechnung.pdf
```

### Suchreihenfolge

Ohne `--install-einvoice` sucht `zopyx-einvoice` die Binary in dieser
Reihenfolge:

1. `--einvoice BINARY`
2. Umgebungsvariable `ZOPYX_EINVOICE`
3. `einvoice` im `PATH`
4. bekannte Installationsorte: `~/bin`, `~/.local/bin`, `~/.go/bin`,
   `/opt/homebrew/bin`, `/usr/local/bin`
5. Cache-Verzeichnis: `~/Library/Caches/zopyx-einvoice/bin` auf macOS,
   `$XDG_CACHE_HOME/zopyx-einvoice/bin` bzw. `~/.cache/zopyx-einvoice/bin`
   auf anderen Systemen

Eine gefundene Binary wird mit `einvoice version` geprüft. Liefert sie keine
plausible Versionsausgabe oder endet der Aufruf mit einem Fehler, gilt sie als
nicht verwendbar und die Suche geht weiter.

Wird `--einvoice` angegeben, gilt ausschließlich dieser Pfad. Ist die dort
genannte Datei nicht lauffähig, bricht das Programm mit Exit-Code 3 ab, statt
stillschweigend eine andere Binary zu verwenden.

### Automatische Beschaffung

`--install-einvoice` beschafft die Binary, wenn keine gefunden wurde:

- Ist `go` vorhanden, wird `go install github.com/speedata/einvoice/cmd/einvoice@<version>`
  ausgeführt und die Binary in das Cache-Verzeichnis geschrieben.
- Ohne Go oder bei fehlgeschlagenem Build wird das vorgebaute Release-Archiv
  für macOS (arm64/amd64) bzw. Linux (arm64/amd64) geladen und entpackt.

Die Version lässt sich mit `--einvoice-version TAG` festlegen (Default
`latest`). Schlägt beides fehl, endet das Programm mit Exit-Code 3.

Ohne `--install-einvoice` fragt die CLI nur dann interaktiv nach, wenn das
Ausgabeformat `rich` ist, die Standardeingabe ein Terminal ist und `go`
installiert ist. In Skripten und CI unterbleibt die Rückfrage.

### Umgebungsvariablen

| Variable | Bedeutung |
| --- | --- |
| `ZOPYX_EINVOICE` | Pfad zur `einvoice`-Binary |
| `ZOPYX_EINVOICE_VERSION` | Version für Build/Download, wenn `--einvoice-version` fehlt |
| `ZOPYX_EINVOICE_CACHE` | abweichendes Cache-Verzeichnis |

## Installation prüfen

```bash
zopyx-einvoice --version
zopyx-einvoice --help
```

Beide Aufrufe benötigen keine `einvoice`-Binary. Ein erster echter Lauf zeigt,
ob die Binary gefunden wird:

```bash
zopyx-einvoice Rechnung.pdf
```

Meldet der Lauf `einvoice nicht verfügbar`, fehlt die Binary oder der
angegebene Pfad ist nicht ausführbar.
