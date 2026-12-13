"""Darstellung der Prüfergebnisse (Rich, Text und JSON)."""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from rich import box
from rich.console import Console, Group, RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from . import __version__
from .discovery import format_path
from .models import FileResult, Status, Summary

_STATUS_STYLE: dict[Status, str] = {
    Status.VALID: "bold green",
    Status.INVALID: "bold red",
    Status.NOT_ZUGFERD: "bold cyan",
    Status.ERROR: "bold yellow",
}


def de_number(raw: str) -> str:
    """Formatiert ``402.22`` als ``402,22`` (deutsche Schreibweise)."""
    text = (raw or "").strip()
    if not text:
        return ""
    try:
        value = Decimal(text)
    except (InvalidOperation, ValueError):
        return text
    formatted = f"{value:,.2f}"
    return formatted.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def fmt_amount(raw: str, currency: str = "") -> str:
    number = de_number(raw)
    if not number:
        return ""
    return f"{number} {currency}".strip()


def _status_text(result: FileResult) -> Text:
    return Text(f"{result.status.glyph} {result.status.label}", style=_STATUS_STYLE[result.status])


def _note(result: FileResult) -> Text:
    """Kurzer Statusvermerk für die Ergebnistabelle (Details stehen im Panel)."""
    if result.status is Status.INVALID:
        count = len(result.violations)
        return Text(f"{count} Verstoß" if count == 1 else f"{count} Verstöße", style="red")
    if result.status is Status.ERROR:
        return Text("nicht lesbar", style="yellow")
    if result.status is Status.NOT_ZUGFERD:
        return Text("kein eingebettetes XML", style="cyan")
    if result.warnings:
        count = len(result.warnings)
        return Text(f"{count} Hinweis" if count == 1 else f"{count} Hinweise", style="yellow")
    return Text("—", style="dim")


def results_table(
    results: list[FileResult], *, base: Path | None = None, width: int = 100
) -> Table:
    """Ergebnistabelle; bei schmalem Terminal entfallen weniger wichtige Spalten."""
    show_profile = width >= 96
    show_date = width >= 76
    show_amount = width >= 68

    table = Table(
        box=box.SIMPLE_HEAD,
        expand=True,
        pad_edge=False,
        header_style="bold",
        show_edge=False,
    )
    table.add_column("", width=2, no_wrap=True)
    table.add_column("Datei", ratio=1, overflow="ellipsis", no_wrap=True)
    if show_profile:
        table.add_column("Profil", ratio=1, overflow="ellipsis", no_wrap=True)
    table.add_column("Rechnung", min_width=8, ratio=1, overflow="ellipsis", no_wrap=True)
    if show_date:
        table.add_column("Datum", width=10, no_wrap=True)
    if show_amount:
        table.add_column("Betrag", justify="right", no_wrap=True)
    table.add_column("Bemerkung", min_width=10, ratio=1, overflow="ellipsis", no_wrap=True)

    for result in results:
        facts = result.facts
        row: list[RenderableType] = [
            Text(result.status.glyph, style=_STATUS_STYLE[result.status]),
            Text(format_path(result.path, base), style="" if result.status.is_finding else "dim"),
        ]
        if show_profile:
            row.append(Text(facts.profile or "—", style=""))
        row.append(Text(facts.number or "—"))
        if show_date:
            row.append(Text(facts.date or "—", style="dim"))
        if show_amount:
            row.append(Text(fmt_amount(facts.grand_total, facts.currency) or "—"))
        row.append(_note(result))
        table.add_row(*row)
    return table


def summary_line(summary: Summary) -> Text:
    text = Text()
    entries = [
        (Status.VALID, summary.valid),
        (Status.INVALID, summary.invalid),
        (Status.ERROR, summary.errors),
        (Status.NOT_ZUGFERD, summary.not_zugferd),
    ]
    first = True
    for status, count in entries:
        if not count:
            continue
        if not first:
            text.append("   ")
        text.append(f"{status.glyph} {count} {status.label}", style=_STATUS_STYLE[status])
        first = False
    if summary.warnings:
        text.append(f"   ⚠ {summary.warnings} Hinweis(e)", style="yellow")
    return text


def header(summary: Summary, einvoice_version: str = "") -> Panel:
    parts = [f"{summary.total} Datei(en) geprüft"]
    if einvoice_version:
        label = einvoice_version
        if label.lower().startswith("einvoice"):
            parts.append(label)
        else:
            parts.append(f"einvoice {label}")
    parts.append(f"{summary.duration:.1f} s")
    body = Group(
        Text(" · ".join(parts), style="dim"),
        Text(""),
        summary_line(summary),
    )
    return Panel(
        body,
        title="[bold]ZUGFeRD / Factur-X Prüfung[/]",
        subtitle=f"zopyx-einvoice {__version__}",
        subtitle_align="right",
        border_style="green" if summary.all_valid else "red",
        padding=(0, 1),
    )


