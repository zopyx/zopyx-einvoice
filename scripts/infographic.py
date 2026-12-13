#!/usr/bin/env python3
"""Erzeugt den Ablaufplan (SVG) für README und Doku.

Aufruf:  uv run python scripts/infographic.py
Ergebnis: docs/assets/ablauf.svg
"""

from __future__ import annotations

from pathlib import Path

W, H = 1180, 700
BG = "#ffffff"
INK = "#0f172a"
MUTED = "#64748b"
LINE = "#cbd5e1"
GRID = "#f1f5f9"

STYLE = {
    "ink": "#0f172a",
    "input": ("#eff6ff", "#2563eb"),
    "engine": ("#ecfdf5", "#059669"),
    "status": ("#fefce8", "#ca8a04"),
    "output": ("#f5f3ff", "#7c3aed"),
    "external": ("#f8fafc", "#94a3b8"),
}


def box(
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    sub: str = "",
    *,
    kind: str = "input",
    dash: str | None = None,
    title_size: int = 15,
) -> str:
    fill, stroke = STYLE[kind]
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    out = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="1.5"{dash_attr}/>',
        f'<text x="{x + w / 2}" y="{y + (26 if sub else h / 2 + 5)}" text-anchor="middle" '
        f'font-size="{title_size}" font-weight="600" fill="{INK}">{title}</text>',
    ]
    if sub:
        for i, line in enumerate(sub.split("\n")):
            out.append(
                f'<text x="{x + w / 2}" y="{y + 46 + i * 15}" text-anchor="middle" '
                f'font-size="11.5" fill="{MUTED}">{line}</text>'
            )
    return "\n".join(out)


def arrow(x1: float, y1: float, x2: float, y2: float, *, color: str = LINE) -> str:
    return (
        f'<path d="M {x1} {y1} L {x2} {y2}" stroke="{color}" stroke-width="1.6" '
        f'fill="none" marker-end="url(#arrow)"/>'
    )


def label(
    x: float,
    y: float,
    text: str,
    *,
    size: float = 11,
    anchor: str = "middle",
    color: str = MUTED,
    weight: str = "400",
) -> str:
    return (
        f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
        f'fill="{color}" font-weight="{weight}">{text}</text>'
    )


