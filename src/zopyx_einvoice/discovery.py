"""Auflösung der Kommandozeilen-Argumente in konkrete Rechnungsdateien."""

from __future__ import annotations

import os
from pathlib import Path

#: Dateiendungen, die geprüft werden (Vergleich in Kleinschreibung).
SUPPORTED_SUFFIXES: frozenset[str] = frozenset({".pdf", ".xml"})


class NoFilesFound(Exception):
    """Keine passenden Dateien in den übergebenen Pfaden gefunden."""


def is_supported(path: Path) -> bool:
    return path.suffix.lower() in SUPPORTED_SUFFIXES


def _walk(directory: Path, recursive: bool) -> list[Path]:
    found: list[Path] = []
    if recursive:
        for root, dirs, files in os.walk(directory):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for name in sorted(files):
                if name.startswith("."):
                    continue
                p = Path(root) / name
                if is_supported(p) and p.is_file():
                    found.append(p)
    else:
        for p in sorted(directory.iterdir()):
            if p.name.startswith(".") or not p.is_file():
                continue
            if is_supported(p):
                found.append(p)
    return found


def collect(
    paths: list[str],
    *,
    recursive: bool = False,
    cwd: Path | None = None,
) -> list[Path]:
    """Sammelt alle prüfbaren Dateien aus Datei- und Verzeichnisargumenten.

    Doppelte Treffer (z. B. Datei explizit genannt und zugleich im Verzeichnis)
    werden über den aufgelösten Pfad dedupliziert.
    """
    cwd = cwd or Path.cwd()
    seen: dict[Path, Path] = {}
    missing: list[Path] = []

    for raw in paths:
        candidate = Path(raw).expanduser()
        if not candidate.is_absolute():
            candidate = cwd / candidate
        if candidate.is_dir():
            for p in _walk(candidate, recursive):
                seen.setdefault(p.resolve(), p)
        elif candidate.is_file():
            seen.setdefault(candidate.resolve(), candidate)
        else:
            missing.append(candidate)

    files = sorted(seen.values(), key=lambda p: (p.parent.as_posix(), p.name))
    if not files:
        if missing:
            detail = "nicht gefunden: " + ", ".join(str(m) for m in missing)
        else:
            detail = "keine PDF- oder XML-Dateien in den angegebenen Pfaden gefunden"
        raise NoFilesFound(detail)
    return files


def format_path(path: Path, base: Path | None = None) -> str:
    """Kurzform eines Pfads für die Ausgabe."""
    base = base or Path.cwd()
    try:
        rel = path.resolve().relative_to(base.resolve())
    except ValueError:
        return str(path)
    text = rel.as_posix()
    return text if text else path.name