def _facts_table(result: FileResult) -> Table:
    facts = result.facts
    table = Table.grid(padding=(0, 2))
    table.add_column(style="dim", no_wrap=True)
    table.add_column(overflow="fold")
    rows = [
        ("Rechnung", facts.number),
        ("Datum", facts.date),
        ("Verkäufer", facts.seller),
        ("Käufer", facts.buyer),
        ("Profil", facts.profile),
        ("Typ", facts.invoice_type),
        ("Summe", fmt_amount(facts.grand_total, facts.currency)),
        ("Positionen", "" if facts.line_count is None else str(facts.line_count)),
    ]
    for label, value in rows:
        if value:
            table.add_row(label, Text(str(value)))
    return table


def _violations_table(result: FileResult, *, verbose: bool) -> Table:
    table = Table(
        box=box.SIMPLE,
        show_edge=False,
        pad_edge=False,
        expand=True,
        header_style="bold",
        title=None,
    )
    table.add_column("Regel", width=14, no_wrap=True, style="bold red" if not verbose else "bold")
    table.add_column("Befund", ratio=1, overflow="fold")
    for violation in result.violations:
        body: RenderableType
        if verbose and violation.description:
            body = Group(
                Text(violation.text or violation.description),
                Text(violation.description, style="dim"),
            )
        else:
            body = Text(violation.text or violation.description)
        table.add_row(violation.rule or "—", body)
    return table


def detail_panel(result: FileResult, *, base: Path | None = None, verbose: bool = False) -> Panel:
    parts: list[RenderableType] = []
    if result.facts.number or result.facts.seller:
        parts.append(_facts_table(result))

    if result.error:
        parts.append(Text(""))
        parts.append(
            Text(result.error, style="yellow" if result.status is not Status.INVALID else "red")
        )

    if result.violations:
        parts.append(Text(""))
        label = Text(f"{len(result.violations)} Regelverstoß/Verstöße", style="bold red")
        parts.append(label)
        parts.append(_violations_table(result, verbose=verbose))

    if result.warnings:
        parts.append(Text(""))
        parts.append(Text(f"{len(result.warnings)} Hinweis(e)", style="bold yellow"))
        for warning in result.warnings:
            line = Text("• ", style="yellow")
            line.append(warning.rule or "Hinweis", style="bold")
            line.append(f" {warning.text or warning.description}")
            parts.append(line)

    title = Text()
    title.append(f"{result.status.glyph} ", style=_STATUS_STYLE[result.status])
    title.append(format_path(result.path, base), style=_STATUS_STYLE[result.status])

    return Panel(
        Group(*parts),
        title=title,
        title_align="left",
        border_style=_STATUS_STYLE[result.status].split()[-1],
        padding=(0, 1),
    )


def render_rich(
    console: Console,
    results: list[FileResult],
    summary: Summary,
    *,
    base: Path | None = None,
    verbose: bool = False,
    quiet: bool = False,
    einvoice_version: str = "",
) -> None:
    console.print()
    console.print(header(summary, einvoice_version=einvoice_version))
    console.print()

    if not quiet:
        console.print(results_table(results, base=base, width=console.width))

    problems = [r for r in results if r.status.is_finding or r.warnings]
    if quiet:
        detail_targets: list[FileResult] = []
    elif verbose:
        detail_targets = [r for r in results if r.status is not Status.NOT_ZUGFERD]
    else:
        detail_targets = problems
    if detail_targets:
        console.print(Text("Details", style="bold"))
        for result in detail_targets:
            console.print(detail_panel(result, base=base, verbose=verbose))

    if summary.all_valid:
        console.print(Text("Alle Rechnungen sind EN-16931-konform.", style="bold green"))
    else:
        bad = summary.invalid + summary.errors
        msg = f"{bad} Rechnung(en) mit Befunden"
        if summary.not_zugferd:
            msg += f", {summary.not_zugferd} ohne eingebettete E-Rechnung"
        console.print(Text(msg + ".", style="bold red" if bad else "bold cyan"))


def render_text(results: list[FileResult], *, base: Path | None = None) -> str:
    lines: list[str] = []
    for result in results:
        facts = result.facts
        path = format_path(result.path, base)
        lines.append(
            f"[{result.status.value.upper()}] {path}"
            + (f" | {facts.number}" if facts.number else "")
            + (f" | {fmt_amount(facts.grand_total, facts.currency)}" if facts.grand_total else "")
            + (f" | {facts.profile}" if facts.profile else "")
        )
        if result.error:
            lines.append(f"    error: {result.error}")
        for violation in result.violations:
            lines.append(f"    {violation.rule}: {violation.text or violation.description}")
        for warning in result.warnings:
            lines.append(f"    warning {warning.rule}: {warning.text or warning.description}")
    return "\n".join(lines)


def build_payload(
    results: list[FileResult],
    summary: Summary,
    *,
    base: Path | None = None,
    einvoice: dict[str, str] | None = None,
) -> dict[str, Any]:
    return {
        "tool": "zopyx-einvoice",
        "version": __version__,
        "generated": datetime.now().astimezone().isoformat(timespec="seconds"),
        "einvoice": einvoice or {},
        "summary": summary.to_dict(),
        "all_valid": summary.all_valid,
        "results": [r.to_dict(base=base) for r in results],
    }


def render_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)
