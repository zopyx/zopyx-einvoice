"""Datentypen und Klassifizierung der Prüfergebnisse."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any


class Status(StrEnum):
    """Ergebnisstatus einer einzelnen Datei."""

    VALID = "valid"
    INVALID = "invalid"
    NOT_ZUGFERD = "not_zugferd"
    ERROR = "error"

    @property
    def label(self) -> str:
        return {
            Status.VALID: "gültig",
            Status.INVALID: "ungültig",
            Status.NOT_ZUGFERD: "keine E-Rechnung",
            Status.ERROR: "Fehler",
        }[self]

    @property
    def glyph(self) -> str:
        return {
            Status.VALID: "✓",
            Status.INVALID: "✗",
            Status.NOT_ZUGFERD: "–",
            Status.ERROR: "!",
        }[self]

    @property
    def style(self) -> str:
        return {
            Status.VALID: "green",
            Status.INVALID: "red",
            Status.NOT_ZUGFERD: "cyan",
            Status.ERROR: "yellow",
        }[self]

    @property
    def ok(self) -> bool:
        """True, wenn die Datei als konform gilt."""
        return self is Status.VALID

    @property
    def is_finding(self) -> bool:
        """True, wenn die Datei in der Zusammenfassung als Problem zählt."""
        return self in (Status.INVALID, Status.ERROR)


@dataclass(slots=True)
class Violation:
    """Ein einzelner Verstoß gegen eine EN-16931-Geschäftsregel."""

    rule: str
    text: str = ""
    description: str = ""


@dataclass(slots=True)
class Facts:
    """Die für die Anzeige relevanten Kopfdaten einer Rechnung."""

    number: str = ""
    date: str = ""
    seller: str = ""
    buyer: str = ""
    profile: str = ""
    invoice_type: str = ""
    grand_total: str = ""
    currency: str = ""
    line_count: int | None = None

    @classmethod
    def from_info(cls, info: dict[str, Any] | None) -> Facts:
        if not info:
            return cls()
        inv = info.get("invoice") or {}
        seller = (inv.get("seller") or {}).get("name") or ""
        buyer = (inv.get("buyer") or {}).get("name") or ""
        totals = inv.get("totals") or {}
        lines = inv.get("lines") or []
        return cls(
            number=str(inv.get("number") or ""),
            date=str(inv.get("date") or ""),
            seller=seller,
            buyer=buyer,
            profile=str(inv.get("profile") or ""),
            invoice_type=str(inv.get("type") or ""),
            grand_total=str(
                totals.get("grand_total") or totals.get("due_payable_amount") or ""
            ),
            currency=str(inv.get("currency") or ""),
            line_count=inv.get("line_count")
            if isinstance(inv.get("line_count"), int)
            else (len(lines) or None),
        )


@dataclass(slots=True)
class FileResult:
    """Gesamtergebnis für eine Datei."""

    path: Path
    status: Status = Status.ERROR
    error: str = ""
    facts: Facts = field(default_factory=Facts)
    violations: list[Violation] = field(default_factory=list)
    warnings: list[Violation] = field(default_factory=list)
    duration: float = 0.0

    @property
    def has_warnings(self) -> bool:
        return bool(self.warnings)

    def to_dict(self, *, base: Path | None = None) -> dict[str, Any]:
        path = self.path
        if base is not None:
            try:
                path = path.relative_to(base)
            except ValueError:
                pass
        return {
            "file": str(path),
            "status": str(self.status),
            "valid": self.status is Status.VALID,
            "error": self.error or None,
            "duration_s": round(self.duration, 3),
            "invoice": {
                "number": self.facts.number,
                "date": self.facts.date,
                "seller": self.facts.seller,
                "buyer": self.facts.buyer,
                "profile": self.facts.profile,
                "type": self.facts.invoice_type,
                "grand_total": self.facts.grand_total,
                "currency": self.facts.currency,
                "line_count": self.facts.line_count,
            },
            "violations": [
                {"rule": v.rule, "text": v.text, "description": v.description}
                for v in self.violations
            ],
            "warnings": [
                {"rule": v.rule, "text": v.text, "description": v.description}
                for v in self.warnings
            ],
        }


def _as_violations(items: Any) -> list[Violation]:
    out: list[Violation] = []
    if not isinstance(items, list):
        return out
    for item in items:
        if isinstance(item, dict):
            out.append(
                Violation(
                    rule=str(item.get("rule") or "").strip(),
                    text=str(item.get("text") or "").strip(),
                    description=str(item.get("description") or "").strip(),
                )
            )
        elif isinstance(item, str) and item.strip():
            out.append(Violation(rule="", text=item.strip()))
    return out


def classify(
    path: Path,
    *,
    info: dict[str, Any] | None,
    validation: dict[str, Any] | None,
    duration: float = 0.0,
) -> FileResult:
    """Leitet aus den JSON-Antworten von ``einvoice info``/``validate`` den Status ab."""
    result = FileResult(path=path, duration=duration)
    info = info or {}
    validation = validation or {}

    error = str(info.get("error") or validation.get("error") or "").strip()
    result.facts = Facts.from_info(info)
    result.violations = _as_violations(validation.get("violations"))
    result.warnings = _as_violations(
        validation.get("warnings") or validation.get("recommendations")
    )

    if error:
        result.error = error
        lowered = error.lower()
        if "no embedded files" in lowered or "not a zugferd" in lowered:
            result.status = Status.NOT_ZUGFERD
        elif "unsupported file" in lowered or "unknown file extension" in lowered:
            result.status = Status.NOT_ZUGFERD
        else:
            result.status = Status.ERROR
        return result

    if result.violations:
        result.status = Status.INVALID
    elif validation.get("valid") is True:
        result.status = Status.VALID
    elif info.get("invoice"):
        # info konnte die Rechnung lesen, validate lieferte aber kein Urteil
        result.status = Status.ERROR
        result.error = "einvoice validate lieferte kein Ergebnis"
    else:
        result.status = Status.ERROR
        result.error = result.error or "unbekannte Antwort von einvoice"
    return result


@dataclass(slots=True)
class Summary:
    """Aggregierte Zählung über alle geprüften Dateien."""

    total: int = 0
    valid: int = 0
    invalid: int = 0
    not_zugferd: int = 0
    errors: int = 0
    violations: int = 0
    warnings: int = 0
    duration: float = 0.0

    @classmethod
    def from_results(cls, results: list[FileResult]) -> Summary:
        s = cls(total=len(results))
        for r in results:
            match r.status:
                case Status.VALID:
                    s.valid += 1
                case Status.INVALID:
                    s.invalid += 1
                case Status.NOT_ZUGFERD:
                    s.not_zugferd += 1
                case Status.ERROR:
                    s.errors += 1
            s.violations += len(r.violations)
            s.warnings += len(r.warnings)
            s.duration += r.duration
        return s

    @property
    def all_valid(self) -> bool:
        return self.total > 0 and self.valid == self.total

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "valid": self.valid,
            "invalid": self.invalid,
            "not_zugferd": self.not_zugferd,
            "errors": self.errors,
            "violations": self.violations,
            "warnings": self.warnings,
            "duration_s": round(self.duration, 3),
        }
