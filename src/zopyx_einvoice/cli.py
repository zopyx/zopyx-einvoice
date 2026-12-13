"""Kommandozeilenschnittstelle von zopyx-einvoice."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from rich.console import Console
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)
from rich.prompt import Confirm
from rich.text import Text

from . import __version__
from .discovery import NoFilesFound, collect, format_path
from .einvoice_bin import EinvoiceBinary, EinvoiceNotFound, has_go, resolve
from .models import FileResult, Summary
from .report import build_payload, render_json, render_rich, render_text
from .runner import check_files

if TYPE_CHECKING:
    from collections.abc import Sequence

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2
EXIT_NO_EINVOICE = 3

EPILOG = """\
Beispiele:
  zopyx-einvoice Rechnung.pdf
  zopyx-einvoice ~/Documents/Rechnungen/2026/04 -r
  zopyx-einvoice rechnungen/ --format json --json-out report.json
  zopyx-einvoice --install-einvoice --recursive Belege/   # einvoice bei Bedarf bauen

Exit-Codes:
  0  alle geprüften Dateien sind konform
  1  mindestens eine Datei mit Befund (ungültig, Fehler oder keine E-Rechnung)
  2  Aufruffehler / keine Dateien gefunden
  3  einvoice-Binary fehlt und konnte nicht beschafft werden