def build() -> str:
    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" '
        f'height="{H}" role="img" aria-labelledby="t d">'
    )
    parts.append(
        '<title id="t">Ablauf der Prüfung mit zopyx-einvoice</title>'
        '<desc id="d">Dateien werden parallel von einvoice info und einvoice validate '
        "geprüft, klassifiziert und als Rich-Report, Text oder JSON ausgegeben.</desc>"
    )
    parts.append(
        "<defs>"
        f'<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
        'markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{LINE}"/></marker>'
        '<pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">'
        f'<path d="M 32 0 L 0 0 0 32" fill="none" stroke="{GRID}" stroke-width="1"/>'
        "</pattern>"
        "</defs>"
    )
    parts.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    parts.append(f'<rect width="{W}" height="{H}" fill="url(#grid)" opacity="0.9"/>')

    # Kopf
    parts.append(label(48, 54, "zopyx-einvoice", size=24, anchor="start", color=INK, weight="700"))
    parts.append(
        label(
            48,
            78,
            "Rechnungen auf ZUGFeRD-, Factur-X- und XRechnung-Konformität prüfen (EN 16931)",
            size=12.5,
            anchor="start",
        )
    )

    # Spalte 1: Eingaben
    cx = 200
    parts.append(label(cx, 122, "Eingabe", size=11, weight="700", color=INK))
    parts.append(
        box(cx - 130, 136, 260, 66, "Rechnung.pdf", "ZUGFeRD / Factur-X\neingebettetes XML")
    )
    parts.append(box(cx - 130, 216, 260, 58, "scan.pdf", "PDF ohne XML"))
    parts.append(box(cx - 130, 288, 260, 58, "rechnung.xml", "XRechnung / UBL / CII"))

    # Spalte 2: Engine
    ex = 560
    parts.append(label(ex, 122, "einvoice (Go-Validator)", size=11, weight="700", color=INK))
    parts.append(
        box(
            ex - 145,
            136,
            290,
            66,
            "einvoice info",
            "--format json\nKopfdaten, Profil, Summen",
            kind="engine",
        )
    )
    parts.append(
        box(
            ex - 145,
            216,
            290,
            66,
            "einvoice validate",
            "--format json\nRegeln: EN 16931, PEPPOL, BR-DE, BR-HYBRID",
            kind="engine",
        )
    )
    parts.append(
        box(
            ex - 145,
            300,
            290,
            72,
            "Binary-Beschaffung",
            "PATH · ~/bin · Cache\ngo install · Release-Download",
            kind="external",
            dash="5,4",
        )
    )

    # Spalte 3: Klassifizierung
    sx = 900
    parts.append(label(sx, 122, "Status je Datei", size=11, weight="700", color=INK))
    parts.append(box(sx - 125, 136, 250, 236, "", kind="status"))
    parts.append(label(sx, 168, "4 Status", size=13, weight="700", color=INK))
    statuses = [
        ("✓ gültig", "#16a34a", "keine Verstöße"),
        ("✗ ungültig", "#dc2626", "Regelverstöße vorhanden"),
        ("– keine E-Rechnung", "#0891b2", "XML fehlt im PDF"),
        ("! Fehler", "#b45309", "nicht lesbar / parsebar"),
    ]
    for i, (name, color, desc) in enumerate(statuses):
        y = 196 + i * 44
        parts.append(f'<circle cx="{sx - 102}" cy="{y - 4}" r="4" fill="{color}"/>')
        parts.append(label(sx - 90, y, name, size=12, anchor="start", color=INK, weight="600"))
        parts.append(label(sx - 90, y + 15, desc, size=10.5, anchor="start"))

    # Pfeile Eingabe -> Engine
    for y in (169, 245, 317):
        parts.append(arrow(cx + 132, y, ex - 150, y))
    # Engine -> Status
    parts.append(arrow(ex + 148, 169, sx - 130, 220))
    parts.append(arrow(ex + 148, 249, sx - 130, 250))

    # Ausgabe
    oy = 436
    parts.append(label(60, 414, "Ausgabe", size=11, weight="700", color=INK, anchor="start"))
    parts.append(
        box(
            60,
            oy,
            250,
            84,
            "Rich-Report",
            "Tabelle + Detailpanels\nmit Regel-ID und Befund",
            kind="output",
        )
    )
    parts.append(box(332, oy, 250, 84, "Text", "--format text\nfür CI-Logs", kind="output"))
    parts.append(
        box(604, oy, 250, 84, "JSON", "--format json\n--json-out datei.json", kind="output")
    )
    parts.append(
        box(
            876,
            oy,
            250,
            84,
            "Exit-Codes",
            "0 · 1 Befund · 2 Aufruf\n3 einvoice fehlt",
            kind="status",
        )
    )

    # Bus: Status -> Ausgabezeile
    bus = oy - 30
    parts.append(arrow(sx - 125, 336, sx - 125, bus, color=LINE))
    parts.append(
        f'<path d="M {sx - 125} {bus} L 185 {bus}" stroke="{LINE}" stroke-width="1.6" fill="none"/>'
    )
    for x in (185, 457, 729, 1001):
        parts.append(arrow(x, bus, x, oy - 4))

    # Legende
    ly = 582
    parts.append(label(60, ly, "Pfad der Datei:", size=11, weight="600", color=INK, anchor="start"))
    parts.append(
        label(
            160,
            ly,
            "Eingabe → parallele Prüfung (info + validate) → Klassifizierung → Report",
            size=11,
            anchor="start",
        )
    )
    for i, (color, text) in enumerate(
        [
            ("#2563eb", "Eingabe"),
            ("#059669", "Validierung"),
            ("#ca8a04", "Klassifizierung"),
            ("#7c3aed", "Ausgabe"),
            ("#94a3b8", "extern"),
        ]
    ):
        x = 60 + i * 150
        parts.append(
            f'<rect x="{x}" y="{ly + 22}" width="12" height="12" rx="3" '
            f'fill="{color}" opacity="0.25" stroke="{color}" stroke-width="1.2"/>'
        )
        parts.append(label(x + 18, ly + 32, text, size=10.5, anchor="start"))

    parts.append(label(W - 48, H - 24, "github.com/zopyx/zopyx-einvoice", size=10.5, anchor="end"))
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    target = Path(__file__).resolve().parent.parent / "docs" / "assets" / "ablauf.svg"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(), encoding="utf-8")
    print(target)


if __name__ == "__main__":
    main()