"""


def _prog_name() -> str:
    """Name des tatsächlich aufgerufenen Kommandos (Alias ``zugferd-check``)."""
    argv0 = Path(sys.argv[0]).name if sys.argv and sys.argv[0] else ""
    return argv0 if argv0 in {"zopyx-einvoice", "zugferd-check"} else "zopyx-einvoice"


def build_parser(prog: str | None = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=prog or _prog_name(),
        description=(
            "Prüft PDF- und XML-Rechnungen auf ZUGFeRD-/Factur-X-/XRechnung-Konformität "
            "(EN 16931) mit dem einvoice-Validator."
        ),
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "paths", nargs="*", metavar="PATH", help="Datei(en) und/oder Verzeichnis(se)"
    )
    parser.add_argument(
        "-r", "--recursive", action="store_true", help="Verzeichnisse rekursiv durchsuchen"
    )
    parser.add_argument(
        "-j", "--jobs", type=int, default=0, metavar="N", help="parallele Prüfungen (Default: 8)"
    )
    parser.add_argument(
        "--format",
        choices=("rich", "text", "json"),
        default="rich",
        help="Ausgabeformat (Default: rich)",
    )
    parser.add_argument(
        "--json-out", metavar="DATEI", help="Ergebnis zusätzlich als JSON-Datei schreiben"
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Details für alle Dateien anzeigen"
    )
    parser.add_argument("-q", "--quiet", action="store_true", help="nur Zusammenfassung ausgeben")
    parser.add_argument(
        "--no-progress", action="store_true", help="keinen Fortschrittsbalken zeigen"
    )
    parser.add_argument("--no-color", action="store_true", help="Ausgabe ohne Farben")
    parser.add_argument(
        "--fail-on-warning",
        action="store_true",
        help="auch bei Warnungen (Hinweisen) mit Exit-Code 1 beenden",
    )
    parser.add_argument("--einvoice", metavar="BINARY", help="Pfad zur einvoice-Binary")
    parser.add_argument(
        "--install-einvoice",
        action="store_true",
        help="einvoice bei Bedarf automatisch beschaffen (go install bzw. Release-Binary)",
    )
    parser.add_argument(
        "--einvoice-version",
        metavar="TAG",
        help="Version für den Build/Download von einvoice (Default: latest)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _obtain_binary(args: argparse.Namespace, console: Console) -> EinvoiceBinary:
    """Löst die einvoice-Binary auf und bietet bei Bedarf den Build an."""
    log: list[str] = []
    try:
        return resolve(
            args.einvoice,
            allow_install=args.install_einvoice,
            version=args.einvoice_version,
            log=log,
        )
    except EinvoiceNotFound as exc:
        message = str(exc)
        if args.einvoice or args.install_einvoice:
            raise EinvoiceNotFound(message) from exc
        interactive = args.format == "rich" and sys.stdin.isatty() and has_go()
        if not interactive:
            raise
        console.print(
            Panel(
                Text(message),
                title="[yellow]einvoice nicht gefunden[/]",
                border_style="yellow",
            )
        )
        question = "einvoice jetzt aus den Quellen bauen (go install)?"
        if not Confirm.ask(question, default=True, console=console):
            raise EinvoiceNotFound(message) from exc
        # Console.status() erbt den Console-Kontext; ein console=-Argument
        # kennt die Methode in rich >= 14 nicht mehr.
        with console.status("[cyan]Baue einvoice (go install …)[/]"):
            return resolve(None, allow_install=True, version=args.einvoice_version, log=log)


def _run_checks(
    binary: str,
    files: Sequence[Path],
    jobs: int,
    console: Console,
    *,
    show_progress: bool,
    base: Path,
) -> list[FileResult]:
    if not show_progress:
        return asyncio.run(check_files(binary, files, jobs=jobs))

    progress = Progress(
        SpinnerColumn(style="cyan"),
        TextColumn("[bold]{task.description}", justify="left"),
        BarColumn(bar_width=None),
        MofNCompleteColumn(),
        TextColumn("·"),
        TimeElapsedColumn(),
        console=console,
        transient=True,
    )
    with progress:
        task_id = progress.add_task("Prüfe Rechnungen", total=len(files))

        async def on_done(result: FileResult) -> None:
            progress.update(
                task_id,
                advance=1,
                description=f"Prüfe {format_path(result.path, base)}",
            )

        return asyncio.run(check_files(binary, files, jobs=jobs, on_done=on_done))


def _make_console(no_color: bool) -> Console:
    """Console für die Ausgabe; ``--no-color`` schaltet ANSI vollständig ab.

    ``no_color=True`` allein entfernt in rich nur Farben – bei gesetztem
    ``FORCE_COLOR`` in der Umgebung bleiben Steuerzeichen übrig. Deshalb wird
    zusätzlich ``color_system=None`` gesetzt.
    """
    if no_color:
        return Console(
            no_color=True,
            color_system=None,
            force_terminal=False,
            highlight=False,
            soft_wrap=False,
        )
    return Console(highlight=False, soft_wrap=False)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    console = _make_console(args.no_color)

    if not args.paths:
        parser.print_help()
        console.print("\n[red]Fehler:[/] mindestens eine Datei oder ein Verzeichnis angeben.")
        return EXIT_USAGE

    base = Path.cwd()
    try:
        files = collect(args.paths, recursive=args.recursive, cwd=base)
    except NoFilesFound as exc:
        console.print(f"[red]Fehler:[/] {exc}")
        return EXIT_USAGE

    try:
        binary = _obtain_binary(args, console)
    except EinvoiceNotFound as exc:
        console.print(f"[red]einvoice nicht verfügbar:[/] {exc}")
        return EXIT_NO_EINVOICE

    jobs = args.jobs if args.jobs > 0 else 8
    show_progress = (
        args.format == "rich" and not args.quiet and not args.no_progress and console.is_terminal
    )
    try:
        results = _run_checks(
            str(binary.path),
            files,
            jobs,
            console,
            show_progress=show_progress,
            base=base,
        )
    except KeyboardInterrupt:  # pragma: no cover
        console.print("[yellow]Abgebrochen.[/]")
        return 130

    summary = Summary.from_results(results)
    einvoice_meta = {
        "path": str(binary.path),
        "version": binary.version,
        "origin": binary.origin,
    }

    if args.json_out:
        payload = build_payload(results, summary, base=base, einvoice=einvoice_meta)
        out_path = Path(args.json_out).expanduser()
        out_path.write_text(render_json(payload) + "\n", encoding="utf-8")

    if args.format == "json":
        print(render_json(build_payload(results, summary, base=base, einvoice=einvoice_meta)))
    elif args.format == "text":
        if not args.quiet:
            body = render_text(results, base=base)
            if body:
                print(body)
        print(
            f"# {summary.total} Datei(en): {summary.valid} gültig, "
            f"{summary.invalid} ungültig, {summary.errors} Fehler, "
            f"{summary.not_zugferd} ohne E-Rechnung, {summary.warnings} Hinweis(e)"
        )
    else:
        render_rich(
            console,
            results,
            summary,
            base=base,
            verbose=args.verbose,
            quiet=args.quiet,
            einvoice_version=binary.version,
        )

    findings = summary.invalid + summary.errors + summary.not_zugferd
    if args.fail_on_warning and summary.warnings:
        findings += 1
    return EXIT_OK if findings == 0 else EXIT_FINDINGS


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
